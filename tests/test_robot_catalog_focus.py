"""The active robot catalog excludes toy control tasks and retired drone adapters."""

import pytest

from robogogogo.workbench.backends import BUILTINS
from robogogogo.workbench.contracts import TaskConfig
from robogogogo.workbench.metaworld_backend import MetaWorldEnvironment
from robogogogo.workbench.runtime_status import RUNTIMES
from robogogogo.workbench.simulator_catalog import simulator_catalog


def test_active_scenes_use_one_panda_binding_and_preserve_archived_configs(tmp_path):
    from robogogogo.workbench.workflows.focus import presets as focused_presets
    from robogogogo.workbench.workflows.graph import task_config

    rows = focused_presets()
    assert len(rows) == 40
    assert len({p["config"]["task"] for p in rows}) == 40
    assert {p["config"]["backend"] for p in rows} == {"libero"}
    assert all(p["config"]["robots"] == ["Panda"] for p in rows)
    assert all(p["config"]["cameras"] == ["agentview", "robot0_eye_in_hand"] for p in rows)
    assert {p["config"]["task"].split("/")[0] for p in rows} == {
        "libero_spatial", "libero_object", "libero_goal", "libero_10"
    }
    for row in rows:
        assert task_config({"preset": row["id"]}).instruction == row["config"]["instruction"]
    catalog = simulator_catalog(tmp_path)
    assert [b["id"] for b in catalog["simulators"]] == ["libero"]
    assert len(catalog["simulators"][0]["scenes"]) == 40
    assert task_config({"preset": "ur5e-lift"}).robots == ("UR5e",)
    assert "car" in BUILTINS and "online-rl" in RUNTIMES


def test_metaworld_camera_choice_is_explicit_before_native_framework_imports():
    config = TaskConfig(
        backend="metaworld",
        task="button-press-topdown-v3",
        instruction="Press the button.",
        robots=("Sawyer",),
        kwargs={"camera_orientation": "sideways"},
    )
    with pytest.raises(ValueError, match="upright or native"):
        MetaWorldEnvironment(config)
    assert (
        MetaWorldEnvironment(TaskConfig.from_dict({**config.to_dict(), "kwargs": {}})).orientation
        == "upright"
    )
    assert (
        MetaWorldEnvironment(
            TaskConfig.from_dict({**config.to_dict(), "kwargs": {"camera_orientation": "native"}})
        ).orientation
        == "native"
    )


def test_default_api_and_recommendations_use_libero_while_archive_is_readable(tmp_path):
    from fastapi.testclient import TestClient

    from robogogogo.workbench.workflows.api import create_app
    from robogogogo.workbench.workflows.graph import task_config

    with TestClient(create_app(workspace=tmp_path / "jobs")) as client:
        catalog = client.get("/api/workbench/catalog").json()
        assert catalog["focus"]["robots"] == ["Panda"]
        assert len(catalog["presets"]) == 40
        assert catalog["models"][0]["id"] == "pi05-libero"
        assert catalog["templates"][0]["id"] == "pi05-libero"
        assert not any("sb3" in t["id"] for t in catalog["templates"])
        assert all("libero" in asset["backends"] for asset in catalog["assets"])
        for preset in catalog["presets"]:
            result = client.post("/api/workbench/recommendations", json={"parameters": {"preset": preset["id"]}})
            assert result.status_code == 200, result.text
            recommended = next(o for o in result.json()["options"] if o["recommended"])
            assert recommended["id"] == "pi05-libero"
            node = next(n for n in recommended["graph"]["nodes"] if n["type"] == "task")
            assert task_config(node["parameters"]).task == preset["config"]["task"]
        archive = client.get("/api/workbench/catalog?include_archived=true").json()
        assert any(p["config"]["robots"] == ["UR5e"] for p in archive["presets"])
        assert any(t["id"] == "sb3-panda-push" for t in archive["templates"])
