"""Optional offline speech input for the toy's two explicit commands."""

import json
import re
import wave
from pathlib import Path

APPROACH = {"go to the red ball", "approach the red ball"}
STOP = {"stop", "stop now"}


def intent(text):
    if not isinstance(text, str):
        raise ValueError("Expected a spoken-command transcript")
    text = re.sub(r"[.!?,]", "", text.lower()).strip()
    text = " ".join(text.split())
    # A heard stop takes priority, including in an otherwise uncertain transcript.
    if "stop" in text.split():
        return "stop"
    return "approach" if text in APPROACH else "unknown"


class OfflineVoice:
    def __init__(self, model_path):
        try:
            from vosk import Model, SetLogLevel
        except ImportError:
            raise RuntimeError(
                "Install requirements-voice.txt and supply a local Vosk model"
            ) from None
        if not Path(model_path).is_dir():
            raise ValueError("Supply an extracted, local Vosk speech-model directory")
        SetLogLevel(-1)
        self.model = Model(str(model_path))

    def transcribe(self, path):
        from vosk import KaldiRecognizer

        with wave.open(str(path), "rb") as audio:
            if (
                audio.getnchannels() != 1
                or audio.getsampwidth() != 2
                or audio.getframerate() != 16000
                or audio.getcomptype() != "NONE"
                or not 0 < audio.getnframes() <= 8 * 16000
            ):
                raise ValueError("Use a mono 16-bit PCM WAV at 16000 Hz, at most eight seconds")
            recognizer = KaldiRecognizer(
                self.model, 16000, json.dumps([*sorted(APPROACH), *sorted(STOP), "[unk]"])
            )
            recognizer.SetWords(True)
            chunks = []
            while data := audio.readframes(4000):
                if recognizer.AcceptWaveform(data):
                    chunks.append(json.loads(recognizer.Result()))
            chunks.append(json.loads(recognizer.FinalResult()))
        text = " ".join(c.get("text", "") for c in chunks).strip()
        words = [w for chunk in chunks for w in chunk.get("result", [])]
        confidence = min((w["conf"] for w in words), default=0.0)
        command = intent(text)
        if command == "approach" and confidence < 0.75:
            command = "unknown"
        return {"transcript": text, "intent": command, "minimum_word_confidence": confidence}
