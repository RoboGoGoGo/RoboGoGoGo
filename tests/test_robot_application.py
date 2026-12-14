"""Commands reach a persistent environment intact; recordings keep each attempt."""

import json
import threading
import time

import numpy as np
from fastapi.testclient import TestClient

from robogogogo.workbench.application import run_application, write_json
from robogogogo.workbench.contracts import EnvironmentSpec, Observation, StepResult, TaskConfig
from robogogogo.workbench.episodes import Episode
from robogogogo.workbench.workflows import robot
from robogogogo.workbench.workflows.api import create_app
from robogogogo.workbench.workflows.jobs import JobManager


class Environment:
    def __init__(self, config):
        self.spec = EnvironmentSpec(
            config,
            "fixture",
            tuple(f"s{i}" for i in range(8)),
            tuple(f"a{i}" for i in range(7)),
            (-1.0,) * 7,
            (1.0,) * 7,
            {},
            {"agentview": (8, 8, 3)},
        )
        self.steps = self.resets = 0

    def observe(self):
        return Observation(
            np.full(8, self.steps, dtype=np.float32),
            {"agentview": np.full((8, 8, 3), self.steps, dtype=np.uint8)},
            self.steps / 20,
        )

    def reset(self, seed):
        self.resets += 1
        return self.observe()

    def step(self, action):
        self.steps += 1
        return StepResult(self.observe(), 0.0, False, False, False)

    def close(self):
        pass


def test_follow_up_commands_retain_state_and_exact_language(tmp_path):
    env = Environment(
        TaskConfig(
            backend="libero",
            task="libero_10/6",
            instruction="native task",
            robots=("Panda",),
            control_hz=20,
        )
    )
    seen = []

    class Policy:
        metadata = {"uses_instruction": True}

        def reset(self, spec, *, seed):
            pass

        def act(self, observation, *, instruction):
            seen.append((instruction, float(observation.state[0])))
            return np.zeros(7)

        def close(self):
            pass

    identities = ["a" * 32, "b" * 32]
    texts = ["Lift the blue block.", "Place it on the table."]

    def command(i):
        write_json(
            tmp_path / "commands" / f"{i}.json",
            {"id": identities[i], "kind": "instruction", "instruction": texts[i], "budget": 2},
        )

    command(0)

    stop = threading.Event()

    def follow_up():
        for i in range(2):
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                path = tmp_path / "events" / (identities[i] + ".json")
                if path.exists() and json.loads(path.read_text())["status"] == "attempt_finished":
                    break
                time.sleep(0.01)
            else:
                stop.set()
                raise AssertionError("Command did not finish")
            if i == 0:
                command(1)
        write_json(tmp_path / "commands/2.json", {"kind": "close"})

    thread = threading.Thread(target=follow_up, daemon=True)
    thread.start()
    result = run_application(
        env.spec.config,
        tmp_path,
        policy_command=["fixture"],
        environment_factory=lambda config: env,
        policy_factory=lambda *args, **kwargs: Policy(),
        stop_event=stop,
    )
    thread.join(1)
    assert env.resets == 1
    assert seen == [(texts[0], 0.0), (texts[0], 1.0), (texts[1], 2.0), (texts[1], 3.0)]
    assert result["steps"] == 4
    for identity, text in zip(identities, texts):
        episode = Episode(tmp_path / f"command-{identity}.zip")
        assert episode.steps == 2
        assert episode.manifest["policy"]["runtime"]["effective_instruction"] == text
        assert (
            json.loads((tmp_path / "events" / f"{identity}.json").read_text())["goal_success"]
            is None
        )


def test_api_reuses_session_and_queues_raw_text_without_keyword_dispatch(tmp_path, monkeypatch):
    monkeypatch.setattr(JobManager, "_run", lambda *args: None)
    monkeypatch.setattr(robot, "cuda_available", lambda: False)
    with TestClient(create_app(workspace=tmp_path / "jobs")) as client:
        identity = client.post("/api/workbench/robot/start", json={}).json()["session"]
        assert client.post("/api/workbench/robot/start", json={}).json()["session"] == identity
        text = "Lift the blue block."
        response = client.post(
            "/api/workbench/robot/instructions", json={"session": identity, "instruction": text}
        )
        assert response.status_code == 202
        status = client.get(f"/api/workbench/robot/{identity}").json()
        assert status["messages"][0]["instruction"] == text
        assert status["policy"] == {"recipe": "smolvla-libero", "device": "cpu"}
        job = client.app.state.jobs.get(identity)
        assert (
            next(
                n["parameters"]["config"]["task"]
                for n in job["graph"]["nodes"]
                if n["type"] == "task"
            )
            == "libero_10/6"
        )
        assert (
            client.post(
                "/api/workbench/robot/instructions",
                json={"session": identity, "instruction": "   "},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/workbench/robot/instructions", json={"instruction": text, "policy": "pi05"}
            ).status_code
            == 409
        )
        assert client.post(f"/api/workbench/robot/{identity}/pause", json={}).status_code == 200
        assert client.get("/api/workbench/robot/" + "f" * 32).status_code == 404


def test_instruction_can_arrive_before_the_rollout_directory_is_started(tmp_path, monkeypatch):
    prepared = threading.Event()
    reached = threading.Event()
    monkeypatch.setattr(robot, "cuda_available", lambda: False)

    def execute(self, identity, node, inputs, folder):
        kind = node["type"]
        if kind == "task":
            assert prepared.wait(5)
            return {"task": None, "scene": None}
        if kind == "model":
            return {"model": None}
        if kind == "adapter":
            return {"policy": None}
        if kind == "goal":
            return {"goal": node["parameters"]["text"]}
        if kind == "viewer":
            return {"viewer": None}
        if kind == "rollout":
            assert list((folder / "run/commands").glob("*.json"))
            reached.set()
            return {"run": folder / "run", "episodes": []}
        raise AssertionError(kind)

    monkeypatch.setattr(JobManager, "_execute", execute)
    with TestClient(create_app(workspace=tmp_path / "jobs")) as client:
        result = client.post(
            "/api/workbench/robot/instructions", json={"instruction": "grab the white cup"}
        )
        assert result.status_code == 202, result.text
        prepared.set()
        assert reached.wait(5), client.app.state.jobs.get(result.json()["session"])
