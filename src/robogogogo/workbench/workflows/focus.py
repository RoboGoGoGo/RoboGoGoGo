"""The active Panda/LIBERO catalog; historical workflows remain executable."""

import copy
import json
from importlib.resources import files


def profile():
    return json.loads(files(__package__).joinpath("panda-libero.json").read_text())


def presets():
    selected = profile()
    return [
        {
            "id": "panda-" + task["suite"].replace("_", "-") + f"-{task['index']}",
            "name": f"{task['suite'].replace('_', ' ').upper()} · {task['instruction']}",
            "description": task["instruction"],
            "category": task["suite"],
            "assets": [],
            "requirements": "LIBERO assets and a compatible Panda policy; learned execution requires the model runtime.",
            "config": {
                "backend": selected["backend"],
                "task": f"{task['suite']}/{task['index']}",
                "instruction": task["instruction"],
                "robots": selected["robots"],
                "cameras": selected["cameras"],
                "camera_size": selected["camera_size"],
                "control_hz": selected["control_hz"],
                "max_steps": 600 if task["suite"] == "libero_10" else 400,
                "kwargs": {
                    "state_mode": selected["state_mode"],
                    "settle_steps": 10,
                    "settle_action": [0, 0, 0, 0, 0, 0, -1],
                },
            },
        }
        for task in selected["tasks"]
    ]


def active_config(config):
    return config.get("backend") == "libero" and config.get("robots") == ["Panda"]


def catalog(all_templates, all_models):
    selected = profile()
    active = presets()
    models = {
        model["id"]: model
        for model in all_models
        if model["id"] in selected["model_recipes"]
    }
    templates = []
    for original in all_templates:
        value = copy.deepcopy(original)
        if value["id"] in {"policy", "dataset", "vla"}:
            for node in value["graph"]["nodes"]:
                if node["type"] == "task":
                    node["parameters"] = {"config": copy.deepcopy(active[0]["config"])}
                elif node["type"] == "goal":
                    node["parameters"]["text"] = active[0]["config"]["instruction"]
            templates.append(value)
        elif value["id"] in {
            "sample", "vla-demo", "vla", "smolvla-libero", "pi05-libero", "planned-policy"
        }:
            templates.append(value)
    templates.sort(key=lambda item: item["id"] != selected["default_template"])
    return selected, active, templates, [models[key] for key in selected["model_recipes"]]
