"""The Panda training handoff detects local data without claiming training occurred."""

import json
import shlex

from robogogogo.workbench.workflows.focus import profile
from robogogogo.workbench.workflows.panda_training import guide


def test_fresh_install_has_setup_and_no_training_side_effects(tmp_path):
    checkout = tmp_path / "robogogogo"
    checkout.mkdir()
    value = guide(checkout)
    assert not value["dataset"]["files_present"]
    assert len(value["setup_commands"]) == 4
    assert profile()["dataset"]["revision"] in value["setup_commands"][1]
    assert not (tmp_path / "robopolicy").exists()
    argv = shlex.split(value["training_commands"][1])
    assert argv[argv.index("--recipe") + 1] == "pi05-libero"
    assert argv[argv.index("--output") + 1] == "$PANDA_RUN"
    assert '"$PANDA_RUN/offline-validation.json"' in value["release_commands"][1]


def test_local_data_presence_requires_the_selected_revision_and_payload(tmp_path):
    checkout = tmp_path / "robogogogo"
    checkout.mkdir()
    source = tmp_path / "robopolicy/runs/datasets/libero"
    (source / "data/meta").mkdir(parents=True)
    (source / "data/meta/info.json").write_text("{}")
    manifest = source / "dataset-source.json"
    value = {"complete": True, "revision": profile()["dataset"]["revision"]}
    manifest.write_text(json.dumps(value))
    assert not guide(checkout)["dataset"]["files_present"]
    for path in ["data/data/chunk-000/file-000.parquet", "data/videos/scene/file-000.mp4"]:
        file = source / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"presence fixture")
    found = guide(checkout)
    assert found["dataset"]["files_present"]
    assert "--dataset runs/datasets/libero" in found["training_commands"][1]
    value["revision"] = "another-revision"
    manifest.write_text(json.dumps(value))
    assert not guide(checkout)["dataset"]["files_present"]
