"""Instruction requests for persistent Panda sessions, backed by real workflow jobs."""

import copy
import json
import shutil
import subprocess
import time
import uuid
from functools import lru_cache

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from ..application import write_json
from .focus import presets
from .graph import templates


class Instruction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    instruction: str = Field(min_length=1, max_length=1000)
    session: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    budget: int = Field(default=200, ge=1, le=2000)
    policy: str = Field(default="auto", pattern=r"^(auto|pi05|smolvla-cpu)$")


class Launch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    policy: str = Field(default="auto", pattern=r"^(auto|pi05|smolvla-cpu)$")


@lru_cache(maxsize=1)
def cuda_available():
    if not shutil.which("nvidia-smi"):
        return False
    try:
        result = subprocess.run(["nvidia-smi", "-L"], capture_output=True, timeout=5, text=True)
        return result.returncode == 0 and "GPU" in result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def graph(instruction, policy):
    # The scene is chosen explicitly for the application, never guessed from
    # keywords in an instruction. Each request reaches the visual policy intact.
    value = copy.deepcopy(next(t["graph"] for t in templates() if t["id"] == "pi05-libero"))
    config = copy.deepcopy(
        next(p["config"] for p in presets() if p["config"]["task"] == "libero_10/6")
    )
    value["name"] = "Panda instruction session"
    reports = {node["id"] for node in value["nodes"] if node["type"] == "report"}
    value["nodes"] = [node for node in value["nodes"] if node["id"] not in reports]
    value["edges"] = [
        edge
        for edge in value["edges"]
        if edge["source"] not in reports and edge["target"] not in reports
    ]
    for node in value["nodes"]:
        if node["type"] == "task":
            node["parameters"] = {"config": config}
        elif node["type"] == "model":
            node["parameters"] = {
                "recipe": "pi05-libero" if policy == "pi05" else "smolvla-libero",
                "device": "cuda" if policy == "pi05" else "cpu",
            }
        elif node["type"] == "rollout":
            node["parameters"] = {"steps": 10000, "seeds": [0], "interactive": True}
        elif node["type"] == "goal":
            node["parameters"]["text"] = instruction
    # The existing model workflow has no goal node: add its typed goal input.
    if not any(n["type"] == "goal" for n in value["nodes"]):
        value["nodes"].append(
            {
                "id": "goal",
                "type": "goal",
                "position": {"x": 20, "y": 500},
                "parameters": {"text": instruction},
            }
        )
        value["edges"].append(
            {
                "id": "goal-to-adapter",
                "source": "goal",
                "source_port": "goal",
                "target": "adapter",
                "target_port": "goal",
            }
        )
    return value


def install(app, manager):
    def find(request, identity):
        try:
            job = manager(request).get(identity)
        except KeyError:
            raise HTTPException(404, "Robot session not found") from None
        rollouts = [
            n
            for n in job["graph"]["nodes"]
            if n["type"] == "rollout" and n["parameters"].get("interactive")
        ]
        if len(rollouts) != 1 or not any(
            n["type"] == "task" and n["parameters"].get("config", {}).get("backend") == "libero"
            for n in job["graph"]["nodes"]
        ):
            raise HTTPException(404, "Robot session not found")
        root = manager(request).root / identity / rollouts[0]["id"] / "run"
        return job, root

    def queue(root, value):
        identity = uuid.uuid4().hex
        value = {**value, "id": identity, "created_at": time.time()}
        write_json(root / "commands" / f"{time.time_ns()}-{identity}.json", value)
        return value

    @app.get("/api/workbench/robot")
    def configuration():
        gpu = cuda_available()
        return {
            "default_policy": "pi05" if gpu else "smolvla-cpu",
            "cuda_available": gpu,
            "scene": "White and red cups on the table",
            "task": "libero_10/6",
            "policy_note": "π0.5 · NVIDIA GPU"
            if gpu
            else "SmolVLA · CPU. NVIDIA driver unavailable; inference may be slow.",
        }

    @app.post("/api/workbench/robot/instructions", status_code=202)
    def instruct(value: Instruction, request: Request):
        if not value.instruction.strip():
            raise HTTPException(422, "Enter an instruction for the robot")
        if value.session:
            job, root = find(request, value.session)
            if job["status"] not in {"queued", "running"}:
                raise HTTPException(
                    409, "This session has stopped. Reset the scene to start another session."
                )
        else:
            selected = value.policy
            if selected == "auto":
                selected = "pi05" if cuda_available() else "smolvla-cpu"
            if selected == "pi05" and not cuda_available():
                raise HTTPException(
                    409,
                    "π0.5 needs a working NVIDIA GPU. Use the CPU policy or repair the GPU driver.",
                )
            job = manager(request).submit(graph(value.instruction, selected))
            job, root = find(request, job["id"])
        command = queue(
            root, {"kind": "instruction", "instruction": value.instruction, "budget": value.budget}
        )
        return {"session": job["id"], "command": command}

    @app.post("/api/workbench/robot/start", status_code=202)
    def start(value: Launch, request: Request):
        jobs = manager(request)
        with jobs.lock:
            for job in jobs.list():
                if (
                    job["id"] not in jobs.cancelled
                    and job["name"] == "Panda instruction session"
                    and job["status"]
                    in {
                        "queued",
                        "running",
                    }
                ):
                    return {"session": job["id"]}
            selected = value.policy
            if selected == "auto":
                selected = "pi05" if cuda_available() else "smolvla-cpu"
            if selected == "pi05" and not cuda_available():
                raise HTTPException(
                    409,
                    "π0.5 needs a working NVIDIA GPU. Use the CPU policy or repair the GPU driver.",
                )
            job = jobs.submit(graph("Awaiting a robot instruction", selected))
            return {"session": job["id"]}

    @app.get("/api/workbench/robot/{identity}")
    def status(identity: str, request: Request):
        job, root = find(request, identity)
        path = root / "application.json"
        application = json.loads(path.read_text()) if path.is_file() else {"phase": "preparing"}
        messages = []
        for path in sorted((root / "commands").glob("*.json")):
            value = json.loads(path.read_text())
            if value.get("kind") != "instruction":
                continue
            event = root / "events" / (value["id"] + ".json")
            if event.is_file():
                messages.append(json.loads(event.read_text()))
            elif job["status"] in {"failed", "cancelled", "interrupted", "succeeded"}:
                messages.append(
                    {
                        **value,
                        "status": "not_executed",
                        "error": job.get("error")
                        or "The session stopped before this instruction ran.",
                    }
                )
            else:
                messages.append({**value, "status": "queued"})
        return {
            "session": identity,
            "policy": next(n["parameters"] for n in job["graph"]["nodes"] if n["type"] == "model"),
            "job_status": job["status"],
            "error": application.get("error") or job.get("error"),
            "application": application,
            "messages": messages[-100:],
        }

    @app.post("/api/workbench/robot/{identity}/pause")
    def pause(identity: str, request: Request):
        _, root = find(request, identity)
        return queue(root, {"kind": "pause"})

    @app.post("/api/workbench/robot/{identity}/close")
    def close(identity: str, request: Request):
        _, root = find(request, identity)
        queue(root, {"kind": "close"})
        return manager(request).cancel(identity)
