"""One camera-guided car task, with laptop-scale differential-drive kinematics."""

import math

import numpy as np
from PIL import Image, ImageDraw

from .contracts import EnvironmentSpec, Observation, StepResult, TaskConfig

TASK = "ApproachRedObject"
STATE_NAMES = ("target.visible", "target.bearing_rad", "target.distance_m")
ACTION_NAMES = ("base.forward_m_s", "base.turn_rad_s")
MAX_FORWARD = 0.3
MAX_TURN = 1.2
TARGET_DIAMETER = 0.12
CAMERA_FOV = math.radians(100)


def task_config(stop_distance=0.45):
    if type(stop_distance) not in (int, float) or not 0.3 <= stop_distance <= 0.8:
        raise ValueError("Choose a stop distance from 0.30 to 0.80 metres")
    return TaskConfig(
        "car",
        TASK,
        "Approach the red object and stop.",
        robots=("DifferentialDriveCar",),
        control_hz=10,
        max_steps=200,
        cameras=("front",),
        camera_size=(96, 128),
        kwargs={"stop_distance_m": float(stop_distance)},
    )


def target_observation(rgb, *, horizontal_fov=CAMERA_FOV, diameter=TARGET_DIAMETER):
    """Single red marker of known diameter. No simulator coordinates enter the actor."""
    image = np.asarray(rgb)
    if (
        image.dtype != np.uint8
        or image.ndim != 3
        or image.shape[2] != 3
        or not min(image.shape[:2])
        or not 0 < horizontal_fov < math.pi
        or not math.isfinite(diameter)
        or diameter <= 0
    ):
        raise ValueError("Expected RGB uint8 and a calibrated camera/target")
    r, g, b = image.astype(np.int16).transpose(2, 0, 1)
    rows, columns = np.where((r > 140) & (r > g * 1.6) & (r > b * 1.6))
    missing = np.array([0, 0, 4], dtype=np.float32)
    if len(columns) < 4 or columns.min() == 0 or columns.max() == image.shape[1] - 1:
        return missing
    width = int(columns.max() - columns.min() + 1)
    focal = image.shape[1] / (2 * math.tan(horizontal_fov / 2))
    bearing = math.atan((image.shape[1] / 2 - (columns.min() + columns.max() + 1) / 2) / focal)
    distance = diameter * focal / (width * math.cos(bearing))
    return np.array([1, bearing, min(4, distance)], dtype=np.float32)


def wheel_rates(action, *, wheel_radius=0.033, track_width=0.15):
    """Physical left/right rad/s for a calibrated two-wheel velocity controller."""
    values = np.asarray(action, dtype=float)
    if (
        values.shape != (2,)
        or not np.isfinite(values).all()
        or not 0 <= values[0] <= MAX_FORWARD
        or abs(values[1]) > MAX_TURN
        or not math.isfinite(wheel_radius)
        or wheel_radius <= 0
        or not math.isfinite(track_width)
        or track_width <= 0
    ):
        raise ValueError("Invalid car velocity or wheel calibration")
    v, w = values
    return ((v - w * track_width / 2) / wheel_radius, (v + w * track_width / 2) / wheel_radius)


class KinematicCarEnvironment:
    """Retained planar baseline for reading and reproducing earlier experiments."""

    def __init__(self, config):
        distance = config.kwargs.get("stop_distance_m", 0.45)
        task_config(distance)
        if (
            config.task != TASK
            or config.robots != ("DifferentialDriveCar",)
            or set(config.kwargs) - {"stop_distance_m"}
            or set(config.cameras) - {"front"}
        ):
            raise ValueError("Use the camera-guided approach task and differential-drive car")
        self.goal = distance
        self.spec = EnvironmentSpec(
            config,
            "car-kinematics-v1",
            STATE_NAMES,
            ACTION_NAMES,
            (0.0, -MAX_TURN),
            (MAX_FORWARD, MAX_TURN),
            {
                "representation": "differential_drive_velocity",
                "units": ["m/s", "rad/s"],
                "positive_turn": "left",
                "wheel_radius_m": 0.033,
                "track_width_m": 0.15,
            },
            {name: (*config.camera_size, 3) for name in config.cameras},
            task_metadata={
                "privileged_state": False,
                "observation_source": "red-marker RGB detection",
                "target_diameter_m": TARGET_DIAMETER,
                "horizontal_fov_rad": CAMERA_FOV,
                "simulation": "planar differential-drive kinematics; no contact dynamics",
                "success": "within 8 cm of stop distance, facing target and stopped for 3 steps",
            },
        )
        self.done = True

    def geometry(self):
        delta = self.target - self.position
        distance = float(np.linalg.norm(delta))
        bearing = math.atan2(delta[1], delta[0]) - self.heading
        return distance, math.atan2(math.sin(bearing), math.cos(bearing))

    def _front(self):
        height, width = self.spec.config.camera_size
        image = Image.new("RGB", (width, height), (213, 225, 230))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, height // 2, width, height), fill=(163, 176, 160))
        distance, bearing = self.geometry()
        if abs(bearing) < math.pi / 2 and distance > 0.05:
            focal = width / (2 * math.tan(CAMERA_FOV / 2))
            center = width / 2 - focal * math.tan(bearing)
            radius = TARGET_DIAMETER * focal / (2 * distance * math.cos(bearing))
            draw.ellipse(
                (center - radius, height / 2 - radius, center + radius, height / 2 + radius),
                fill=(220, 35, 35),
            )
        return np.array(image)

    def _observe(self):
        image = self._front()
        state = target_observation(image)
        return Observation(
            state,
            {name: image.copy() for name in self.spec.config.cameras},
            self.steps / self.spec.config.control_hz,
        )

    def reset(self, seed):
        rng = np.random.default_rng(seed)
        distance, bearing = rng.uniform(0.9, 2.5), rng.uniform(-0.6, 0.6)
        self.position = np.zeros(2, dtype=float)
        self.heading = 0.0
        self.target = distance * np.array([math.cos(bearing), math.sin(bearing)])
        self.steps, self.stable, self.done = 0, 0, False
        self.last_action = np.zeros(2)
        return self._observe()

    def step(self, action):
        if self.done:
            raise ValueError("Reset the car before stepping a finished episode")
        action = self.spec.validate_action(action)
        old_distance, old_bearing = self.geometry()
        self._advance(action)
        self.steps += 1
        self.last_action = action
        distance, bearing = self.geometry()
        observation = self._observe()
        stopped = self._stopped(action)
        reached = abs(distance - self.goal) <= 0.08 and abs(bearing) <= 0.15 and stopped
        self.stable = self.stable + 1 if reached else 0
        success = self.stable >= 3
        collision = self._collision(distance)
        lost = observation.state[0] == 0
        terminated = bool(success or collision or lost)
        truncated = self.steps >= self.spec.config.max_steps and not terminated
        old_cost = abs(old_distance - self.goal) + 0.25 * abs(old_bearing)
        cost = abs(distance - self.goal) + 0.25 * abs(bearing)
        reward = 8 * (old_cost - cost) - 0.02
        if reached:
            reward += 0.4
        reward += 10 if success else -5 if collision or lost else 0
        self.done = terminated or truncated
        return StepResult(
            observation,
            float(reward),
            terminated,
            truncated,
            bool(success),
            {
                "car": {
                    "distance_m": distance,
                    "bearing_rad": bearing,
                    "reason": "success"
                    if success
                    else "collision"
                    if collision
                    else "target_lost"
                    if lost
                    else "timeout"
                    if truncated
                    else "running",
                }
            },
        )

    def _advance(self, action):
        v, w = action
        dt = 1 / self.spec.config.control_hz
        direction = self.heading + w * dt / 2
        advance = v * dt * np.sinc(w * dt / (2 * math.pi))
        self.position += advance * np.array([math.cos(direction), math.sin(direction)])
        self.heading = math.atan2(math.sin(self.heading + w * dt), math.cos(self.heading + w * dt))

    def _stopped(self, action):
        return action[0] <= 0.08 and abs(action[1]) <= 0.25

    def _collision(self, distance):
        return distance < 0.18

    def scene(self):
        return {
            "position": self.position.tolist(),
            "heading": self.heading,
            "target": self.target.tolist(),
            "goal_distance": self.goal,
            "action": self.last_action.tolist(),
        }

    def close(self):
        self.done = True


def CarEnvironment(config):
    """The application and learner use native wheel/ground physics by default."""
    from .car_physics import PhysicsCarEnvironment

    return PhysicsCarEnvironment(config)
