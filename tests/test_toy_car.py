"""Voice gates camera-driven actions; exported toys have no workbench dependency."""

import hashlib
import json
import subprocess
import sys

import pytest
from robogogogo_sdk.online import fingerprint

from robogogogo.workbench.car import ACTION_NAMES, STATE_NAMES, CarEnvironment, task_config
from robogogogo.workbench.car_policy import SCHEMA, CarPolicy
from robogogogo.workbench.car_voice import intent
from robogogogo.workbench.toy_bundle import export
from robogogogo.workbench.toy_car import ToyCar


def model():
    value = {
        "schema": SCHEMA,
        "state_names": list(STATE_NAMES),
        "action_names": list(ACTION_NAMES),
        "normalization": {"enabled": False},
        "stop_distance_m": 0.45,
        "checkpoint_sha256": "test",
        "layers": [
            {"weight": [[0, 0, 0], [0, 0, 0]], "bias": [0, 0]},
            {"weight": [[0, 0], [0, 0]], "bias": [0, 0]},
        ],
    }
    return dict(value, policy_sha256=fingerprint(value))


class Motor:
    def __init__(self):
        self.last = None

    def stop(self):
        self.last = (0, 0)

    def set_velocity(self, v, w):
        self.last = (v, w)


def test_voice_gates_motion_and_stop_cannot_resume_without_new_command():
    motor = Motor()
    toy = ToyCar(CarPolicy(model()), motor)
    env = CarEnvironment(task_config())
    rgb = env.reset(0).images["front"]
    frame = dict(captured_at=10.0, now=10.0, obstacle_distance=1.0)
    assert toy.tick(rgb, **frame)["stopped"] and motor.last == (0, 0)
    assert toy.command("Go to the red ball!")["intent"] == "approach"
    assert not toy.tick(rgb, **frame)["stopped"] and motor.last[0] > 0
    assert toy.command("stop")["status"] == "stopped"
    assert toy.tick(rgb, **dict(frame, captured_at=11.0, now=11.0))["stopped"]
    toy.command("go to the red ball", recognized_intent="unknown")
    assert not toy.armed
    toy.command("go to the red ball")
    result = toy.tick(rgb, **dict(frame, captured_at=11.0, now=12.0))
    assert result["stopped"] and not toy.armed
    toy.command("go to the red ball")
    with pytest.raises(ValueError):
        toy.command(None)
    assert not toy.armed and motor.last == (0, 0)
    env.close()


@pytest.mark.parametrize("text", ["don't go to the red ball", "go to the green ball", ""])
def test_unknown_commands_do_not_start_motion(text):
    assert intent(text) == "unknown"


def test_stop_word_has_priority_over_partial_or_conflicting_commands():
    assert intent("[unk] stop now") == "stop"
    assert intent("go to the red ball stop") == "stop"
    assert intent("do not stop") == "stop"


def test_standalone_export_keeps_identity_and_imports_without_training_packages(tmp_path):
    source = tmp_path / "policy.json"
    source.write_text(json.dumps(model()))
    out = tmp_path / "toy"
    manifest = export(source, out)
    assert manifest["hardware_tested"] is False
    for name, identity in manifest["files"].items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == identity
    code = """
import importlib.abc,sys
class Block(importlib.abc.MetaPathFinder):
 def find_spec(self,name,*args):
  if name.split('.')[0] in {'torch','jax','fastapi','robogogogo','robogogogo_sdk','robopolicy','vosk'}:
   raise ImportError('Forbidden dependency: '+name)
sys.meta_path.insert(0,Block())
from robogogogo_toy.car_policy import CarPolicy
from robogogogo_toy.toy_car import ToyCar
p=CarPolicy.load('car-policy.json')
assert len(p.predict([1,0,1]))==2
print('standalone toy loaded')
"""
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=out, capture_output=True, text=True, check=True
    )
    assert "standalone toy loaded" in result.stdout
    with pytest.raises(FileExistsError):
        export(source, out)
