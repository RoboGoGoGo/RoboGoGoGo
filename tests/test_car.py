"""The first car task uses camera measurements, physical units and native recordings."""

from dataclasses import replace

import numpy as np
import pytest

from robogogogo.workbench.backends import make_environment
from robogogogo.workbench.car import (
    STATE_NAMES,
    CarEnvironment,
    target_observation,
    task_config,
    wheel_rates,
)
from robogogogo.workbench.episodes import Episode, EpisodeWriter


def test_sensor_contract_and_repeatable_reset():
    env = make_environment(task_config())
    first = env.reset(17)
    first.validate(env.spec)
    np.testing.assert_array_equal(first.state, target_observation(first.images["front"]))
    np.testing.assert_array_equal(env.reset(17).images["front"], first.images["front"])
    assert env.spec.state_names == STATE_NAMES
    assert env.spec.task_metadata["privileged_state"] is False
    assert first.state[0] == 1
    assert 0.7 <= first.state[2] <= 2.6
    env.close()


def test_camera_lost_target_and_turn_direction():
    env = CarEnvironment(task_config())
    obs = env.reset(3)
    sign = np.sign(obs.state[1])
    for _ in range(3):
        result = env.step([0, float(sign) * 0.5])
    assert abs(result.observation.state[1]) < abs(obs.state[1])
    for _ in range(40):
        result = env.step([0, 1.2])
        if result.terminated:
            break
    assert result.diagnostics["car"]["reason"] == "target_lost"
    assert result.success is False
    np.testing.assert_array_equal(result.observation.state, [0, 0, 4])
    with pytest.raises(ValueError, match="Reset"):
        env.step([0, 0])


def test_success_requires_stopped_facing_car_and_is_recorded(tmp_path):
    env = CarEnvironment(task_config())
    obs = env.reset(9)
    writer = EpisodeWriter(tmp_path, env.spec, obs, seed=9, policy={"name": "scripted-test"})
    try:
        for _ in range(env.spec.config.max_steps):
            visible, bearing, distance = obs.state
            assert visible
            action = np.array(
                [np.clip((distance - env.goal) * 1.5, 0, 0.3), np.clip(bearing * 3, -1.2, 1.2)]
            )
            result = env.step(action)
            writer.append(action, result)
            obs = result.observation
            if result.terminated or result.truncated:
                break
        assert result.success is True
        assert env.stable == 3
        assert env.last_action[0] <= 0.08
        assert abs(env.geometry()[0] - env.goal) <= 0.08
        path = tmp_path / "car.zip"
        writer.save(path, end_reason="success")
        episode = Episode(path)
        assert episode.summary()["success"] is True
        assert episode.spec.action_names == ("base.forward_m_s", "base.turn_rad_s")
        assert episode.images(episode.steps)["front"].dtype == np.uint8
    finally:
        writer.close()
        env.close()


def test_timeout_and_invalid_controls():
    env = CarEnvironment(replace(task_config(), max_steps=2))
    env.reset(0)
    with pytest.raises(ValueError):
        env.step([1, 0])
    with pytest.raises(ValueError):
        env.step([np.nan, 0])
    assert not env.step([0, 0]).truncated
    result = env.step([0, 0])
    assert result.truncated and not result.success
    assert result.diagnostics["car"]["reason"] == "timeout"


def test_wheel_units_and_camera_rejection():
    left, right = wheel_rates([0.15, 0])
    assert left == right == pytest.approx(0.15 / 0.033)
    left, right = wheel_rates([0, 1])
    assert left < 0 < right
    np.testing.assert_array_equal(target_observation(np.zeros((96, 128, 3), np.uint8)), [0, 0, 4])
    with pytest.raises(ValueError):
        target_observation(np.zeros((96, 128, 3), float))
    with pytest.raises(ValueError):
        task_config(float("nan"))


def test_online_boundary_is_sensor_only():
    pytest.importorskip("gymnasium")
    from robogogogo_sdk.online import training_request

    from robogogogo.workbench.online_environment import OnlineEnvironment

    request = training_request(task_config().to_dict(), workers=1, steps=10)
    env = OnlineEnvironment(request["environment"])
    try:
        obs, _ = env.reset(seed=0)
        assert obs.shape == (3,)
        assert not env.definition()["uses_privileged_simulator_state"]
        assert not env.native.spec.camera_shapes
        assert env.step(np.array([0.1, 0]))[0].shape == (3,)
    finally:
        env.close()


def test_hardware_bridge_stops_for_sensor_faults_and_preserves_units():
    from robogogogo.workbench.car_hardware import CarController

    class Policy:
        def predict(self, state):
            assert state[0] == 1
            return [0.2, 0.1]

    class Motor:
        def __init__(self):
            self.commands = []

        def stop(self):
            self.commands.append((0, 0))

        def set_velocity(self, v, w):
            self.commands.append((v, w))

    env = CarEnvironment(task_config())
    rgb = env.reset(3).images["front"]
    motor = Motor()
    controller = CarController(Policy(), motor)
    assert motor.commands[-1] == (0, 0)
    result = controller.tick(rgb, captured_at=10.0, now=10.1, obstacle_distance=1.0)
    assert motor.commands[-1] == (0.2, 0.1)
    assert result["command_ttl_ms"] == 250
    assert result["left_wheel_rad_s"] < result["right_wheel_rad_s"]
    for captured, now, distance in [
        (10.0, 10.1, 1.0),
        (11.0, 12.0, 1.0),
        (13.0, 13.0, 0.1),
        (14.0, 14.0, None),
    ]:
        result = controller.tick(rgb, captured_at=captured, now=now, obstacle_distance=distance)
        assert result["stopped"] and motor.commands[-1] == (0, 0)
    result = controller.tick(np.zeros_like(rgb), captured_at=15.0, now=15.0, obstacle_distance=1.0)
    assert result["reason"] == "target_lost" and motor.commands[-1] == (0, 0)
    env.close()
