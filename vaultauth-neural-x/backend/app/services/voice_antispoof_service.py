"""Replaceable ONNX adapter. Only explicit model manifests enable inference.
Contract: mono float32 waveform [1,N] at 16kHz -> [1,2] logits,
class order [bonafide, spoof]. Supply independently validated model/manifest.
"""

import json
from pathlib import Path
import numpy as np


class VoiceAntiSpoofService:
    model = None
    version = None

    def load(self, manifest_path):
        if not manifest_path:
            return
        import onnxruntime as ort
        from hashlib import sha256

        path = Path(manifest_path)
        spec = json.loads(path.read_text())
        model_path = path.parent / spec["file"]
        if spec["sampleRate"] != 16000 or spec["classes"] != ["bonafide", "spoof"]:
            raise ValueError("Unsupported anti-spoof model contract")
        if sha256(model_path.read_bytes()).hexdigest() != spec["sha256"]:
            raise ValueError("Anti-spoof checkpoint checksum mismatch")
        version = spec["version"]
        if not isinstance(version, str) or not version.strip():
            raise ValueError("Missing anti-spoof model version")
        self.model = ort.InferenceSession(
            str(model_path), providers=["CPUExecutionProvider"]
        )
        self.version = version

    def predict(self, wave):
        if self.model is None:
            return {
                "status": "DEGRADED",
                "bonafideProbability": None,
                "spoofProbability": None,
            }
        output = np.asarray(
            self.model.run(
                None,
                {
                    self.model.get_inputs()[0].name: np.asarray(wave, np.float32)[
                        None, :
                    ]
                },
            )[0]
        )
        if output.shape != (1, 2) or not np.isfinite(output).all():
            raise ValueError("Invalid anti-spoof model output")
        p = np.exp(output[0] - output.max())
        p /= p.sum()
        return {
            "status": "READY",
            "bonafideProbability": float(p[0]),
            "spoofProbability": float(p[1]),
        }
