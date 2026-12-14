"""Instruction-driven application sessions over the existing environment/Policy contracts."""

import json
import threading
import uuid
from pathlib import Path

from .car import CarEnvironment
from .car_trials import picture
from .car_voice import intent
from .contracts import Policy
from .episodes import EpisodeWriter


class CarSession:
    def __init__(self, directory, config, policy: Policy, metadata, seed):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=False)
        self.identity = self.directory.name
        self.environment = CarEnvironment(config)
        self.policy, self.metadata, self.seed = policy, metadata, seed
        self.observation = self.environment.reset(seed)
        self.writer = EpisodeWriter(
            self.directory, self.environment.spec, self.observation, seed=seed, policy=metadata
        )
        self.status, self.running = "ready", False
        self.message = "Enter an instruction to move the car."
        self.instruction, self.commands = "", []
        self.success, self.error = False, None
        self.closed = False
        self.lock = threading.RLock()

    def snapshot(self):
        return {
            "id": self.identity,
            "status": self.status,
            "running": self.running,
            "message": self.message,
            "instruction": self.instruction,
            "seed": self.seed,
            "success": self.success,
            "error": self.error,
            "policy": self.metadata,
            "frame": {
                **self.environment.scene(),
                "step": self.environment.steps,
                "sensors": self.observation.state.tolist(),
                "camera": picture(self.observation.images["front"]),
            },
        }

    def _append(self, action):
        result = self.environment.step(action)
        self.writer.append(action, result)
        self.observation = result.observation
        self.success = result.success
        if result.terminated or result.truncated:
            self.running = False
            self.status = result.diagnostics["car"]["reason"]
            self.message = (
                "Arrived and stopped in front of the red ball."
                if self.success
                else "Attempt ended: "
                + self.status.replace("_", " ")
                + ". Reset the scene to try again."
            )
            self._save(self.status)

    def command(self, text):
        with self.lock:
            if self.closed:
                raise ValueError("This application session is closed")
            command = intent(text)
            self.commands.append(
                {"step": self.environment.steps, "instruction": text, "intent": command}
            )
            self.instruction = text
            self.running = False
            if command != "approach":
                status = "stopped" if command == "stop" else "unsupported_instruction"
                message = (
                    "Stopped. Enter an approach instruction to continue."
                    if command == "stop"
                    else "This toy understands “go to the red ball” and “stop”. The car is stopped."
                )
                if self.environment.steps and not self.environment.done:
                    self._append([0.0, 0.0])
                else:
                    self.environment.last_action[:] = 0
                self.status, self.message = status, message
            elif self.environment.done:
                self.message = "This attempt has ended. Reset the scene for a new instruction."
            else:
                self.running, self.status = True, "running"
                self.message = "Approaching the red ball."
            self._write_state()
            return self.snapshot()

    def step(self):
        with self.lock:
            if self.closed:
                raise ValueError("This application session is closed")
            if self.running:
                try:
                    action = self.environment.spec.validate_action(
                        self.policy.act(self.observation, instruction=self.instruction)
                    )
                    self._append(action)
                except Exception as error:
                    self.running, self.status, self.error = False, "error", str(error)
                    self.message = "The policy could not run. The attempt has been retained."
                    self.environment.last_action[:] = 0
                    self._save("error")
            return self.snapshot()

    def _write_state(self):
        (self.directory / "session.json").write_text(
            json.dumps(
                {
                    "schema": "robogogogo-car-application-v1",
                    "id": self.identity,
                    "seed": self.seed,
                    "policy": self.metadata,
                    "status": self.status,
                    "steps": self.environment.steps,
                    "success": self.success,
                    "instructions": self.commands,
                    "error": self.error,
                },
                indent=2,
                allow_nan=False,
            )
            + "\n"
        )

    def _save(self, reason):
        self._write_state()
        path = self.directory / "episode.zip"
        if self.writer.results and not path.exists():
            self.writer.metadata["application_instructions"] = list(self.commands)
            self.writer.save(path, end_reason=reason)

    def recording(self):
        with self.lock:
            if not self.writer.results:
                raise ValueError("Run an instruction before downloading a recording")
            final = self.directory / "episode.zip"
            if final.is_file():
                return final
            path = self.directory / f"snapshot-{self.environment.steps}.zip"
            if not path.exists():
                self.writer.metadata["application_instructions"] = list(self.commands)
                self.writer.save(path, end_reason=self.status)
            self._write_state()
            return path

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.running = False
            try:
                self._save(self.status if self.environment.done else "session_closed")
            finally:
                self.writer.close()
                self.environment.close()
                self.closed = True


class CarApplications:
    def __init__(self, root):
        self.root, self.sessions, self.lock = Path(root), {}, threading.RLock()

    def create(self, config, policy, metadata, seed):
        with self.lock:
            if len(self.sessions) >= 16:
                raise ValueError("Close an existing toy session before opening another")
            session = CarSession(self.root / uuid.uuid4().hex, config, policy, metadata, seed)
            self.sessions[session.identity] = session
            return session.snapshot()

    def get(self, identity):
        with self.lock:
            return self.sessions[identity]

    def remove(self, identity):
        with self.lock:
            self.sessions.pop(identity).close()

    def close(self):
        with self.lock:
            for session in self.sessions.values():
                session.close()
            self.sessions.clear()
