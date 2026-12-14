"""A fresh user can enter an instruction and move a simulated car without training."""

import json

import numpy as np
from fastapi.testclient import TestClient

from robogogogo.workbench.car import task_config
from robogogogo.workbench.car_application import CarSession
from robogogogo.workbench.episodes import Episode
from robogogogo.workbench.workflows.api import create_app


def test_fresh_application_uses_real_trained_starter_without_a_learning_runtime(tmp_path):
    app = create_app(workspace=tmp_path / "jobs")
    with TestClient(app) as client:
        response = client.post("/api/car/sessions", json={"seed": 300000})
        assert response.status_code == 201, response.text
        initial = response.json()
        identity = initial["id"]
        assert initial["policy"]["origin"] == "bundled"
        assert app.state.online_training is None
        response = client.post(
            f"/api/car/sessions/{identity}/instruction", json={"text": "Go to the red ball"}
        )
        assert response.json()["running"]
        positions = []
        for _ in range(200):
            state = client.post(f"/api/car/sessions/{identity}/step", json={}).json()
            positions.append(state["frame"]["position"])
            if not state["running"]:
                break
        assert state["success"] and state["status"] == "success"
        assert np.linalg.norm(np.array(positions[-1]) - positions[0]) > 0.5
        response = client.get(f"/api/car/sessions/{identity}/recording")
        assert response.status_code == 200
        path = tmp_path / "download.zip"
        path.write_bytes(response.content)
        episode = Episode(path)
        assert episode.summary()["success"] is True
        assert (
            episode.manifest["application_instructions"][0]["instruction"] == "Go to the red ball"
        )
        assert client.delete(f"/api/car/sessions/{identity}").json()["closed"]
        assert client.post(f"/api/car/sessions/{identity}/step", json={}).status_code == 404


def test_stop_and_unknown_instructions_halt_the_active_simulation(tmp_path):
    with TestClient(create_app(workspace=tmp_path / "jobs")) as client:
        identity = client.post("/api/car/sessions", json={}).json()["id"]
        prefix = f"/api/car/sessions/{identity}"
        client.post(prefix + "/instruction", json={"text": "approach the red ball"})
        for _ in range(5):
            client.post(prefix + "/step", json={})
        stopped = client.post(prefix + "/instruction", json={"text": "stop"}).json()
        assert stopped["status"] == "stopped" and not stopped["running"]
        assert stopped["frame"]["action"] == [0, 0]
        for _ in range(3):
            state = client.post(prefix + "/step", json={}).json()
            assert state["frame"]["position"] == stopped["frame"]["position"]
            assert state["frame"]["step"] == stopped["frame"]["step"]
        assert client.post(prefix + "/instruction", json={"text": "go to the red ball"}).json()[
            "running"
        ]
        state = client.post(prefix + "/instruction", json={"text": "fly to the moon"}).json()
        assert state["status"] == "unsupported_instruction" and not state["running"]
        assert state["frame"]["action"] == [0, 0]


def test_application_calls_policy_contract_without_assuming_a_model_family(tmp_path):
    class OtherPolicy:
        def __init__(self):
            self.instructions = []

        def act(self, observation, *, instruction):
            self.instructions.append(instruction)
            assert observation.state.shape == (3,)
            return np.array([0.1, 0.4])

    policy = OtherPolicy()
    session = CarSession(
        tmp_path / "other", task_config(), policy, {"family": "another method"}, 300000
    )
    try:
        session.command("approach the red ball")
        result = session.step()
        assert policy.instructions == ["approach the red ball"]
        assert result["frame"]["heading"] > 0
    finally:
        session.close()
    data = json.loads((tmp_path / "other/session.json").read_text())
    assert data["policy"]["family"] == "another method"
    assert (tmp_path / "other/episode.zip").is_file()
