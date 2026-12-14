# First toy: say it, see it, approach it

**Voice command + camera image → forward/turn/stop commands and a small status.**
Start with one toy car and one known-size red ball. A spoken command selects
the task; the existing learned policy guides the approach from camera-derived
bearing and distance. The first version recognises a few commands and tracks
one red target.

The computer runs RoboPolicy training. The exported toy runs local inference.
RoboGoGoGo's car page offers **Download voice-and-camera toy kit** after training.
The ZIP contains the same actor, a small Python runtime, requirements, licenses
and a file-hash manifest. Camera/policy inference needs NumPy and Pillow. Voice
adds optional Vosk; Torch, JAX, the SDK and the web server are not required.

From matching checkouts, RoboPolicy can create the kit with:

```sh
python -m robopolicy.car export --artifact runs/car-first \
  --output runs/toy/car-policy.json --toy-output runs/toy/kit
```

## Test without connecting motors

Extract the ZIP into its own directory and create a Python environment there.
Install `requirements-voice.txt`. Supply a local extracted
[Vosk small English model](https://alphacephei.com/vosk/models), such as
`vosk-model-small-en-us-0.15` (Apache-2.0). The model is a separate download;
the runtime never downloads it implicitly. Vosk documents Linux ARM64 and
Raspberry Pi support in its [installation guide](https://alphacephei.com/vosk/install).
Our device qualification remains open.

```sh
python -m robogogogo_toy.toy_car --policy car-policy.json \
  --voice-wav command.wav --speech-model /path/to/vosk-model-small-en-us-0.15 \
  --image scene.jpg --horizontal-fov-deg CALIBRATED_FOV \
  --wheel-radius MEASURED_RADIUS_M --track-width MEASURED_TRACK_M \
  --obstacle-distance MEASURED_CLEARANCE_M
```

Use an at-most-eight-second, mono 16-bit PCM WAV at 16 kHz. The first commands
are “go to the red ball,” “approach the red ball,” “stop” and “stop now.”
The recognizer uses this small vocabulary plus an unknown-word token.
Only an exact approach phrase with sufficient word confidence can start the
task. A heard `stop` word takes priority even inside an uncertain transcript;
this rule intentionally halts on “do not stop” as well. Other unknown or
uncertain commands keep the toy stopped. This is command recognition, not
general language understanding. `--text` tests command logic without claiming
speech recognition.

The CLI previews one frame and **opens no motor device**. Its JSON output
contains the transcript, status and physical velocity targets. There is no
speech synthesis or conversational reply in this first version.

## Raspberry Pi target

Target a 64-bit Raspberry Pi capable of running NumPy/Pillow and the small
speech model. The Pi runs the exported actor and sensor loop; it does not train
the policy or host the full workbench. No Pi board has been tested yet, and
desktop timing does not establish Pi performance.

Capture camera RGB with the Pi's camera stack or a USB camera; Raspberry Pi
documents [Picamera2 and rpicam tools](https://www.raspberrypi.com/documentation/accessories/camera-software.html).
Microphone capture, calibrated camera FOV, obstacle-distance sensor and motor
transport still depend on the selected toy hardware.

For continuous operation, instantiate `robogogogo_toy.toy_car.ToyCar` with the
actor and a driver implementing `set_velocity(v, w)` and `stop()`. Deliver final
voice transcripts to `command`, and fresh RGB/range samples to `tick` at 10 Hz.
The session starts disarmed. `stop`, target loss or stale input disarms it;
another explicit approach command is needed to resume. Estimated arrival also
stops the session. This estimated arrival is not independent physical ground truth.
The driver's independent 250 ms command watchdog and physical stop remain required.

## What is verified

Software tests cover command gating, stop priority, stale-input latching,
bundle hashes, and importing the exported actor while workbench/training/speech
packages are blocked. Real offline recognition is checked with synthesized
speech and a simulated camera image in an isolated NumPy/Pillow/Vosk environment.
This is a functional smoke check, not human-speech accuracy or noise robustness.
Physical Pi performance, live microphone/camera integration and car motion remain open.

[Recorded software checks and speech limitations](validation/toy-car-v1.json).
The local speech fixtures and outputs are retained under `runs/toy-car-v1/`.
