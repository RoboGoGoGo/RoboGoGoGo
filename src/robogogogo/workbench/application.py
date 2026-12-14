"""Persistent native robot execution with language commands and recorded attempts."""

import json
import signal
import threading
import time
from dataclasses import replace
from pathlib import Path

from .backends import make_environment
from .episodes import EpisodeWriter
from .live import ScenePublisher
from .policies import ProcessPolicy


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, allow_nan=False))
    temporary.replace(path)


def run_application(
    config,
    output,
    *,
    policy_command,
    seed=0,
    policy_timeout=600,
    environment_factory=make_environment,
    policy_factory=ProcessPolicy,
    stop_event=None,
):
    output = Path(output)
    commands, events = output / "commands", output / "events"
    commands.mkdir(parents=True, exist_ok=True)
    events.mkdir(parents=True, exist_ok=True)
    stop = stop_event if stop_event is not None else threading.Event()
    previous_signal = None
    if stop_event is None:
        previous_signal = signal.signal(signal.SIGTERM, lambda *_: stop.set())
    env = controller = writer = active = observation = None
    processed, executed, errors = set(), 0, 0
    publisher = ScenePublisher(output / "live.json")
    state = {"phase": "creating_scene", "active_command": None, "step": 0, "error": None}

    def publish(phase, *, force=True):
        state.update(phase=phase, step=executed, updated_at=time.time())
        write_json(output / "application.json", state)
        if observation is not None:
            publisher.publish(
                env.spec,
                observation,
                phase=phase,
                step=executed,
                seed=seed,
                policy={
                    **getattr(controller, "metadata", {}),
                    "effective_instruction": active["instruction"] if active else None,
                },
                force=force,
            )

    def finish(reason, error=None):
        nonlocal writer, active
        if active is None:
            return
        active.update(
            status=reason,
            finished_at=time.time(),
            error=error,
            goal_success=None,
            native_task_success=active.get("native_task_success"),
        )
        if writer is not None:
            try:
                if active["steps"]:
                    name = f"command-{active['id']}.zip"
                    writer.save(output / name, end_reason=reason)
                    active["recording"] = name
            finally:
                writer.close()
                writer = None
        write_json(events / (active["id"] + ".json"), active)
        state["active_command"] = None
        active = None
        rows = [json.loads(path.read_text()) for path in sorted(events.glob("*.json"))]
        write_json(
            output / "summary.json",
            {
                "schema": "robogogogo-application-session-v1",
                "tasks": [env.spec.config.to_dict()],
                "episodes": [
                    {**row, "task_index": 0, "seed": seed, "success": None} for row in rows
                ],
                "completed": len(rows),
                "errors": sum(row["status"] == "error" for row in rows),
                "success_rate": None,
                "scope": "Instruction attempts; language-goal completion is unverified.",
            },
        )

    try:
        # A command budget never resets the native scene. The session itself has
        # a bounded lifetime; reset is a separate, explicit user operation.
        env = environment_factory(replace(config, max_steps=10000))
        observation = env.reset(seed)
        write_json(output / "summary.json", {"episodes": [], "completed": 0, "errors": 0})
        if hasattr(env, "application_feedback"):
            env.application_feedback()
        publish("loading_policy")
        controller = policy_factory(policy_command, env.spec, seed=seed, timeout=policy_timeout)
        if getattr(controller, "metadata", {}).get("uses_instruction") is False:
            raise ValueError("This robot application requires a language-conditioned policy")
        publish("waiting_instruction")
        while not stop.is_set():
            for path in sorted(commands.glob("*.json")):
                if path.name in processed:
                    continue
                if path.stat().st_size > 8192:
                    raise ValueError("Robot command exceeds its size limit")
                value = json.loads(path.read_text())
                processed.add(path.name)
                kind = value.get("kind")
                if kind in {"pause", "close"}:
                    finish("paused")
                    publish("paused")
                    if kind == "close":
                        stop.set()
                    continue
                if kind != "instruction":
                    raise ValueError("Unknown robot command")
                instruction, budget, identity = (
                    value.get("instruction"),
                    value.get("budget"),
                    value.get("id"),
                )
                if (
                    not isinstance(instruction, str)
                    or not instruction.strip()
                    or len(instruction) > 1000
                    or type(budget) is not int
                    or not 1 <= budget <= 2000
                    or not isinstance(identity, str)
                    or len(identity) != 32
                    or any(c not in "0123456789abcdef" for c in identity)
                ):
                    raise ValueError("Invalid instruction command")
                finish("replaced")
                controller.reset(env.spec, seed=seed)
                configure_goal = getattr(env, "configure_episode_goal", None)
                if configure_goal:
                    configure_goal(instruction)
                if hasattr(env, "terminate_on_success"):
                    env.terminate_on_success = False
                active = {
                    **value,
                    "status": "running",
                    "steps": 0,
                    "started_at": time.time(),
                    "simulation_start": float(observation.timestamp),
                    "goal_success": None,
                    "observed_grasps": [],
                }
                state["active_command"] = identity
                writer = EpisodeWriter(
                    output,
                    env.spec,
                    replace(observation, timestamp=0.0),
                    seed=seed,
                    policy={
                        "name": "instruction-application",
                        "runtime": {
                            **getattr(controller, "metadata", {}),
                            "effective_instruction": instruction,
                            "continuous_session": True,
                            "session_simulation_start": active["simulation_start"],
                            "session_command_id": identity,
                        },
                    },
                )
                write_json(events / (identity + ".json"), active)
                publish("running")
            if active is None or stop.is_set():
                time.sleep(0.05)
                continue
            action = env.spec.validate_action(
                controller.act(observation, instruction=active["instruction"])
            )
            # A pause arriving during inference takes effect before another
            # physics step, rather than applying an already obsolete action.
            if any(p.name not in processed for p in commands.glob("*.json")):
                continue
            result = env.step(action)
            observation = result.observation
            executed += 1
            active["steps"] += 1
            active["native_task_success"] = result.success
            relative = replace(observation, timestamp=active["steps"] / config.control_hz)
            writer.append(action, replace(result, observation=relative))
            feedback = getattr(env, "application_feedback", lambda: {})()
            state["feedback"] = feedback
            for held in feedback.get("held_objects", []):
                if held not in active["observed_grasps"]:
                    active["observed_grasps"].append(held)
            publish("running", force=False)
            if result.terminated or result.truncated:
                finish("scene_limit")
                stop.set()
            elif active["steps"] >= active["budget"]:
                finish("attempt_finished")
                publish("waiting_instruction")
    except Exception as error:
        errors = 1
        state["error"] = f"{type(error).__name__}: {error}"
        finish("error", state["error"])
        raise
    finally:
        finish("interrupted")
        publish("error" if errors else "closed")
        for resource in (controller, env):
            if resource is not None and hasattr(resource, "close"):
                resource.close()
        if previous_signal is not None:
            signal.signal(signal.SIGTERM, previous_signal)
    return {"completed": 1, "errors": errors, "steps": executed, "application": True}
