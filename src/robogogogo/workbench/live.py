"""Atomic, bounded camera/state updates from native simulation processes."""

import base64
import json
import time
from pathlib import Path

import numpy as np

from .evaluation import evaluation_scope
from .rgb_png import preview


class ScenePublisher:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.last_write = 0.0
        self.small_motion_steps = 0

    def publish(
        self,
        spec,
        observation,
        *,
        phase,
        step=0,
        seed=0,
        action=None,
        reward=None,
        success=None,
        policy=None,
        diagnostics=None,
        force=False,
    ):
        # Count actual policy steps, including frames omitted by the camera throttle.
        if step == 0:
            self.small_motion_steps = 0
        elif action is not None and (policy or {}).get("family") == "openvla":
            small = len(action) >= 6 and np.max(np.abs(action[:6])) < 0.01
            self.small_motion_steps = self.small_motion_steps + 1 if small else 0
        if not force and phase == "running" and time.monotonic() - self.last_write < 0.12:
            return
        payload = scene_packet(
            spec,
            observation,
            phase=phase,
            step=step,
            seed=seed,
            action=action,
            reward=reward,
            success=success,
            policy=policy,
            diagnostics=diagnostics,
        )
        payload["small_motion_steps"] = self.small_motion_steps
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, allow_nan=False))
        temporary.replace(self.path)
        self.last_write = time.monotonic()


def scene_packet(
    spec,
    observation,
    *,
    phase,
    step=0,
    seed=0,
    action=None,
    reward=None,
    success=None,
    policy=None,
    policy_name=None,
    diagnostics=None,
):
    observation.validate(spec)
    images = {}
    for camera, pixels in observation.images.items():
        mime, preview_bytes = preview(pixels)
        images[camera] = f"data:image/{mime};base64," + base64.b64encode(preview_bytes).decode()
    payload = dict(
        schema="robogogogo-live-scene-v1",
        phase=phase,
        backend=spec.config.backend,
        task=spec.config.task,
        robots=list(spec.config.robots),
        environment_config=spec.config.to_dict(),
        task_metadata=spec.task_metadata,
        evaluation_scope=evaluation_scope(
            policy=policy_name, runtime=policy, native_instruction=spec.config.instruction
        ),
        control_contract={
            "action_names": list(spec.action_names),
            "action_low": list(spec.action_low),
            "action_high": list(spec.action_high),
            "action_semantics": spec.action_semantics,
            "state_names": list(spec.state_names),
            "camera_shapes": {name: list(shape) for name, shape in spec.camera_shapes.items()},
            "control_hz": spec.config.control_hz,
        },
        instruction=spec.config.instruction,
        seed=seed,
        step=step,
        max_steps=spec.config.max_steps,
        simulation_time=float(observation.timestamp),
        updated_at=time.time(),
        images=images,
        state=observation.state.tolist(),
        state_names=list(spec.state_names),
        action=None if action is None else np.asarray(action).tolist(),
        reward=reward,
        success=success,
        policy=policy,
        diagnostics=diagnostics or {},
    )
    return payload
