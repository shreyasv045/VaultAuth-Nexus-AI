"""Download pinned official OpenCV Zoo models and verify Git LFS SHA-256."""

from pathlib import Path
import hashlib
import re
import urllib.request
import argparse

REVISION = "47534e27c9851bb1128ccc0102f1145e27f23f98"
MODELS = {
    "face_detection_yunet": "face_detection_yunet_2023mar.onnx",
    "face_recognition_sface": "face_recognition_sface_2021dec.onnx",
}


def download(root):
    root.mkdir(parents=True, exist_ok=True)
    for folder, name in MODELS.items():
        path = f"models/{folder}/{name}"
        digest = {
            "face_detection_yunet": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
            "face_recognition_sface": "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
        }[folder]
        dest = root / name
        if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
            data = urllib.request.urlopen(
                f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{REVISION}/{path}",
                timeout=180,
            ).read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Model checksum mismatch")
            dest.write_bytes(data)
        license_path = root / f"{folder}.LICENSE"
        if not license_path.exists():
            license_data = urllib.request.urlopen(
                f"https://raw.githubusercontent.com/opencv/opencv_zoo/{REVISION}/models/{folder}/LICENSE",
                timeout=60,
            ).read()
            license_path.write_bytes(license_data)
        print(name, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", default="backend/pretrained_models")
    download(Path(parser.parse_args().directory))
