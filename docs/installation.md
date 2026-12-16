# Install and launch

Use Python 3.12 or 3.13. Native simulator and model dependencies are installed
in separate local environments.

## Source checkout

```sh
git clone https://github.com/RoboGoGoGo/RoboGoGoGo.git
cd RoboGoGoGo
./robogogogo
```

The launcher prepares its environment and opens **http://127.0.0.1:8765/**.
The frontend is bundled; Node.js is needed only when developing frontend code.
An installed `uv` can obtain a compatible Python if one is missing.

```sh
./robogogogo --no-browser
./robogogogo --port 8876
./robogogogo --workspace /path/to/workspace
./robogogogo doctor --self-test
```

Select a writable workspace with enough space for model weights, simulator
assets, recordings and isolated environments. Downloads retain their upstream
licenses.

## Python package installation

For the browser application, install the app extra in a virtual environment.
The base package supports headless simulation and replay.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install 'robogogogo[app] @ git+https://github.com/RoboGoGoGo/RoboGoGoGo.git@main'
robogogogo
```

Use a specific published commit or release when an experiment needs a fixed
application revision. Keep that identity with its model and runtime versions.

## Model execution

The robot application selects π0.5 when a compatible NVIDIA GPU is detected and
the existing SmolVLA CPU path otherwise. First use prepares the selected model
runtime and downloads its checkpoint. CPU inference can be slow.

Installation and successful inference do not establish instruction following.
See the [robot application guide](robot-application.md) for the current behavior
limits and [troubleshooting](support-policy.md) for setup failures.

## Updating

Finish active work, stop the local server, update the checkout and launch again.
Do not delete the workspace as part of a routine update. A running Python
process must restart to load changed application code.
