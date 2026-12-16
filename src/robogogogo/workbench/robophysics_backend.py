"""Execute a portable RoboPhysics scene and verify recorded workbench episodes."""

import argparse
import json
from pathlib import Path

import numpy as np

from .contracts import EnvironmentSpec, Observation, StepResult


class PhysicsEnvironment:
    def __init__(self, config):
        self.config = config
        self.close()

    def close(self):
        self.batch = None
        self.cameras = {}

    def reset(self, seed):
        from robophysics.task_config import TaskConfig

        self.close()
        task = TaskConfig.from_dict(self.config.to_dict())
        batch, description = task.build(seed=seed)
        self.cameras = {
            name: batch.camera(name, *self.config.camera_size) for name in self.config.cameras
        }
        self.spec = EnvironmentSpec.from_dict(description)
        self.batch = batch
        return self._observation(batch.observe())

    def _observation(self, state):
        from robophysics.task_config import host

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


def replay(path, *, html=None):
    """Re-simulate only RoboPhysics data. Recorded metadata never selects executable code."""
    from .episodes import Episode

    episode = Episode(path)
    env = PhysicsEnvironment(episode.spec.config)
    try:
        obs = env.reset(episode.manifest["seed"])
        recorded = episode.spec
        # The standalone task envelope was added in 0.2.1 with unchanged dynamics.
        if (recorded.backend_version, env.spec.backend_version) == ("0.2.0", "0.2.1"):
            from dataclasses import replace

            recorded = replace(recorded, backend_version=env.spec.backend_version)
        if env.spec != recorded:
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
        if html is not None:
            from robophysics.viewer import export

            export(html, env.config.to_dict(), data["action"], seed=episode.manifest["seed"])
        return {"verified": True, "frames": episode.steps + 1, "scene_sha256": env.batch.scene_id}
    finally:
        env.close()


def main(argv=None):
    from robophysics.tasks import EXAMPLES, example

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    example_parser = commands.add_parser("example")
    example_parser.add_argument("name", choices=EXAMPLES)
    example_parser.add_argument("path", type=Path)
    example_parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    replay_parser = commands.add_parser("replay")
    replay_parser.add_argument("path", type=Path)
    replay_parser.add_argument("--html", type=Path, help="Export verified motion to a new 3D replay")
    args = parser.parse_args(argv)
    if args.command == "replay":
        print(json.dumps(replay(args.path, html=args.html)))
    else:
        config = example(args.name)
        config["kwargs"]["device"] = args.device
        with args.path.open("x", encoding="utf-8") as stream:
            json.dump(config, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    main()
