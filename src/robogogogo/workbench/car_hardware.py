"""Camera-to-velocity bridge for one calibrated car; motor transport stays explicit."""

import argparse
import base64
import io
import json
import math
import select
import sys
import time

import numpy as np
from PIL import Image

from .car import CAMERA_FOV, MAX_FORWARD, MAX_TURN, TARGET_DIAMETER, target_observation, wheel_rates
from .car_policy import CarPolicy


class CarController:
    """The caller supplies a calibrated motor's set_velocity(v, w) and stop()."""

    def __init__(
        self,
        policy,
        motor,
        *,
        horizontal_fov=CAMERA_FOV,
        target_diameter=TARGET_DIAMETER,
        wheel_radius=0.033,
        track_width=0.15,
    ):
        wheel_rates([0, 0], wheel_radius=wheel_radius, track_width=track_width)
        self.policy, self.motor = policy, motor
        self.fov, self.diameter = horizontal_fov, target_diameter
        self.radius, self.track = wheel_radius, track_width
        self.last_frame = None
        self.motor.stop()

    def stop(self):
        self.motor.stop()

    def tick(self, rgb, *, captured_at, obstacle_distance, now=None):
        """Call at 10 Hz, including on missing frames. Times use one monotonic clock."""
        now = time.monotonic() if now is None else now
        try:
            fresh = (
                math.isfinite(captured_at)
                and math.isfinite(now)
                and 0 <= now - captured_at <= 0.25
                and (self.last_frame is None or captured_at > self.last_frame)
            )
            clear = (
                type(obstacle_distance) in (int, float)
                and math.isfinite(obstacle_distance)
                and obstacle_distance >= 0.25
            )
            if rgb is None or not fresh or not clear:
                self.stop()
                return {
                    "stopped": True,
                    "reason": "missing_or_stale_camera"
                    if not fresh or rgb is None
                    else "obstacle_or_missing_range",
                }
            self.last_frame = captured_at
            state = target_observation(rgb, horizontal_fov=self.fov, diameter=self.diameter)
            if not state[0]:
                self.stop()
                return {"stopped": True, "reason": "target_lost"}
            action = self.policy.predict(state)
            if state[2] <= 0.25:
                self.stop()
                return {"stopped": True, "reason": "target_too_close"}
            v, w = np.clip(action, [0, -MAX_TURN], [MAX_FORWARD, MAX_TURN])
            left, right = wheel_rates([v, w], wheel_radius=self.radius, track_width=self.track)
            self.motor.set_velocity(float(v), float(w))
            return {
                "stopped": False,
                "forward_m_s": float(v),
                "turn_rad_s": float(w),
                "left_wheel_rad_s": left,
                "right_wheel_rad_s": right,
                "sensors": state.tolist(),
                "command_ttl_ms": 250,
            }
        except BaseException:
            self.stop()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--horizontal-fov-deg", type=float, required=True)
    parser.add_argument("--wheel-radius", type=float, required=True)
    parser.add_argument("--track-width", type=float, required=True)
    args = parser.parse_args()

    class OutputOnly:
        # This CLI emits commands for a driver. It never opens a motor device.
        def stop(self):
            pass

        def set_velocity(self, v, w):
            pass

    controller = CarController(
        CarPolicy.load(args.policy),
        OutputOnly(),
        horizontal_fov=math.radians(args.horizontal_fov_deg),
        wheel_radius=args.wheel_radius,
        track_width=args.track_width,
    )
    try:
        last_input = time.monotonic()
        while True:
            readable, _, _ = select.select([sys.stdin], [], [], 0.1)
            if not readable:
                if time.monotonic() - last_input >= 0.25:
                    controller.stop()
                    print(json.dumps({"stopped": True, "reason": "camera_timeout"}), flush=True)
                continue
            line = sys.stdin.readline()
            if not line:
                break
            last_input = time.monotonic()
            value = json.loads(line)
            with Image.open(
                io.BytesIO(base64.b64decode(value["rgb_png_base64"], validate=True))
            ) as image:
                rgb = np.array(image.convert("RGB"))
            result = controller.tick(
                rgb,
                captured_at=value["captured_at_monotonic"],
                obstacle_distance=value["obstacle_distance_m"],
            )
            print(json.dumps(result, allow_nan=False), flush=True)
    finally:
        controller.stop()
        print(json.dumps({"stopped": True, "reason": "bridge_closed"}), flush=True)


if __name__ == "__main__":
    main()
