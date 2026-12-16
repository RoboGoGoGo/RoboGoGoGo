# Run a RoboPhysics environment

Use Python 3.12 in a checkout. RoboPhysics is the sole required runtime package.
It supplies NumPy. The default install uses a pinned GitHub revision over HTTPS.
The core supports command-line simulation, recording, inspection, workflow
execution and replay without the browser, SDK, JAX, Pillow or another simulator.
Use `python -m pip install -e '.[app]'` to include the browser application.
The legacy `physics` extra remains valid and adds no packages.

```sh
python -m pip install -e .
robogogogo physics example station station.json
python -m robogogogo integrations check-environment --config station.json --output runs/station-check --steps 8
robogogogo physics replay runs/station-check/episode.zip
python -m robogogogo.workbench workflow examples/integrations/robophysics/workflow.json --workspace runs/push
```

Use fresh paths for exports and checks. The check sends zero actions. The
[workflow](../examples/integrations/robophysics/workflow.json) uses random
actions on a prismatic robot pushing a ball and creates a playback report.
You can also import this workflow into the workbench. Neither baseline has
been trained. The default Panda and LIBERO catalog stays unchanged.

For CUDA install `'.[physics-cuda]'` and add `--device cuda` to the example
command. CUDA graph setup has a cost. For many parallel worlds use the
RoboScenario batch collector or RoboPhysics TaskBatch directly.

## Offline wheel installation

In a clean environment with local copies of NumPy, RoboPhysics 0.2.1 and
this wheel, run the following from the wheel directory. The second command
avoids fetching Git dependencies. The check verifies the installed requirements.

```sh
python -m pip install --no-index --find-links . robophysics==0.2.1
python -m pip install --no-index --no-deps robogogogo-*.whl
python -m pip check
```

## Share a scene

Export `door`, `drawer`, `gripper`, `push` or `station` and pass the JSON unchanged
to RoboScenario. The task declares the camera list, image size, control rate,
horizon and instruction. The [RoboPhysics scene](https://github.com/RoboGoGoGo/RoboPhysics/blob/9819a9eb9e9be878c2f99042e6eaf8ae0605a5cd/docs/tasks.md)
in `kwargs.scene` defines the physical robot, objects, sensors, bounds and
optional target. The only other backend option is `kwargs.device`. Set
`cameras` to an empty list to run without rendering.

```python
import json
from pathlib import Path
from robogogogo.workbench.backends import make_environment
from robogogogo.workbench.contracts import TaskConfig

config = TaskConfig.from_dict(json.loads(Path("station.json").read_text()))
env = make_environment(config)
try:
    initial = env.reset(seed=7)
    print(env.spec.action_names, env.spec.state_names)
    for _ in range(12):
        step = env.step([0.16])
    print(step.observation.timestamp, step.observation.state, step.success)
finally:
    env.close()
```

The workbench records a sensor vector and RGB views at reset and after
each control interval. Reward is negative absolute sensor error. Success
tests the current reading against the goal tolerance. The environment truncates
at the configured horizon. An absent goal produces unknown success and zero
reward. An instruction alone never defines the physical evaluator.

Replay loads the recorded task, seed and controls and constructs a fresh
simulation. It checks the environment contract, model and scene identifiers,
versions, every timestamp, sensor vector, RGB pixel, reward and outcome.
Use the same device and software for exact replay. A different CUDA device
or software version can change numerical results. Keep an independent hash
of the archive when provenance matters.
