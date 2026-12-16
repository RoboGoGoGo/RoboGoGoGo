# RoboGoGoGo

RoboGoGoGo runs robot policies in simulation and records their observations,
actions and outcomes. The current application focuses on **Franka Panda in
LIBERO**, with scene and wrist cameras and native pose control.

## Run with RoboPhysics

The base package requires only RoboPhysics, which installs NumPy. Use Python
3.12 and Git to install the pinned RoboPhysics revision over HTTPS. Run
these commands from the checkout for a headless simulation and replay.

```sh
python -m pip install -e .
robogogogo physics example push push.json
robogogogo run --config push.json --seed 0 --output runs/push
robogogogo physics replay runs/push/task-000-seed-0.zip
```

See the [physics guide](docs/robophysics.md) for shared scenes, CUDA and
offline installation. The browser and legacy integrations use the optional
`app` dependencies. The checkout launcher prepares these when opening the UI.

## Run the browser application

Use Python 3.12 or 3.13:

```sh
git clone https://github.com/RoboGoGoGo/RoboGoGoGo.git
cd RoboGoGoGo
./robogogogo
```

Open **http://127.0.0.1:8765/**. The launcher prepares a local environment;
the frontend is bundled, so Node.js is needed only for frontend development.
Simulator assets and model weights download separately on first use.

```sh
./robogogogo --no-browser
./robogogogo --port 8876 --workspace /path/to/workspace
./robogogogo doctor --self-test
```

## Available functions

- **Robot application:** send text instructions to a vision-language policy
  alongside live camera images and robot state. Follow-up commands retain the
  scene; Pause stops stepping and Reset starts a new scene.
- **Policy execution:** run compatible published checkpoints or prepared model
  releases with their declared observation and action contracts.
- **Recordings:** retain aligned camera frames, state, actions and simulator
  feedback; reopen runs and inspect playback.
- **Task library:** select from 40 Panda tasks in LIBERO Spatial, Object, Goal
  and LIBERO-10.
- **Datasets:** select recorded episodes, import supported dataset bundles and
  export aligned data for training.
- **Training handoff:** obtain the existing RoboPolicy fine-tuning commands,
  prepare an inference release and open a compatible release in simulation.
- **Evaluation:** compare policy versions on declared tasks and reset seeds,
  retaining failures and unknown outcomes.

## Current limits

**Reliable arbitrary instruction following is not implemented.** The instruction
box passes text to the policy, but current checkpoints can repeat a scene's
benchmark routine when the requested instruction changes. Receiving different
text tokens does not establish that the robot obeys those instructions.

Native benchmark success, contact/lift observations and completion of a user's
request are separate results. Contact/lift feedback is diagnostic; it is not a
general language-goal evaluator. A supplied recording is playback, not live
inference.

The application selects π0.5 when a compatible NVIDIA GPU is detected and uses
the existing SmolVLA CPU path otherwise. CPU inference can be slow. Model and
simulator dependencies use isolated environments. This application controls a
simulated robot; physical robot deployment is outside its current scope.

## Documentation

- [Install and launch](docs/installation.md)
- [RoboPhysics scenes, CPU and CUDA execution, and exact replay](docs/robophysics.md)
- [Use the robot application](docs/robot-application.md)
- [Navigation and saved runs](docs/app-navigation.md)
- [Model releases](docs/model-releases.md)
- [Data formats and storage](docs/data-formats.md)
- [Evaluate policy versions](docs/evaluation-suites.md)
- [Troubleshooting](docs/support-policy.md)
- [Development](docs/development.md)

[RoboPolicy](https://github.com/RoboGoGoGo/RoboPolicy) provides training and
inference releases. Its [Panda/LIBERO training guide](https://github.com/RoboGoGoGo/RoboPolicy/blob/main/docs/pi05-libero.md)
describes the supported dataset-based fine-tuning route. Training runs through
RoboPolicy's terminal commands; the Train page does not launch optimization.

Older robot/backend definitions remain available for existing experiments but
are outside the default catalog. Read their metadata with
`/api/workbench/catalog?include_archived=true`.

## Development

Use the local Python checks and frontend tools described in the
[development guide](docs/development.md). Build frontend changes with:

```sh
cd studio
npm ci
npm test
npm run build
```

The project is licensed under [Apache-2.0](LICENSE). Downloaded checkpoints and
simulator assets retain their respective licenses.
