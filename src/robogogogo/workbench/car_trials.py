"""Replay one car checkpoint on fresh starts and retain the evidence."""

import base64
import hashlib
import io

from PIL import Image

from .car import CarEnvironment
from .episodes import EpisodeWriter


def picture(rgb):
    stream = io.BytesIO()
    Image.fromarray(rgb).save(stream, format="PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()


def trial(policy, seed, *, directory=None, playback=False):
    env = CarEnvironment(policy.config)
    writer = None
    try:
        obs = env.reset(seed)
        initial = hashlib.sha256(obs.state.tobytes() + obs.images["front"].tobytes()).hexdigest()
        if directory is not None:
            writer = EpisodeWriter(
                directory,
                env.spec,
                obs,
                seed=seed,
                policy={"name": "car-sac", "policy_sha256": policy.value["policy_sha256"]},
            )
        frames = []

        def frame():
            return {
                **env.scene(),
                "step": env.steps,
                "sensors": obs.state.tolist(),
                "camera": picture(obs.images["front"]),
            }

        if playback:
            frames.append(frame())
        total_reward = 0.0
        for _ in range(env.spec.config.max_steps):
            action = env.spec.validate_action(policy.act(obs))
            result = env.step(action)
            obs = result.observation
            total_reward += result.reward
            if writer:
                writer.append(action, result)
            if playback and (env.steps % 2 == 0 or env.done):
                frames.append(frame())
            if env.done:
                break
        if writer:
            writer.save(directory / "episode.zip", end_reason=result.diagnostics["car"]["reason"])
        return {
            "seed": seed,
            "success": result.success,
            "steps": env.steps,
            "return": total_reward,
            "initial_observation_sha256": initial,
            "policy_sha256": policy.value["policy_sha256"],
            "checkpoint_sha256": policy.value["checkpoint_sha256"],
            **result.diagnostics["car"],
            "frames": frames,
        }
    finally:
        if writer:
            writer.close()
        env.close()
