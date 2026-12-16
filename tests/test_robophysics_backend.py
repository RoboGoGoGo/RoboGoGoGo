import json
import sys
from pathlib import Path

import numpy as np
import pytest

from robogogogo.workbench.backends import make_environment, providers
from robogogogo.workbench.contracts import TaskConfig
from robogogogo.workbench.episodes import EpisodeWriter
from robogogogo.workbench.integrations import integration_catalog
from robogogogo.workbench.robophysics_backend import replay
from robogogogo.workbench.workflows.graph import validate_graph
from robogogogo.workbench.workflows.jobs import JobManager


def test_backend_registered_and_workflow_valid():
    assert providers()["robophysics"]["kind"] == "builtin"
    item = next(
        row for row in integration_catalog()["integrations"] if row["name"] == "robophysics"
    )
    assert item["runtime"] == "application"
    assert JobManager.python(None, "robophysics") == sys.executable
    path = Path(__file__).parents[1] / "examples/integrations/robophysics/workflow.json"
    validate_graph(json.loads(path.read_text()))


def task():
    data = pytest.importorskip("robophysics.tasks").example("push")
    return TaskConfig.from_dict(dict(data, max_steps=6, camera_size=[40, 64]))


def test_reset_action_timing_terminal_and_replay(tmp_path):
    env = make_environment(task())
    with pytest.raises(RuntimeError):
        env.step([1])
    first = env.reset(7)
    assert env.spec.action_names == ("arm.slide.effort",)
    assert env.spec.action_semantics["units"] == ["N"]
    assert first.images["side"].shape == (40, 64, 3)
    with pytest.raises(ValueError):
        env.step([2.01])
    writer = EpisodeWriter(tmp_path, env.spec, first, seed=7, policy="constant")
    try:
        for i in range(6):
            result = env.step([2.0])
            assert result.observation.timestamp == (i + 1) / 25
            assert result.truncated == (i == 5)
            writer.append([2.0], result)
        assert result.observation.state[2] > first.state[2]
        assert not np.array_equal(result.observation.images["side"], first.images["side"])
        with pytest.raises(RuntimeError):
            env.step([0])
        path = tmp_path / "test.zip"
        writer.save(path, end_reason="limit")
        html = tmp_path / "episode.html"
        assert replay(path, html=html)["frames"] == 7
        assert "webgl2" in html.read_text(encoding="utf-8")
        np.testing.assert_array_equal(env.reset(7).state, first.state)
    finally:
        writer.close()
        env.close()


def test_replay_checks_measurements(tmp_path):
    env = make_environment(task())
    initial = env.reset(0)
    writer = EpisodeWriter(tmp_path, env.spec, initial, seed=0, policy="test")
    try:
        result = env.step([1.0])
        result.observation.state[0] += 0.001
        writer.append([1.0], result)
        path = tmp_path / "wrong.zip"
        writer.save(path, end_reason="test")
        with pytest.raises(ValueError, match="state or time"):
            replay(path, html=tmp_path / "invalid.html")
        assert not (tmp_path / "invalid.html").exists()
    finally:
        writer.close()
        env.close()
