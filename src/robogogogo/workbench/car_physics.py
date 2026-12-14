"""A wheel-driven rigid-body rover; both cameras render its native MuJoCo scene."""

import hashlib
import math
import os
from dataclasses import replace
from pathlib import Path

import numpy as np

from .car import CAMERA_FOV, KinematicCarEnvironment, wheel_rates


class PhysicsCarEnvironment(KinematicCarEnvironment):
    def __init__(self, config):
        # Keep portable detector/policy imports independent of the simulator.
        if not os.environ.get("DISPLAY"):
            os.environ.setdefault("MUJOCO_GL", "egl")
        import mujoco

        super().__init__(config)
        self.mujoco = mujoco
        source = Path(__file__).with_name("car_model.xml")
        self.model = mujoco.MjModel.from_xml_path(str(source))
        self.data = mujoco.MjData(self.model)
        self.renderer = None
        self.viewer_renderer = None
        self.camera_id = self.model.camera("front").id
        height, width = config.camera_size
        self.model.cam_fovy[self.camera_id] = math.degrees(
            2 * math.atan(math.tan(CAMERA_FOV / 2) * height / width)
        )
        self.chassis_id = self.model.body("chassis").id
        self.target_id = self.model.body("target").id
        self.axles = [self.model.joint(name).id for name in ("left_axle", "right_axle")]
        self.axle_dofs = self.model.jnt_dofadr[self.axles]
        self.control_steps = round(1 / config.control_hz / self.model.opt.timestep)
        if not math.isclose(self.control_steps * self.model.opt.timestep, 1 / config.control_hz):
            raise ValueError("Car control rate must divide the native physics timestep")
        self.spec = replace(
            self.spec,
            backend_version=f"mujoco-{mujoco.__version__}-camera-rover-v3",
            runtime_versions={"mujoco": mujoco.__version__},
            task_metadata={
                **self.spec.task_metadata,
                "simulation": "MuJoCo rigid bodies, driven wheel joints and wheel-ground contacts",
                "robot_model_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "physics_timestep_s": self.model.opt.timestep,
                "wheel_motor_torque_limit_nm": 0.12,
                "braking_reward": "Within 12 cm of the goal: up to 0.5 times position accuracy times low measured speed, with a yaw-rate penalty",
                "success": "within 8 cm of camera-to-target stop distance, facing target, measured speed <= 0.02 m/s and yaw rate <= 0.10 rad/s for 3 steps",
            },
        )

    @property
    def position(self):
        return self.data.xpos[self.chassis_id, :2].copy()

    @property
    def heading(self):
        rotation = self.data.xmat[self.chassis_id].reshape(3, 3)
        return float(math.atan2(rotation[1, 0], rotation[0, 0]))

    @property
    def target(self):
        return self.data.xpos[self.target_id, :2].copy()

    def geometry(self):
        delta = self.target - self.data.cam_xpos[self.camera_id, :2]
        bearing = math.atan2(delta[1], delta[0]) - self.heading
        return float(np.linalg.norm(delta)), math.atan2(math.sin(bearing), math.cos(bearing))

    def _front(self):
        if self.renderer is None:
            height, width = self.spec.config.camera_size
            self.renderer = self.mujoco.Renderer(self.model, height=height, width=width)
        self.renderer.update_scene(self.data, camera="front")
        return self.renderer.render().copy()

    def reset(self, seed):
        self.mujoco.mj_resetData(self.model, self.data)
        rng = np.random.default_rng(seed)
        distance, bearing = rng.uniform(0.9, 2.5), rng.uniform(-0.6, 0.6)
        self.model.body_pos[self.target_id, :2] = distance * np.array(
            [math.cos(bearing), math.sin(bearing)]
        ) + [0.10, 0]
        self.mujoco.mj_forward(self.model, self.data)
        for _ in range(150):
            self.mujoco.mj_step(self.model, self.data)
        self.data.time = 0
        self.steps, self.stable, self.done = 0, 0, False
        self.had_collision = False
        self.last_action = np.zeros(2)
        self.mujoco.mj_forward(self.model, self.data)
        return self._observe()

    def _advance(self, action):
        self.data.ctrl[:] = wheel_rates(action)
        self.had_collision = False
        for _ in range(self.control_steps):
            self.mujoco.mj_step(self.model, self.data)
            self.had_collision |= self._native_collision()
        self.mujoco.mj_forward(self.model, self.data)
        if not np.isfinite(self.data.qpos).all() or not np.isfinite(self.data.qvel).all():
            raise RuntimeError("The car physics became non-finite")

    def _native_collision(self):
        for contact in self.data.contact:
            bodies = self.model.geom_bodyid[[contact.geom1, contact.geom2]]
            if self.target_id in bodies and any(
                body != self.target_id and body != 0 for body in bodies
            ):
                return True
            if 0 in bodies and self.chassis_id in bodies:
                other_geom = contact.geom1 if bodies[0] == 0 else contact.geom2
                if self.model.geom(other_geom).name != "floor":
                    return True
        return False

    def _collision(self, distance):
        return self.had_collision

    def _stopped(self, action):
        speed = np.linalg.norm(self.data.qvel[:2])
        return speed <= 0.02 and abs(self.data.qvel[5]) <= 0.10

    def step(self, action):
        result = super().step(action)
        distance = result.diagnostics["car"]["distance_m"]
        near_goal = max(0.0, 1 - abs(distance - self.goal) / 0.12)
        speed = float(np.linalg.norm(self.data.qvel[:2]))
        braking_reward = near_goal * (
            0.5 * max(0.0, 1 - speed / 0.3) - 0.1 * abs(self.data.qvel[5]) / 1.2
        )
        return replace(
            result,
            reward=float(result.reward + braking_reward),
            diagnostics={
                **result.diagnostics,
                "car": {
                    **result.diagnostics["car"],
                    "speed_m_s": float(np.linalg.norm(self.data.qvel[:2])),
                    "yaw_rate_rad_s": float(self.data.qvel[5]),
                    "wheel_positions_rad": self.data.qpos[
                        self.model.jnt_qposadr[self.axles]
                    ].tolist(),
                    "wheel_velocities_rad_s": self.data.qvel[self.axle_dofs].tolist(),
                    "contact_count": int(self.data.ncon),
                    "braking_reward": float(braking_reward),
                },
            },
        )

    def scene(self):
        frame = super().scene()
        if self.viewer_renderer is None:
            self.viewer_renderer = self.mujoco.Renderer(self.model, height=432, width=720)
        camera = self.mujoco.MjvCamera()
        camera.type = self.mujoco.mjtCamera.mjCAMERA_FREE
        camera.lookat[:] = [*(self.position + self.target) / 2, 0.05]
        camera.distance = max(0.85, float(np.linalg.norm(self.target - self.position)) * 1.25)
        camera.azimuth, camera.elevation = 135, -35
        self.viewer_renderer.update_scene(self.data, camera=camera)
        from .car_trials import picture

        scene_image = picture(self.viewer_renderer.render())
        camera.lookat[:] = [*self.position, 0.055]
        camera.distance = 0.55
        camera.azimuth = math.degrees(self.heading) + 45
        camera.elevation = -25
        self.viewer_renderer.update_scene(self.data, camera=camera)
        frame.update(
            scene_image=scene_image,
            robot_image=picture(self.viewer_renderer.render()),
            simulation="MuJoCo 3D wheel physics",
            wheel_positions_rad=self.data.qpos[self.model.jnt_qposadr[self.axles]].tolist(),
            wheel_velocities_rad_s=self.data.qvel[self.axle_dofs].tolist(),
            velocity_m_s=float(np.linalg.norm(self.data.qvel[:2])),
            contact_count=int(self.data.ncon),
        )
        return frame

    def close(self):
        for renderer in (self.renderer, self.viewer_renderer):
            if renderer is not None:
                renderer.close()
        self.renderer = self.viewer_renderer = None
        super().close()
