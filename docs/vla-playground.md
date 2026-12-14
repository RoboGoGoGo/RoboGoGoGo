# Vision-language policy execution

RoboGoGoGo provides reviewed LIBERO/Panda bindings for π0.5, SmolVLA and OpenVLA.
The application chooses a supported device path and displays the active policy.
Model weights, tokenizer assets and simulator assets are downloaded separately.

## Policy inputs

A language-conditioned policy receives the submitted instruction, camera images
and the robot state required by its recipe. Each binding retains its native
image convention, action scaling and saved normalization. Matching vector sizes
alone do not establish compatibility.

The active Panda profile uses scene and wrist RGB cameras at 256×256. The
LeRobot LIBERO binding uses eight end-effector state values and seven native
pose/gripper controls. OpenVLA retains its declared recipe and task coverage.

## Run and inspect

Use the home-page [robot application](robot-application.md) for persistent
instruction attempts, or select a compatible recipe in Models for a configured
simulation run. Setup progress, execution errors and recordings are retained.

For a local trained release, preserve the checkpoint, processors and environment
contract. See [model releases](model-releases.md). A release prepared for another
robot or controller requires its own compatible binding.

## Behavior limits

A model receiving an instruction can still fail to obey it or repeat a trained
benchmark routine. Native benchmark success and requested-goal completion are
separate results. Current arbitrary command following is unreliable.

Evaluate changes from matched initial conditions with contrasting requests,
including different target objects. Retain failures and compare against the
frozen parent checkpoint. A few native task completions are not a model ranking
or evidence of general instruction following.

Checkpoint and tokenizer terms apply independently of the application license.
Consult the public model card before downloading or redistributing weights.
