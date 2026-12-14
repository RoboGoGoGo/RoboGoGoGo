"""Export the existing toy runtime without the workbench's training dependencies."""

import hashlib
import json
from pathlib import Path

from .car_policy import CarPolicy


def export(policy_path, output):
    policy = CarPolicy.load(policy_path)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    package = output / "robogogogo_toy"
    package.mkdir()
    (package / "__init__.py").write_text('"""Portable voice-and-camera toy runtime."""\n')
    source = Path(__file__).parent
    for name in (
        "contracts.py",
        "car.py",
        "car_policy.py",
        "car_hardware.py",
        "car_voice.py",
        "toy_car.py",
    ):
        text = (source / name).read_text()
        if name == "car_policy.py":
            text = text.replace(
                "from robogogogo_sdk.online import fingerprint", "from .identity import fingerprint"
            )
        (package / name).write_text(text)
    (package / "identity.py").write_text(
        "import hashlib\nimport json\n\ndef fingerprint(value):\n"
        '    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()\n'
    )
    (output / "car-policy.json").write_text(json.dumps(policy.value, indent=2) + "\n")
    (output / "requirements.txt").write_text("numpy>=1.26,<3\npillow>=10,<14\n")
    (output / "requirements-voice.txt").write_text("-r requirements.txt\nvosk==0.3.45\n")
    (output / "README.md").write_text(
        "# Voice-and-camera toy car\n\n"
        "Train on the computer; run the exported actor locally on the toy.\n"
        "Install requirements.txt for camera/policy inference or requirements-voice.txt for offline speech.\n"
        "Speech also needs an extracted local Vosk model; see https://alphacephei.com/vosk/models.\n"
        "Try: python -m robogogogo_toy.toy_car --help\n\n"
        "Inputs: a short spoken command and front-camera RGB. Outputs: physical velocity commands and status.\n"
        "Accepted commands: go to the red ball; approach the red ball; stop; stop now.\n"
        "The CLI previews one image; it opens no motor device. Use ToyCar with the real camera loop and driver.\n"
        "Calibrate the camera FOV, wheel radius and track width. Use one known-size 12 cm red target.\n"
        "A motor driver must enforce command expiry independently and have a physical stop.\n"
        "Raspberry Pi/ARM execution and physical driving remain unqualified until tested on that device.\n"
    )
    root = source.parents[2]
    for name in ("LICENSE", "NOTICE"):
        (output / name).write_bytes((root / name).read_bytes())
    files = {
        p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(output.rglob("*"))
        if p.is_file()
    }
    result = {
        "schema": "robogogogo-toy-bundle-v1",
        "policy_sha256": policy.value["policy_sha256"],
        "inputs": ["voice command", "front-camera RGB", "obstacle distance"],
        "outputs": ["forward m/s", "turn rad/s", "status"],
        "files": files,
        "hardware_tested": False,
    }
    (output / "bundle.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
