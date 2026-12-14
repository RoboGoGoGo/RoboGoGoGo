"""Preserve checkout dependencies and renderer selection during learner setup."""

from pathlib import Path

from robogogogo.workbench.car import task_config
from robogogogo.workbench.workflows.online_training import OnlineTrainingManager


def test_setup_keeps_the_checkout_sdk_when_installing_the_learner(tmp_path, monkeypatch):
    original_run = OnlineTrainingManager._run
    monkeypatch.setattr(OnlineTrainingManager, "_run", lambda *args: None)
    monkeypatch.setenv("MUJOCO_GL", "osmesa")
    commands = []

    def command(self, identity, args, environment):
        commands.append(args)
        assert environment["MUJOCO_GL"] == "osmesa"
        if "robopolicy.online" in args:
            raise RuntimeError("The worker is outside this setup-only regression check")

    monkeypatch.setattr(OnlineTrainingManager, "_command", command)
    checkout = Path(__file__).resolve().parents[1]
    manager = OnlineTrainingManager(tmp_path / "workspace", checkout=checkout)
    try:
        run = manager.submit({"environment": task_config().to_dict(), "steps": 500})
        original_run(manager, run["id"])
        install = next(
            args for args in commands if any(arg.startswith("robopolicy @") for arg in args)
        )
        override = Path(install[install.index("--overrides") + 1])
        assert override.read_text().strip() == (
            "robogogogo-sdk @ " + (checkout / "packages/robogogogo-sdk").as_uri()
        )
    finally:
        manager.close()
