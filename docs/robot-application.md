# Robot application

The home page places a text instruction box beside a simulated Panda scene.
The application uses an existing LIBERO scene and a compatible vision-language
action policy.

## Send an instruction

1. Launch `./robogogogo` and open the displayed URL.
2. Wait for the scene cameras and policy to prepare. First use may download
   assets, weights and an isolated runtime.
3. Describe the intended action and object, then select **Send instruction**
   or press Enter. Shift+Enter inserts a line break.
4. Inspect the camera and execution status. Use **Pause** to stop stepping.

The policy receives the submitted text, current camera observations and robot
state. Instructions are not dispatched to benchmark tasks by keyword matching.
When several objects are visible, specify distinguishing properties rather than
assuming that “that object” identifies a unique target.

## Follow-up commands and controls

- **Follow-up instruction:** changes the policy input while preserving the
  current robot and object state. Cached policy action chunks are reset.
- **Scene / wrist camera:** switches the displayed observation stream.
- **Pause:** stops simulation stepping. A request arriving during inference is
  checked before applying another action.
- **Reset scene:** closes the current session and starts from the initial scene.
- **Open run details:** opens setup, errors and recording information.

The selected policy and device are displayed. The automatic path selects π0.5
with an available NVIDIA GPU or SmolVLA on CPU. CPU inference can be slow.

## Interpret results

**Current policies do not reliably follow arbitrary instructions.** They can
continue a scene's original benchmark routine after receiving a different
request. The interface is useful for inspecting that behavior; it is not a
verified general command-execution system.

Keep these signals separate:

| Signal | Meaning |
|---|---|
| Instruction accepted | The request was queued or delivered to the policy |
| Robot movement | The policy produced actions that were applied in simulation |
| Native task success | LIBERO's original benchmark criterion was met |
| Contact/lift feedback | Both-finger contact and object lift were observed under the diagnostic rule |
| Requested goal completion | Requires an independent evaluator; otherwise remains unknown |

The contact/lift monitor requires contact for five steps and lift above 3 cm.
It does not establish that the correct requested object or final state was
achieved. An instruction change or a different token sequence alone is not
proof of correct behavior.

## Recordings and training

Each executed instruction attempt can produce an aligned episode archive.
Continuation recordings retain their session context; they are not independent
resets. Runs and recordings remain in the selected local workspace.

Use [evaluation suites](evaluation-suites.md) for controlled comparisons and
[data formats](data-formats.md) for export. The Train page provides a handoff to
RoboPolicy's dataset-based fine-tuning commands; it does not start training in
the browser.
