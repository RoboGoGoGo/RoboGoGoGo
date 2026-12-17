# RoboGoGoGo

**Run robot policies in simulation, watch what the robot does and replay the evidence.**
RoboGoGoGo connects tasks, policies, cameras and evaluators. Run a single
episode from Python, work through a scene in the browser, or compare
checkpoints on the same tasks and reset seeds.

![Recorded Panda Lift episode in the workflow editor, with the task, goal, policy, simulation and inspection nodes alongside camera playback](docs/images/reference-lift-verified.png)

*Recorded playback of the Panda Lift reference experiment in the workflow
editor.* The policy in this example uses robot and object state. The camera
shows what happened during execution. The live instruction interface uses
a different setup with a Franka Panda in LIBERO.

[Quickstart](#run-with-robophysics) · [Browser](#run-the-browser-application) · [Python](#control-the-robot-in-python) · [Recordings](#inspect-a-recording) · [Workflows](#run-a-workflow) · [Evaluation](#compare-policy-versions) · [Development](#development)

## Choose a starting point

| I want to… | Start with | What I need |
| --- | --- | --- |
| Run a simulation and verify the recording | The `push` example below | Python, Git and a CPU |
| Write my own controller | The Python environment loop | The same base install |
| Give instructions to a simulated arm | **Start** in the browser | Application dependencies, simulator assets and a compatible model |
| Connect an environment, a policy and an episode viewer | The workflow editor at `/workbench/` | The local application and the selected runtime |
| Compare checkpoints | **Runs → Compare policy runs** | Compatible policies, task definitions and reset seeds |
| Share a reusable workflow | The standalone [package SDK](packages/robogogogo-sdk) | Python and JSON Schema validation |

## Run with RoboPhysics

Use Python 3.12 and Git. The base install has one direct runtime dependency,
[RoboPhysics](https://github.com/RoboGoGoGo/RoboPhysics), which brings in NumPy.
The first experiment needs no GPU, model download or browser.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install "git+https://github.com/RoboGoGoGo/RoboGoGoGo.git"
robogogogo physics example push push.json
robogogogo run --config push.json --seed 0 --output runs/push
robogogogo physics replay runs/push/task-000-seed-0.zip
```

Use a fresh path for each export and run. In PowerShell, activate the
environment with `.venv\Scripts\Activate.ps1`.

The task starts a ball at x = 0.095 m. A sliding robot can apply up to
2 N in either direction. The target is x = 0.22 m with a 0.02 m tolerance.
The default random policy runs for up to 25 control intervals at 25 Hz.

In the seed 0 run, the robot missed the goal. Replay reported
`"verified": true` and `"frames": 26`. The first frame records the reset,
and the remaining frames follow the 25 actions. A replay can reproduce
a failed attempt exactly.

### Inspect a manipulation episode in 3D

Choose `door`, `drawer` or `gripper` as the example name. To record and inspect a door
trial, run the following commands and open `door.html` in a WebGL 2 browser.

```sh
robogogogo physics example door door.json
robogogogo run --config door.json --seed 7 --output runs/door
robogogogo physics replay runs/door/task-000-seed-7.zip --html door.html
```

The default random controller missed the goal at seed 7. Replay verified
all 51 frames. It checks state, timestamps, RGB frames and outcomes before
writing a new HTML file. Drag to orbit and click a sensor to plot it.
For a scripted comparison, run `python -m robophysics.viewer door` and
change the robot torque. The viewer comes with the base installation.

### Try a powered machine

The second scene couples a robot arm to a tap, motor, pump and spring
scale. Its goal is to deliver 40 mL. Run an eight-step environment check
with zero actions to test the interface and recording path.

```sh
robogogogo physics example station station.json
python -m robogogogo integrations check-environment --config station.json --output runs/station-check --steps 8
robogogogo physics replay runs/station-check/episode.zip
```

The check produces nine frames. The zero-action controller leaves the
tap closed. The task exposes arm position and speed, estimated fill
volume, current, winding temperature and handle load.

### Edit the scene

Open `push.json` in an editor. Each of these fields changes a different
part of the experiment.

| Field | Effect |
| --- | --- |
| `instruction` | Text sent to a policy that consumes language |
| `control_hz` and `max_steps` | Control frequency and episode horizon |
| `cameras` and `camera_size` | Named views and image height and width. Use `[]` for no cameras. |
| `kwargs.scene.model` | Robot URDF, objects, initial poses, friction and solver settings |
| `kwargs.scene.sensors` | Ordered observations, units, noise and delays |
| `kwargs.scene.goal` | Sensor field, target and tolerance used for scoring |
| `kwargs.device` | CPU or CUDA execution for the physics |

If you change the requested target, update the physical goal and the
instruction together. With no goal, the reward is zero and success is
unknown. The [scene specification](https://github.com/RoboGoGoGo/RoboPhysics/blob/main/docs/tasks.md)
covers custom assemblies and control bounds.

For CUDA on a supported NVIDIA system, install the extra and export a
new configuration. The camera renderer runs on CPU.

```sh
python -m pip install "robogogogo[physics-cuda] @ git+https://github.com/RoboGoGoGo/RoboGoGoGo.git"
robogogogo physics example push push-cuda.json --device cuda
robogogogo run --config push-cuda.json --seed 0 --output runs/push-cuda
```

## Control the robot in Python

What changes if the robot actually pushes the ball? This loop resets the
same environment before each trial. It uses `push.json` from the quickstart.

```python
import json
from pathlib import Path

from robogogogo.workbench.backends import make_environment
from robogogogo.workbench.contracts import TaskConfig

config = TaskConfig.from_dict(json.loads(Path("push.json").read_text()))
env = make_environment(config)
try:
    for force in (0.0, 2.0):
        observation = env.reset(seed=7)
        x = env.spec.state_names.index("ball.0")
        for _ in range(12):
            step = env.step([force])
            observation = step.observation
        print(force, observation.timestamp, observation.state[x], step.success)
finally:
    env.close()
```

| Command | Simulated time | Ball x | Reward | Inside tolerance |
| ---: | ---: | ---: | ---: | --- |
| 0 N | 0.48 s | 0.0950 m | −0.1250 | No |
| 2 N | 0.48 s | 0.2254 m | −0.0054 | Yes |

Reward is the negative absolute distance to the target in metres. The
ball can roll out of tolerance on a later step. For a feedback controller,
choose the next action from the latest observation and respect the action
bounds, termination and truncation signals.

## Inspect a recording

The quickstart creates the following files under `runs/push/`.

| File | Contents |
| --- | --- |
| `protocol.json` | Experiment configuration |
| `summary.json` | Run results, errors and aggregate outcomes |
| `task-000-seed-0.json` | Record for the individual trial |
| `task-000-seed-0.zip` | Episode metadata, numerical trajectory and camera frames |

You can read an episode with the Python standard library and NumPy.

```python
from io import BytesIO
from zipfile import ZipFile

import numpy as np

with ZipFile("runs/push/task-000-seed-0.zip") as episode:
    with np.load(BytesIO(episode.read("trajectory.npz")), allow_pickle=False) as data:
        print(data["state"].shape, data["action"].shape)  # (26, 6) (25, 1)
        print(data["timestamp"][[0, -1]])                 # [0. 1.]
        if data["success_known"][-1]:
            print("Final goal reached", bool(data["success"][-1]))
    print(sum(name.startswith("rgb/") for name in episode.namelist()))
```

Action `i` connects state `i` to state `i + 1`. Rewards, termination,
truncation and success flags follow the action index. Camera files under
`rgb/0/` follow the state index. The archive also includes `episode.json`.

Replay constructs a fresh simulation using the recorded configuration,
seed and actions. It checks model identity, timestamps, sensor values,
RGB pixels, rewards and outcomes. Keep the same software and device for
exact comparisons. Save an independent archive digest for provenance.

For parallel data collection, send the same JSON to
[RoboScenario](https://github.com/RoboGoGoGo/RoboScenario). It records
a batch in a directory and can include depth and instance labels for a
selected world. Replay each format with its originating application.

## Run the browser application

The interactive application focuses on **Franka Panda in LIBERO** with
scene and wrist cameras and native pose control. Use Python 3.12 or 3.13.
The checkout launcher prepares the application environment and serves
the bundled frontend. Node.js is only needed for frontend development.

```sh
git clone https://github.com/RoboGoGoGo/RoboGoGoGo.git
cd RoboGoGoGo
./robogogogo
```

Open **http://127.0.0.1:8765/**. First use can download simulator assets,
a model checkpoint and an isolated runtime. The automatic path selects
π0.5 with a compatible NVIDIA GPU or SmolVLA on CPU. CPU inference can
be slow. To install the browser dependencies manually in a checkout,
use `python -m pip install -e '.[app]'`.

```sh
./robogogogo --no-browser
./robogogogo --port 8876 --workspace /path/to/workspace
./robogogogo doctor --self-test
```

### Send an instruction

1. Open **Start** and wait for the live scene and policy to load.
2. Describe an object and action visible in the scene. Select **Send instruction**.
3. Switch between the scene and wrist views. Use **Pause** to stop stepping.
4. Send a follow-up to keep the current robot and object poses. A new
   instruction clears cached action chunks.
5. Use **Reset scene** to start again. Open run details to check setup,
   logs, recordings and errors.

**Current policies can repeat a benchmark routine when the instruction
changes.** Try asking for a different object and then for the robot to
stay still from matched starts. Inspect which object moved. An accepted
instruction, a successful native task and a fulfilled user request are
three different observations.

### Available functions

| Page | What you can do |
| --- | --- |
| **Start** | Send instructions, change camera, pause and restart the scene |
| **Simulate** | Configure compatible tasks and policies and inspect results |
| **Train** | Prepare a RoboPolicy fine-tuning command for a dataset |
| **Runs** | Reopen recordings, compare policies, inspect failed trials and resume evaluations |
| **Library** | Browse 40 tasks across LIBERO Spatial, Object, Goal and LIBERO-10, plus models, datasets and packages |
| **Help / Settings** | Check setup, storage paths, format contracts and optional connections |

The default checkout workspace is `runs/visual-workbench`. An installed
application defaults to `~/.local/share/robogogogo`. Paths refer to the
machine running the server. Use `--workspace` to keep experiments separate.

## Run a workflow

A workflow connects an environment and a goal to a policy, sends the
result to a simulation node and routes recorded episodes to an inspector.
The screenshot above shows this pattern with a learned policy. You can
exercise it with a random baseline from the root of a checkout.

```sh
python -m pip install -e .
python -m robogogogo.workbench workflow examples/integrations/robophysics/workflow.json --workspace runs/workflow
```

This [example graph](examples/integrations/robophysics/workflow.json)
runs the push task for 12 steps and produces a playback report. Open
`/workbench/` in the application to import the JSON, inspect connections
and change the graph. Recorded playback shows saved observations. Live
inference computes actions from new observations.

### Share a workflow

A plain workflow JSON is useful when everyone already has the same
runtime and files. To share versioned dependencies, install the included
Pendulum examples in order and export a bundle from the checkout.

```sh
./robogogogo package install examples/packages/pendulum-environment
./robogogogo package install examples/packages/zero-policy
./robogogogo package install examples/packages/pendulum-pipeline
./robogogogo package install examples/packages/pendulum-workflow
./robogogogo package export --id example/pendulum-workflow --version 0.1.0 --include-dependencies --output runs/pendulum-bundle.zip
```

The bundle pins the four manifests and their file inventories. The
consuming computer still needs the runtime adapter. A separate settings
profile can change defaults such as step count. See the [standalone SDK](packages/robogogogo-sdk)
for verification without launching the application.

## Compare policy versions

1. Open **Runs → Compare policy runs → Configure evaluation**.
2. Choose environments, policies, distinct reset seeds and a step budget.
   Two policies on three tasks with four seeds schedule 24 trials.
3. Select **Validate evaluation** to check graph connections, local model
   structure, camera inputs and action compatibility before execution.
4. Run the suite. Open individual cases to inspect the graph snapshot,
   logs, recordings and native result.
5. Save the resolved specification and results together. Compare paired
   seeds to identify individual successes lost or recovered by a change.

The application stores the evaluation under
`<workspace>/evaluations/<evaluation-id>/evaluation.json`. **Resume unfinished
cases** keeps completed cases and retries the unfinished policy and
environment pairs. A case interrupted partway through its seeds reruns
that case's seed list. The original attempt remains available.

### Current limits

| Signal | What it establishes |
| --- | --- |
| Instruction accepted | The request reached the interface or policy queue. |
| Contact and lift | The diagnostic observed both fingers in contact for five steps and lift above 3 cm. |
| Native success | The simulator's original task criterion was met. |
| Requested goal | Requires a checker for that goal. Otherwise the result is unknown. |
| Verified replay | Recorded observations and scores were reproduced under the recorded settings. |

An instruction override leaves the native checker in place. The evaluation
suite reports an aggregate native success rate only when every scheduled
trial has a known result without trial errors. Inspect failed and unknown
cases before interpreting a score. Physical robot deployment is outside
the current application.

## Train and bring back a checkpoint

[RoboPolicy](https://github.com/RoboGoGoGo/RoboPolicy) handles training,
dataset provenance and release creation. The Train page prepares the
terminal handoff. Optimization runs in RoboPolicy's environment.

1. Inspect the recorded episodes. Keep failures and control trials
   labeled, and reserve unseen layouts before training.
2. Choose a dataset and recipe with matching camera order, robot state,
   action semantics and control rate. The [Panda/LIBERO recipe](https://github.com/RoboGoGoGo/RoboPolicy/blob/main/docs/pi05-libero.md)
   describes the π0.5 fine-tuning route.
3. Prepare an inference release with weights, processors, model card,
   data provenance and evaluation evidence. Keep optimizer state in the
   training checkpoint.
4. Inspect the release under **Library → Models**. For supported bindings,
   open the simulation workflow and evaluate it on the reserved cases.

The [Panda Lift reference](docs/reference-experiment.md) uses robomimic
demonstrations and a recurrent behavior-cloning policy. Its privileged
object-state input limits what the result says about camera-based control.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| The CLI works but the browser fails to start | Run the checkout launcher or install `.[app]` in the application environment. |
| The first live run takes a long time | Check runtime setup, checkpoint downloads, disk space and the selected device in run details. |
| A new command continues the old routine | Check whether the chosen policy consumes language and whether the evaluator matches the request. |
| A recording will not replay | Compare the task, simulator version, device and original archive hash. |
| A model appears in the library but cannot run | Check its environment binding, observation channels and native action contract. |
| An older task is missing | Query `/api/workbench/catalog?include_archived=true` for archived definitions. |

## Development

From the repository root, install the application and test dependencies
and run the local checks. For frontend work, rebuild the bundled UI.

```sh
python -m pip install -e '.[app]' pytest
python -m pytest tests/test_physics_core.py tests/test_robophysics_backend.py
cd studio
npm ci
npm test
npm run build
```

See [Contributing](CONTRIBUTING.md) and the [development guide](docs/development.md)
for additional checks. RoboGoGoGo is licensed under [Apache-2.0](LICENSE).
Checkpoints, simulator assets and [third-party components](THIRD_PARTY_NOTICES.md)
retain their respective licenses.

## Documentation

[Installation](docs/installation.md) · [RoboPhysics and offline installs](docs/robophysics.md) · [Robot controls](docs/robot-application.md) · [Navigation](docs/app-navigation.md) · [Model releases](docs/model-releases.md) · [Data formats](docs/data-formats.md) · [Evaluation suites](docs/evaluation-suites.md) · [Support](docs/support-policy.md)

## Licensing of original work

Original software is available under [Apache-2.0](LICENSE); original
documentation and media are available under [CC BY 4.0](LICENSE-CONTENT).
See [LICENSING.md](LICENSING.md) for scope, existing licenses and third-party
exceptions.
