"""Download the official MediaPipe task and copy matching installed WASM assets."""

import hashlib
import shutil
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "frontend"
target = root / "public" / "models" / "hand_landmarker.task"
url = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
target.parent.mkdir(parents=True, exist_ok=True)
if not target.exists():
    temp = target.with_suffix(".download")
    try:
        urllib.request.urlretrieve(url, temp)
        if temp.stat().st_size < 1_000_000:
            raise RuntimeError("Model download incomplete")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
expected = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
    raise SystemExit(
        "Hand model checksum mismatch. Restore the official version 1 asset before continuing."
    )
wasm = root / "node_modules" / "@mediapipe" / "tasks-vision" / "wasm"
if not wasm.is_dir():
    raise SystemExit("Install frontend dependencies before downloading assets")
shutil.copytree(wasm, root / "public" / "mediapipe" / "wasm", dirs_exist_ok=True)
print(
    "Model and WASM assets ready. Model SHA-256:",
    hashlib.sha256(target.read_bytes()).hexdigest(),
)
