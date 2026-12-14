"""Physical motion requires wheel actuation and wheel-ground traction."""

import numpy as np

from robogogogo.workbench.car import CarEnvironment, task_config


def test_native_wheels_turn_and_ground_contact_moves_the_chassis():
    env = CarEnvironment(task_config())
    try:
        env.reset(300000)
        initial = env.position
        angles = env.data.qpos[env.model.jnt_qposadr[env.axles]].copy()
        for _ in range(10):
            env.step([0.2, 0])
        assert env.data.ncon >= 2
        assert env.position[0] - initial[0] > 0.15
        assert np.all(env.data.qpos[env.model.jnt_qposadr[env.axles]] - angles > 4)
        assert "MuJoCo" in env.spec.task_metadata["simulation"]
        assert env.spec.runtime_versions["mujoco"] == env.mujoco.__version__
    finally:
        env.close()


def test_motor_commands_cannot_teleport_a_car_with_actuation_disabled():
    env = CarEnvironment(task_config())
    try:
        env.reset(300000)
        env.model.opt.disableflags |= int(env.mujoco.mjtDisableBit.mjDSBL_ACTUATION)
        initial = env.position
        for _ in range(10):
            env.step([0.3, 0])
        assert np.linalg.norm(env.position - initial) < 0.001
    finally:
        env.close()


def test_wheels_spin_without_driving_when_ground_traction_is_removed():
    env = CarEnvironment(task_config())
    try:
        env.reset(300000)
        env.model.geom_friction[:, :] = 0
        initial = env.position
        for _ in range(10):
            env.step([0.2, 0])
        assert np.all(env.data.qvel[env.axle_dofs] > 5)
        assert np.linalg.norm(env.position - initial) < 0.01
    finally:
        env.close()


def test_target_collision_comes_from_native_contacts():
    env = CarEnvironment(task_config())
    try:
        env.reset(300000)
        env.model.body_pos[env.target_id, :2] = [0.17, 0]
        env.mujoco.mj_forward(env.model, env.data)
        result = env.step([0.2, 0])
        assert result.terminated and not result.success
        assert result.diagnostics["car"]["reason"] == "collision"
    finally:
        env.close()


def test_online_learning_records_its_native_runtime_and_camera_only_contract():
    from robogogogo_sdk.online import validate_definition

    from robogogogo.workbench.online_environment import OnlineEnvironment

    env = OnlineEnvironment(task_config().to_dict())
    try:
        definition = validate_definition(env.definition())
        assert definition["runtime_versions"]["mujoco"] == env.native.mujoco.__version__
        assert definition["uses_privileged_simulator_state"] is False
        assert definition["reward"]["source"] == "native wheel-contact car task"
        assert not env.native.spec.camera_shapes
        assert env.reset(seed=300000)[0].shape == (3,)
    finally:
        env.close()
