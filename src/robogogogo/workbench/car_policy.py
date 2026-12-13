"""Portable car inference: a checked JSON actor, NumPy, and the same sensor units."""

import json
from pathlib import Path

import numpy as np
from robogogogo_sdk.online import fingerprint

from .car import ACTION_NAMES, MAX_FORWARD, MAX_TURN, STATE_NAMES, task_config

SCHEMA = "robogogogo-car-policy-v1"


class CarPolicy:
    def __init__(self, value):
        value = json.loads(json.dumps(value, allow_nan=False))
        identity = value.pop("policy_sha256", None)
        if value.get("schema") != SCHEMA or fingerprint(value) != identity:
            raise ValueError("Car policy identity changed")
        if (
            value.get("state_names") != list(STATE_NAMES)
            or value.get("action_names") != list(ACTION_NAMES)
            or value.get("normalization") != {"enabled": False}
        ):
            raise ValueError("Car policy observation/action contract changed")
        self.config = task_config(value["stop_distance_m"])
        self.value = dict(value, policy_sha256=identity)
        self.layers = []
        previous = len(STATE_NAMES)
        for index, layer in enumerate(value["layers"]):
            weight, bias = (
                np.asarray(layer["weight"], np.float32),
                np.asarray(layer["bias"], np.float32),
            )
            if (
                weight.ndim != 2
                or bias.ndim != 1
                or weight.shape != (len(bias), previous)
                or not 1 <= len(bias) <= 1024
                or not np.isfinite(weight).all()
                or not np.isfinite(bias).all()
                or index >= 4
            ):
                raise ValueError("Car actor layer dimensions or values changed")
            self.layers.append((weight, bias))
            previous = len(bias)
        if not 2 <= len(self.layers) <= 4 or previous != 2:
            raise ValueError("Car actor requires hidden layers and two physical velocity outputs")

    @classmethod
    def load(cls, path):
        path = Path(path)
        if path.stat().st_size > 4_000_000:
            raise ValueError("Car actor exceeds 4 MB")
        return cls(json.loads(path.read_text()))

    def predict(self, state):
        state = np.asarray(state, np.float32)
        if (
            state.shape != (3,)
            or not np.isfinite(state).all()
            or state[0] not in (0, 1)
            or abs(state[1]) > np.pi / 2
            or not 0 <= state[2] <= 4
        ):
            raise ValueError(
                "Expected target visibility, bearing in radians and distance in metres"
            )
        values = state
        for index, (weight, bias) in enumerate(self.layers):
            values = weight @ values + bias
            if index < len(self.layers) - 1:
                values = np.maximum(values, 0)
        raw = np.tanh(values)
        return np.array([(raw[0] + 1) * MAX_FORWARD / 2, raw[1] * MAX_TURN], np.float32)

    def act(self, observation, *, instruction=""):
        return self.predict(observation.state)
