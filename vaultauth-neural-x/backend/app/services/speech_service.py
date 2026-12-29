import re
import threading
from pathlib import Path

DIGITS = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
}
TENS = {
    "twenty": "2",
    "thirty": "3",
    "forty": "4",
    "fifty": "5",
    "sixty": "6",
    "seventy": "7",
    "eighty": "8",
    "ninety": "9",
}


def normalize_text(text):
    tokens = re.findall(r"[a-z]+|[0-9]+", text.lower())
    result = []
    for i, token in enumerate(tokens):
        if token in DIGITS:
            result.append(DIGITS[token])
        elif token in TENS:
            result.append(
                TENS[token]
                + ("" if i + 1 < len(tokens) and tokens[i + 1] in DIGITS else "0")
            )
        else:
            result.append(token)
    return re.sub(r"(?<=\d)\s+(?=\d)", "", " ".join(result))


class SpeechService:
    def __init__(self):
        self.model = None
        self.lock = threading.Lock()
        self.version = None

    def load(self, directory, name):
        from faster_whisper import WhisperModel

        self.model = WhisperModel(
            name,
            device="cpu",
            compute_type="int8",
            download_root=str(Path(directory) / "whisper"),
        )
        self.version = "faster-whisper-1.1.1/" + name

    def verify(self, wave, expected):
        if self.model is None:
            raise RuntimeError("Speech recognition unavailable")
        with self.lock:
            segments, _ = self.model.transcribe(
                wave,
                language="en",
                beam_size=5,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            text = " ".join(s.text for s in segments)
        normalized = normalize_text(text)
        matched = normalized == normalize_text(expected)
        return {
            "normalizedTranscript": normalized,
            "phraseMatchConfidence": float(matched),
            "passed": matched,
        }
