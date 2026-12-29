"""CPU pretrained YuNet detection + aligned SFace embeddings; no raw retention."""

import base64
from pathlib import Path
from threading import Lock
from time import perf_counter
import numpy as np
from app.utils.similarity import normalize, cosine


class FaceVerificationError(ValueError):
    """Safe user guidance and non-biometric diagnostic code."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class FaceService:
    version = "opencv-sface-2021dec-yunet-2023mar-v1"
    model = None

    def __init__(self):
        self.lock = Lock()
        self.calls = 0
        self.errors = 0
        self.total_ms = 0.0

    def load(self, directory):
        import cv2

        root = Path(directory)
        self.detector = cv2.FaceDetectorYN.create(
            str(root / "face_detection_yunet_2023mar.onnx"), "", (320, 240), 0.85
        )
        self.model = cv2.FaceRecognizerSF.create(
            str(root / "face_recognition_sface_2021dec.onnx"), ""
        )

    def sample(self, encoded):
        import cv2

        if self.model is None:
            raise FaceVerificationError(
                "MODEL_UNAVAILABLE", "Face model unavailable. Check model monitoring."
            )
        start = perf_counter()
        try:
            data = base64.b64decode(encoded, validate=True)
            if len(data) > 100_000:
                raise FaceVerificationError(
                    "CAPTURE_INVALID",
                    "Face frame too large. Reopen the camera and retry.",
                )
            image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if image is None or image.shape[0] > 480 or image.shape[1] > 640:
                raise FaceVerificationError(
                    "CAPTURE_INVALID",
                    "Invalid camera frame. Reopen the camera and retry.",
                )
            h, w = image.shape[:2]
            with self.lock:
                self.detector.setInputSize((w, h))
                _, faces = self.detector.detect(image)
                if faces is None or len(faces) != 1:
                    raise FaceVerificationError(
                        "FACE_VISIBILITY",
                        "Keep exactly one face fully visible, with both eyes in view. Avoid turning into a side profile.",
                    )
                face = faces[0]
                x, y, fw, fh = face[:4]
                if fw < w * 0.18 or fh < h * 0.18:
                    raise FaceVerificationError(
                        "FACE_TOO_SMALL",
                        "Move closer so your face fills more of the preview",
                    )
                aligned = self.model.alignCrop(image, face)
                gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
                sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                lighting = float(gray.mean())
                if sharpness < 25 or not 35 < lighting < 225:
                    raise FaceVerificationError(
                        "FACE_QUALITY",
                        "Face image too blurry or poorly lit. Face a light source and let the camera focus before capture.",
                    )
                embedding = normalize(self.model.feature(aligned).flatten()).tolist()
            # Nose relative to the midpoint of the detected eye landmarks.
            eye_mid = (face[4:6] + face[6:8]) / 2
            pose = float((face[8] - eye_mid[0]) / fw)
            return {
                "embedding": embedding,
                "pose": pose,
                "size": float(fw / w),
                "quality": {
                    "sharpness": sharpness,
                    "lighting": lighting,
                    "faceSize": float(fw / w),
                },
            }
        except Exception:
            self.errors += 1
            raise
        finally:
            self.calls += 1
            self.total_ms += (perf_counter() - start) * 1000

    def verify_capture(self, frames, action, threshold, template=None):
        times = np.array([f.t for f in frames])
        if (
            times[0] > 500
            or times[-1] < 3500
            or np.any(np.diff(times) <= 0)
            or np.max(np.diff(times)) > 700
        ):
            raise FaceVerificationError(
                "CAPTURE_TIMING",
                "Capture was interrupted. Keep this tab visible throughout all 5 seconds.",
            )
        results = [self.sample(f.image) for f in frames]
        base = [r for r, t in zip(results, times) if t < 1500]
        end = [r for r, t in zip(results, times) if t >= 3000]
        if len(base) < 2 or len(end) < 2:
            raise FaceVerificationError(
                "CAPTURE_TIMING",
                "Incomplete face challenge. Keep this tab visible and retry.",
            )
        centroid = normalize(np.mean([r["embedding"] for r in base], axis=0)).tolist()
        # Identity comes from the frontal hold, not a centroid biased by the
        # randomized turn. Every movement frame must still match that identity.
        if min(cosine(r["embedding"], centroid) for r in results) < threshold:
            raise FaceVerificationError(
                "FACE_CONTINUITY",
                "Keep the same face visible. Turn gently while keeping both eyes in view; do not turn into a full side profile.",
            )
        pose_delta = float(
            np.median([r["pose"] for r in end]) - np.median([r["pose"] for r in base])
        )
        size_ratio = float(
            np.median([r["size"] for r in end]) / np.median([r["size"] for r in base])
        )
        passed = {
            "TURN_LEFT": pose_delta < -0.07,
            "TURN_RIGHT": pose_delta > 0.07,
            "MOVE_CLOSER": size_ratio > 1.18,
        }[action]
        if not passed:
            guidance = (
                "After HOLD, move your face about one fifth closer to the camera and stay there until capture ends."
                if action == "MOVE_CLOSER"
                else f"After HOLD, gently turn your head toward the {'RIGHT' if action == 'TURN_LEFT' else 'LEFT'} edge of the mirror preview. Keep both eyes visible and hold the turn until capture ends."
            )
            raise FaceVerificationError(
                "FACE_MOVEMENT", "Face movement incomplete. " + guidance
            )
        score = cosine(centroid, template) if template is not None else None
        if score is not None and score < threshold:
            raise FaceVerificationError(
                "FACE_IDENTITY",
                "Face did not match the enrolled profile. Start facing straight ahead, with similar lighting and camera position to enrollment.",
            )
        return {
            "embedding": centroid,
            "score": score,
            "liveness": True,
            "quality": {
                key: float(np.mean([r["quality"][key] for r in results]))
                for key in results[0]["quality"]
            },
        }
