"""A small toy: voice chooses approach/stop, camera guides the learned car actor."""

import argparse
import json
import time

import numpy as np
from PIL import Image

from .car_hardware import CarController
from .car_policy import CarPolicy
from .car_voice import OfflineVoice, intent


class ToyCar:
    def __init__(self, policy, motor, **calibration):
        self.controller = CarController(policy, motor, **calibration)
        self.armed, self.settled = False, 0
        self.status = "waiting_for_command"

    def command(self, text, *, recognized_intent=None):
        self.controller.stop()
        self.armed, self.settled = False, 0
        command = intent(text)
        if recognized_intent is not None and recognized_intent != command:
            command = "unknown"
        self.armed, self.settled = command == "approach", 0
        self.status = (
            "approaching" if self.armed else "stopped" if command == "stop" else "unknown_command"
        )
        return {"status": self.status, "transcript": text, "intent": command}

    def tick(self, rgb, **sensor_times_and_range):
        if not self.armed:
            self.controller.stop()
            return {"stopped": True, "status": self.status}
        try:
            result = self.controller.tick(rgb, **sensor_times_and_range)
            if result["stopped"]:
                self.armed, self.status = False, result["reason"]
            else:
                _, bearing, distance = result["sensors"]
                arrived = (
                    abs(distance - self.controller.policy.config.kwargs["stop_distance_m"]) <= 0.08
                    and abs(bearing) <= 0.15
                    and result["forward_m_s"] <= 0.08
                    and abs(result["turn_rad_s"]) <= 0.25
                )
                self.settled = self.settled + 1 if arrived else 0
                if self.settled >= 3:
                    self.armed, self.status = False, "arrived"
                    self.controller.stop()
                    return {"stopped": True, "status": "arrived"}
            return dict(result, status=self.status)
        except BaseException:
            self.armed, self.status = False, "sensor_or_driver_error"
            self.controller.stop()
            raise


def main():
    parser = argparse.ArgumentParser(
        description="Voice + image → toy-car command preview; opens no motor device"
    )
    parser.add_argument("--policy", required=True)
    parser.add_argument("--image", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--voice-wav")
    source.add_argument("--text", help="Test the command logic without claiming speech recognition")
    parser.add_argument("--speech-model")
    parser.add_argument("--horizontal-fov-deg", type=float, required=True)
    parser.add_argument("--wheel-radius", type=float, required=True)
    parser.add_argument("--track-width", type=float, required=True)
    parser.add_argument("--obstacle-distance", type=float, required=True)
    args = parser.parse_args()
    if args.voice_wav and not args.speech_model:
        parser.error("--voice-wav requires a local --speech-model")
    speech = (
        OfflineVoice(args.speech_model).transcribe(args.voice_wav)
        if args.voice_wav
        else {"transcript": args.text, "intent": intent(args.text)}
    )

    class PreviewMotor:
        def stop(self):
            pass

        def set_velocity(self, v, w):
            pass

    toy = ToyCar(
        CarPolicy.load(args.policy),
        PreviewMotor(),
        horizontal_fov=np.deg2rad(args.horizontal_fov_deg),
        wheel_radius=args.wheel_radius,
        track_width=args.track_width,
    )
    try:
        command = toy.command(speech["transcript"], recognized_intent=speech["intent"])
        with Image.open(args.image) as image:
            rgb = np.array(image.convert("RGB"))
        result = toy.tick(
            rgb, captured_at=time.monotonic(), obstacle_distance=args.obstacle_distance
        )
        print(
            json.dumps(
                {
                    "mode": "command_preview_no_motor",
                    "speech": speech,
                    "command": command,
                    "output": result,
                },
                allow_nan=False,
            )
        )
    finally:
        toy.controller.stop()


if __name__ == "__main__":
    main()
