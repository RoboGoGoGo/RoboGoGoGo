"""The focused idea → car policy → user test workflow, using existing learner jobs."""

import io
import json
import tempfile
import uuid
import zipfile
from pathlib import Path

from fastapi import HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from ..car import CarEnvironment, task_config
from ..car_policy import CarPolicy
from ..car_trials import picture, trial


class Training(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    stop_distance: float = Field(default=0.45, ge=0.3, le=0.8)
    steps: int = Field(default=6000, ge=500, le=50000)
    seed: int = Field(default=11, ge=0, le=99980)


class Test(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    run: str = Field(pattern=r"^[0-9a-f]{32}$")
    seed: int = Field(default=300000, ge=300000, le=2**32 - 1)


class Application(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    seed: int = Field(default=300000, ge=300000, le=2**32 - 1)
    run: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class Instruction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1, max_length=256)


def install(app, workspace, online_training):
    root = Path(workspace).resolve().parent

    def car_run(request, identity):
        if len(identity) != 32 or any(c not in "0123456789abcdef" for c in identity):
            raise HTTPException(404, "Car run not found")
        jobs = online_training(request)
        try:
            value = jobs.get(identity, evidence=True)
        except KeyError:
            raise HTTPException(404, "Car run not found") from None
        if value["request"]["environment"]["backend"] != "car":
            raise HTTPException(404, "Car run not found")
        return jobs, value

    def applications(request):
        from ..car_application import CarApplications

        if request.app.state.car_applications is None:
            # Reuse the workbench's manager lock for lazy initialization.
            with request.app.state.jobs.lock:
                if request.app.state.car_applications is None:
                    request.app.state.car_applications = CarApplications(root / "car-applications")
        return request.app.state.car_applications

    def session(request, identity):
        try:
            return applications(request).get(identity)
        except KeyError:
            raise HTTPException(404, "Toy application session not found") from None

    @app.post("/api/car/sessions", status_code=201)
    def open_application(value: Application, request: Request):
        try:
            if value.run is None:
                path = Path(__file__).with_name("car-starter.json")
                origin, name = "bundled", "Trained starter"
            else:
                jobs, saved = car_run(request, value.run)
                if saved["status"] != "completed":
                    raise HTTPException(409, "Finish training before running this policy")
                path = jobs.root / value.run / "car-policy.json"
                origin, name = "workspace", "Your trained policy"
            policy = CarPolicy.load(path)
            metadata = {
                "name": name,
                "family": "SAC",
                "origin": origin,
                "policy_sha256": policy.value["policy_sha256"],
                "checkpoint_sha256": policy.value["checkpoint_sha256"],
            }
            return applications(request).create(policy.config, policy, metadata, value.seed)
        except (ValueError, KeyError, OSError) as error:
            raise HTTPException(422, str(error)) from error

    @app.post("/api/car/sessions/{identity}/instruction")
    def instruct(identity: str, value: Instruction, request: Request):
        try:
            return session(request, identity).command(value.text)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    @app.post("/api/car/sessions/{identity}/step")
    def step_application(identity: str, request: Request):
        try:
            return session(request, identity).step()
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    @app.delete("/api/car/sessions/{identity}")
    def close_application(identity: str, request: Request):
        session(request, identity)
        applications(request).remove(identity)
        return {"closed": True}

    @app.get("/api/car/sessions/{identity}/recording")
    def application_recording(identity: str, request: Request):
        try:
            return FileResponse(
                session(request, identity).recording(), filename="toy-car-episode.zip"
            )
        except ValueError as error:
            raise HTTPException(409, str(error)) from error

    @app.get("/car/", include_in_schema=False)
    def page():
        return FileResponse(Path(__file__).parents[1] / "car.html")

    @app.get("/api/car/preview")
    def preview(seed: int = Query(300000, ge=300000, le=2**32 - 1)):
        env = CarEnvironment(task_config())
        try:
            obs = env.reset(seed)
            return {
                **env.scene(),
                "step": 0,
                "sensors": obs.state.tolist(),
                "camera": picture(obs.images["front"]),
            }
        finally:
            env.close()

    @app.post("/api/car/train", status_code=202)
    def train(value: Training, request: Request):
        try:
            return online_training(request).submit(
                {
                    "environment": task_config(value.stop_distance).to_dict(),
                    "steps": value.steps,
                    "seed": value.seed,
                    "workers": 1,
                    "net_arch": [64, 64],
                    "batch_size": 128,
                    "buffer_size": 20000,
                    "learning_starts": 300,
                    "eval_every": 3000,
                    "checkpoint_every": 3000,
                    "eval_seeds": list(range(200000, 200010)),
                    "normalize": False,
                }
            )
        except (ValueError, KeyError, OSError) as error:
            raise HTTPException(422, str(error)) from error

    @app.get("/api/car/runs")
    def runs(request: Request):
        return [
            value
            for value in online_training(request).list()
            if value["request"]["environment"]["backend"] == "car"
        ]

    @app.get("/api/car/runs/{identity}")
    def run(identity: str, request: Request):
        _, value = car_run(request, identity)
        return value

    @app.get("/api/car/runs/{identity}/policy")
    def download(identity: str, request: Request):
        jobs, value = car_run(request, identity)
        path = jobs.root / identity / "car-policy.json"
        if value["status"] != "completed" or not path.is_file():
            raise HTTPException(409, "Finish training before exporting this car policy")
        try:
            CarPolicy.load(path)
        except (ValueError, KeyError, OSError) as error:
            raise HTTPException(409, str(error)) from error
        return FileResponse(path, filename="car-policy.json", media_type="application/json")

    @app.get("/api/car/runs/{identity}/toy")
    def toy(identity: str, request: Request):
        from ..toy_bundle import export

        jobs, value = car_run(request, identity)
        policy = jobs.root / identity / "car-policy.json"
        if value["status"] != "completed" or not policy.is_file():
            raise HTTPException(409, "Finish training before exporting the toy runtime")
        try:
            with tempfile.TemporaryDirectory(prefix="robogogogo-toy-") as temporary:
                directory = Path(temporary) / "toy"
                export(policy, directory)
                data = io.BytesIO()
                with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
                    for path in sorted(directory.rglob("*")):
                        if path.is_file():
                            archive.write(path, path.relative_to(directory))
            return Response(
                data.getvalue(),
                media_type="application/zip",
                headers={"Content-Disposition": 'attachment; filename="robogogogo-toy.zip"'},
            )
        except (ValueError, KeyError, OSError) as error:
            raise HTTPException(409, str(error)) from error

    @app.post("/api/car/test")
    def test(value: Test, request: Request):
        jobs, run = car_run(request, value.run)
        path = jobs.root / value.run / "car-policy.json"
        if run["status"] != "completed" or not path.is_file():
            raise HTTPException(409, "Finish training before testing its policy")
        try:
            policy = CarPolicy.load(path)
            identity = uuid.uuid4().hex
            directory = root / "car-tests" / identity
            directory.mkdir(parents=True)
            result = trial(policy, value.seed, directory=directory, playback=True)
            result.update(
                id=identity,
                training_run=value.run,
                stop_distance_m=policy.config.kwargs["stop_distance_m"],
            )
            (directory / "result.json").write_text(
                json.dumps(result, indent=2, allow_nan=False) + "\n"
            )
            return result
        except (ValueError, KeyError, OSError) as error:
            raise HTTPException(422, str(error)) from error

    @app.get("/api/car/tests/{identity}/recording")
    def recording(identity: str):
        if len(identity) != 32 or any(c not in "0123456789abcdef" for c in identity):
            raise HTTPException(404, "Car test not found")
        path = root / "car-tests" / identity / "episode.zip"
        if not path.is_file():
            raise HTTPException(404, "Car test not found")
        return FileResponse(path, filename=f"car-{identity}.zip")
