"""Describe the existing RoboPolicy fine-tuning route without starting a job."""

import json
import shlex
from pathlib import Path

from ...packages.builtins import model_recipes
from .focus import profile


def guide(checkout=None):
    selected = profile()
    model = next(item for item in model_recipes() if item["id"] == selected["default_template"])
    policy = Path(checkout).resolve().parent / "robopolicy" if checkout else None
    source = None
    available = False
    for candidate in ["runs/public-data/libero", "runs/datasets/libero"] if policy else []:
        source = policy / candidate
        if not (source / "dataset-source.json").is_file():
            continue
        try:
            manifest = json.loads((source / "dataset-source.json").read_text())
            available = (
                manifest.get("revision") == selected["dataset"]["revision"]
                and manifest.get("complete") is True
                and (source / "data/meta/info.json").is_file()
                and any((source / "data/data").rglob("*.parquet"))
                and any((source / "data/videos").rglob("*.mp4"))
            )
        except (OSError, ValueError):
            pass
        if available:
            break
    tokenizer = "runs/pretrained/pi05-tokenizer"
    if policy and (policy / "runs/pretrained/pi05-tokenizer-v2/data/tokenizer.json").is_file():
        tokenizer += "-v2"
    dataset = str(source.relative_to(policy)) if available else "runs/datasets/libero"
    train = shlex.join([
        ".venv-pi05/bin/robopolicy", "train", "--recipe", "pi05-libero",
        "--dataset", dataset, "--pretrained", "runs/pretrained/pi05-libero",
        "--model-assets", tokenizer,
        "--steps", "2000", "--batch-size", "2", "--seed", "0", "--device", "cuda",
    ])
    setup = []
    if not policy or not (policy / ".venv-pi05/bin/robopolicy").is_file():
        setup.append("make setup-pi05 PYTHON=python3.12 TORCH=cu132")
    if not available:
        setup.append(shlex.join([
            ".venv-pi05/bin/robopolicy", "dataset", "download", "--repo-id", "lerobot/libero",
            "--revision", selected["dataset"]["revision"],
            "--output", "runs/datasets/libero", "--max-gb", "3",
        ]))
    if not policy or not (policy / "runs/pretrained/pi05-libero/data/model.safetensors").is_file():
        setup.append(shlex.join([
            ".venv-pi05/bin/robopolicy", "model", "download", "--repo-id", model["repository"],
            "--revision", model["revision"], "--output", "runs/pretrained/pi05-libero",
            "--max-gb", "12",
        ]))
    if not policy or not (policy / tokenizer / "data/tokenizer.json").is_file():
        setup.append(f".venv-pi05/bin/robopolicy model pi05-tokenizer --output {tokenizer}")
    return {
        "profile": selected["id"],
        "recipe": "pi05-libero",
        "working_directory": str(policy) if policy and policy.is_dir() else "RoboPolicy checkout",
        "dataset": {
            **selected["dataset"],
            "files_present": available,
            "directory": str(source) if available else None,
            "presence_note": "Local metadata and directories checked. Training verifies the source manifest and file hashes.",
        },
        "setup_commands": setup,
        "training_commands": [
            'PANDA_RUN="runs/panda-libero-$(date -u +%Y%m%dT%H%M%S)"',
            train + ' --output "$PANDA_RUN"',
        ],
        "release_commands": [
            'PANDA_RELEASE_VERSION="0.1.0-$(date -u +%Y%m%dT%H%M%S)"',
            '.venv-pi05/bin/robopolicy release prepare --artifact "$PANDA_RUN" '
            '--evidence "$PANDA_RUN/offline-validation.json" '
            '--output "runs/releases/panda-libero/$PANDA_RELEASE_VERSION" '
            '--model-id panda-libero --version "$PANDA_RELEASE_VERSION" --license gemma',
        ],
        "requirements": "Linux, compatible NVIDIA GPU and the isolated RoboPolicy pi05 runtime. Memory requirements depend on the checkpoint and training configuration.",
        "scope": "Fine-tuning starts in the terminal through RoboPolicy. This page does not launch a training job. Offline validation and fresh simulation outcomes are separate results.",
    }
