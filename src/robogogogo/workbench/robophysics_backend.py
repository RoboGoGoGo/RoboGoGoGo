"""Execute a portable RoboPhysics scene and verify recorded workbench episodes."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np

from .contracts import EnvironmentSpec, Observation, StepResult


def make_batch(config, size, seed):
    from robophysics.tasks import TaskBatch

    if (
        config.backend != "robophysics"
        or "scene" not in config.kwargs
        or config.kwargs.keys() - {"scene", "device"}
    ):
        raise ValueError("Expected robophysics with kwargs.scene and optional device")
    if config.robots:
        raise ValueError("Define the robot in scene.model")
    return TaskBatch(
        config.kwargs["scene"],
        size,
        control_hz=config.control_hz,
        device=config.kwargs.get("device", "cpu"),
        seed=seed,
    )


def environment_spec(config, batch):
    versions = {"numpy": np.__version__}
    if batch.device == "cuda":
        versions["torch"] = version("torch")
    return EnvironmentSpec(
        config=config,
        backend_version=version("robophysics"),
        state_names=batch.state_names,
        action_names=batch.action_names,
        action_low=batch.low,
        action_high=batch.high,
        action_semantics={"representation": "physical controls", "units": list(batch.units)},
        camera_shapes={k: (*config.camera_size, 3) for k in config.cameras},
        runtime_versions=versions,
        task_metadata={
            "scene_sha256": batch.scene_id,
            "model_id": batch.world.model_id,
            "device": batch.device,
            "goal": batch.goal,
        },
    )


def host(value):
    return value.cpu().numpy() if hasattr(value, "cpu") else value


class PhysicsEnvironment:
    def __init__(self, config):
        self.config = config
        self.close()

    def close(self):
        self.batch = None
        self.cameras = {}

    def reset(self, seed):
        self.close()
        batch = make_batch(self.config, 1, seed)
        self.cameras = {
            name: batch.camera(name, *self.config.camera_size) for name in self.config.cameras
        }
        self.spec = environment_spec(self.config, batch)
        self.batch = batch
        return self._observation(batch.observe())

    def _observation(self, state):
        images = {name: camera.render(lane=0).rgb for name, camera in self.cameras.items()}
        obs = Observation(
            host(state)[0].copy(), images, self.batch.suite.sample / self.config.control_hz
        )
        obs.validate(self.spec)
        return obs

    def step(self, action):
        if self.batch is None or self.batch.suite.sample >= self.config.max_steps:
            raise RuntimeError("Reset the environment before stepping")
        controls = self.spec.validate_action(action)
        state, reward, success = self.batch.step(controls[None, :])
        return StepResult(
            self._observation(state),
            float(reward[0]),
            False,
            self.batch.suite.sample == self.config.max_steps,
            None if success is None else bool(success[0]),
        )


def replay(path):
    """Re-simulate only RoboPhysics data. Recorded metadata never selects executable code."""
    from .episodes import Episode

    episode = Episode(path)
    env = PhysicsEnvironment(episode.spec.config)
    try:
        obs = env.reset(episode.manifest["seed"])
        if env.spec != episode.spec:
            raise ValueError("Environment model, runtime or contract changed")
        data = episode.data
        for i in range(episode.steps + 1):
            if i:
                result = env.step(data["action"][i - 1])
                obs = result.observation
                expected = (
                    result.reward,
                    result.terminated,
                    result.truncated,
                    result.success is True,
                    result.success is not None,
                )
                fields = ("reward", "terminated", "truncated", "success", "success_known")
                for key, value in zip(fields, expected, strict=True):
                    if data[key][i - 1] != value:
                        raise ValueError(f"Replay mismatch in {key} at step {i}")
            if data["timestamp"][i] != obs.timestamp or not np.array_equal(
                data["state"][i], obs.state
            ):
                raise ValueError(f"Replay mismatch in state or time at frame {i}")
            for name, image in episode.images(i).items():
                if not np.array_equal(obs.images[name], image):
                    raise ValueError(f"Replay mismatch in {name} at frame {i}")
        return {"verified": True, "frames": episode.steps + 1, "scene_sha256": env.batch.scene_id}
    finally:
        env.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    example_parser = commands.add_parser("example")
    example_parser.add_argument("name", choices=["push", "station"])
    example_parser.add_argument("path", type=Path)
    example_parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    commands.add_parser("replay").add_argument("path", type=Path)
    args = parser.parse_args()
    if args.command == "replay":
        print(json.dumps(replay(args.path)))
    else:
        from robophysics.tasks import example

        config = example(args.name)
        config["kwargs"]["device"] = args.device
        with args.path.open("x", encoding="utf-8") as stream:
            json.dump(config, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    main()
