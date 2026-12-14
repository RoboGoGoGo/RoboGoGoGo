"""Car-only browser handoff, persistent tests and export identity."""

import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient
from robogogogo_sdk.online import fingerprint

from robogogogo.workbench.car import ACTION_NAMES, STATE_NAMES
from robogogogo.workbench.car_policy import SCHEMA
from robogogogo.workbench.episodes import Episode
from robogogogo.workbench.workflows.api import create_app
from robogogogo.workbench.workflows.online_training import OnlineTrainingManager


def test_car_workflow_and_recording(tmp_path, monkeypatch):
    monkeypatch.setattr(OnlineTrainingManager, "_run", lambda *args: None)
    app = create_app(workspace=tmp_path / "jobs")
    with TestClient(app) as client:
        assert client.get("/", follow_redirects=False).headers["location"] == "/car/"
        assert "Tell the toy car" in client.get("/car/").text
        assert client.get("/api/car/preview").json()["sensors"][0] == 1
        run = client.post("/api/car/train", json={"stop_distance": 0.45, "steps": 6000}).json()
        identity = run["id"]
        assert run["request"]["environment"]["backend"] == "car"
        assert run["request"]["normalize"] is False
        assert client.get("/api/car/runs").json()[0]["id"] == identity
        assert client.post("/api/car/test", json={"run": identity}).status_code == 409
        assert client.get(f"/api/car/runs/{identity}/policy").status_code == 409
        jobs = app.state.online_training
        jobs.values[identity]["status"] = "completed"
        value = {
            "schema": SCHEMA,
            "stop_distance_m": 0.45,
            "state_names": list(STATE_NAMES),
            "action_names": list(ACTION_NAMES),
            "normalization": {"enabled": False},
            "checkpoint_sha256": "fixture-checkpoint",
            "layers": [
                {"weight": [[0, 0, 0], [0, 0, 0]], "bias": [0, 0]},
                {"weight": [[0, 0], [0, 0]], "bias": [0, 0]},
            ],
        }
        value["policy_sha256"] = fingerprint(value)
        model = jobs.root / identity / "car-policy.json"
        model.write_text(json.dumps(value))
        result = client.post("/api/car/test", json={"run": identity, "seed": 300001})
        assert result.status_code == 200, result.text
        result = result.json()
        assert result["policy_sha256"] == value["policy_sha256"]
        assert result["frames"] and result["training_run"] == identity
        recording = client.get(f"/api/car/tests/{result['id']}/recording")
        assert recording.status_code == 200
        path = tmp_path / "download.zip"
        path.write_bytes(recording.content)
        assert Episode(path).summary()["success"] is result["success"]
        assert client.get(f"/api/car/runs/{identity}/policy").json() == value
        bundle = client.get(f"/api/car/runs/{identity}/toy")
        assert bundle.status_code == 200
        with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
            assert json.loads(archive.read("car-policy.json")) == value
            assert "vosk==0.3.45" in archive.read("requirements-voice.txt").decode()
            assert "robogogogo_toy/toy_car.py" in archive.namelist()
        value["stop_distance_m"] = 0.8
        model.write_text(json.dumps(value))
        assert client.get(f"/api/car/runs/{identity}/policy").status_code == 409


@pytest.mark.parametrize(
    "body", [{"stop_distance": 0.1}, {"steps": -1}, {"steps": 6000, "command": "anything"}]
)
def test_car_rejects_invalid_request_before_starting(tmp_path, monkeypatch, body):
    monkeypatch.setattr(
        OnlineTrainingManager, "_run", lambda *a: pytest.fail("No worker may start")
    )
    with TestClient(create_app(workspace=tmp_path / "jobs")) as client:
        assert client.post("/api/car/train", json=body).status_code == 422
        assert client.get("/api/car/runs").json() == []
