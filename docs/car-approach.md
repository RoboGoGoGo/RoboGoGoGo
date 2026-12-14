# One car, one object, one complete loop

RoboGoGoGo is the simulation environment for robot applications. The first
application lets a user **enter an instruction and watch a toy car approach
the red ball**. RoboPolicy owns the learning and ML/AI components used by the
application. Its methods can include reinforcement learning, imitation,
world models, planning and multimodal policies, qualified through compatible
observation/action bindings. This first application uses the existing SAC actor.

The first toy extension takes a short voice command and a camera image and
outputs wheel commands plus status. [Voice-and-camera toy kit](toy-car.md).

## Use the browser

Run `./robogogogo` and open http://127.0.0.1:8765/. The default page is `/car/`.

1. Enter **Go to the red ball** and click **Run instruction**. The bundled,
   trained actor runs immediately; first use does not require training a model.
2. Watch the actual simulation advance and its front camera update. **Stop**
   halts the active simulation. Unknown instructions also halt it and show the
   supported commands. The first task supports approach and stop instructions.
3. **Reset scene** starts a fresh application session. **Download this attempt**
   retains the native camera/state/action recording and instruction log.
4. Open **Train, evaluate, or export a policy** for model development. Choose a
   stopping distance between 0.30 and 0.80 metres and click **Train a new policy**.
   First training use prepares a separate CPU runtime with
   Torch, Stable-Baselines3 and Gymnasium. No manipulation simulator is required.
5. Inspect before/after success counts. These ten development starts are used
   during training; they are not a final generalization result.
6. Choose a starting-position seed of 300000 or greater and click
   **Test trained policy**. Inspect the camera, trajectory and outcome; download
   the native episode ZIP to retain the attempt.
7. Download `car-policy.json` for hardware preparation. The policy retains its
   own stopping distance even if a later task uses a different distance.

The default is 6,000 SAC interactions, training seed 11, a two-layer 64-unit
actor and no observation normalization. It learns through interaction; the test
has no demonstration teacher or scripted steering fallback. Red-marker
perception is a fixed detector, not learned visual recognition. The other
workbench tools remain accessible through **Advanced workbench**.

## Task and measurements

The live session calls the existing `Policy.act(observation, instruction=...)`
contract each control interval. The application and simulator do not prescribe
a neural architecture. A compatible policy can use one or multiple models;
qualification still requires the declared cameras, state, action units and
task evidence. The shipped actor is `workflows/car-starter.json`, with exact
identity `3b84de67c16e8754e8e928e1117e8a10ea6e4c945c7f60d106578ee3552ad20d`.
It is the previously evaluated 6,000-step actor, not a scripted motion example.
Application episodes retain instruction events, seed and policy identity.

[Application-first qualification](validation/application-first-v1.json) checks
first launch without training, incremental movement, stop, unsupported instructions,
reset, native arrival, recording download, alternate policy calls and mobile layout.
The built wheel includes the application and exact starter actor. Run its browser
check from `studio/` against a disposable app using `npm run test:application`.

The car starts 0.9–2.5 metres from a single 12 cm red target, with a heading
offset up to 0.6 radians. A pinhole camera supplies RGB. The detector estimates
visibility, bearing and distance from the red region's position and apparent
width. The actor receives those three values, not scene coordinates. The map
is only for inspecting the test.

| Boundary | Values |
|---|---|
| Inputs | Visibility (0 or 1), bearing in radians (left positive), target-centre distance in metres |
| Outputs | Forward velocity 0–0.30 m/s; turn rate −1.20–1.20 rad/s (left positive) |
| Timing | 10 commands per second; at most 200 steps per attempt |
| Success | Within 8 cm of requested distance, facing within 0.15 rad, forward speed ≤0.08 m/s and turn speed ≤0.25 rad/s for three steps |
| Other outcomes | Target lost, collision with the target, or timeout |
| Learning feedback | Distance/heading progress, step cost, stopped-arrival reward and terminal outcome |

The evaluator uses simulator geometry independently of the camera estimate.
The simulator integrates wheel kinematics. It does not model contact, motor
lag, tyre slip, obstacles or real lighting. Simulated success does not qualify
physical deployment or general object navigation.

## Train and export from Python

Use the browser's `car-learning` runtime or an existing qualified online
runtime, with the matching RoboGoGoGo and RoboPolicy checkouts available:

```sh
python -m robopolicy.car train --output runs/car-first --steps 6000 --seed 11
python -m robopolicy.car export --artifact runs/car-first \
  --output runs/car-first-copy.json
```

Use fresh output paths. Training retains its request, baseline/final and
intermediate evaluations, replay, optimizers and checkpoints. Export verifies
the checkpoint inventory, writes a data-only JSON actor and compares 100 sensor
inputs against native SAC inference. The exported actor uses NumPy without
Torch or RoboPolicy. Hashes bind its checkpoint and exported contents. It does
not require a generic model catalog or a scene-authoring project.

## Connect the physical car

The hardware model and motor driver have not been selected or tested. The
bridge is `robogogogo.workbench.car_hardware.CarController`. Supply calibrated
camera horizontal FOV, wheel radius and track width, plus a driver implementing
`set_velocity(forward_m_s, turn_rad_s)` and `stop()`.

Call `tick` at 10 Hz with front-camera RGB, capture time on the same monotonic
clock, and an independent front obstacle-distance reading in metres. Call it
with a missing frame when capture fails. It stops on missing, repeated, future
or older-than-250 ms frames, a missing/near obstacle reading, or target loss.
Commands expire after 250 ms. **The motor driver must enforce its own watchdog**
when commands stop, including when the host process dies.

The known target diameter and camera calibration must match reality. One red
region is assumed; other red objects, clipping and lighting can invalidate the
estimate. Keep a physical stop control available during initial trials.

The JSON-lines CLI emits commands without opening a motor device:

```sh
python -m robogogogo.workbench.car_hardware --policy car-policy.json \
  --horizontal-fov-deg CAMERA_FOV --wheel-radius RADIUS_M --track-width TRACK_M
```

Each input line contains `rgb_png_base64`, `captured_at_monotonic` and
`obstacle_distance_m`. Output contains `stopped: true` or body/wheel velocity
targets and `command_ttl_ms`. The driver must honor stops and expiry and
convert velocities using measured motor/encoder calibration. Wheel rates are
rad/s, not PWM duty cycles. Physical approach-and-stop trials remain open.

## Evidence

The initial seed-11 investigation reached 10/10 development successes at 6,000
and 9,000 interactions, then regressed to 0/10 at 12,000. Checkpoints and
negative outcomes remain in `RoboPolicy/runs/car-approach-v1/`. Selecting the
6,000-step checkpoint using development evidence, then testing seeds
300000–300019, produced 20/20 successes in the planar simulator. These twenty
starts were not used in training or checkpoint selection. One learner seed
and one simple environment do not establish broad robustness.

The browser qualification starts a real learner, tests the final exported actor,
downloads its recording, and checks desktop/mobile layouts. Hardware software
tests use a fake motor driver; no physical-car result is included.

The final browser-trained checkpoint separately passed seeds 400000–400019
(20/20). [Recorded qualification](validation/car-approach-v1.json) includes the
exact policy/checkpoint hashes, outcomes and the retained 12,000-step regression.
Run the browser check against a disposable app workspace with
`ROBOGOGOGO_GUI_BASE_URL=http://127.0.0.1:8765 npm run test:car` from `studio/`.
