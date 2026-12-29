# Third-party notices and model provenance

No downloaded weights, datasets or dependency trees are redistributed. Library, model and dataset terms are separate; no original-source license has been added.

| Component | Source and model terms | Acquisition / integrity |
|---|---|---|
| ECAPA-TDNN | [SpeechBrain model card](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb), Apache-2.0 designation; upstream VoxCeleb training | Revision 0f99f2d0ebe89ac095bcc5903c4dd8f72b367286; no dataset included |
| Whisper | [OpenAI MIT statement](https://github.com/openai/whisper#license); [faster-whisper](https://github.com/SYSTRAN/faster-whisper) is a separate MIT implementation | CPU int8 base.en; model alias is not revision-pinned |
| YuNet | [Pinned model directory and MIT license](https://github.com/opencv/opencv_zoo/tree/47534e27c9851bb1128ccc0102f1145e27f23f98/models/face_detection_yunet) | 2023mar ONNX, pinned SHA-256; downloader saves license |
| SFace | [Pinned model directory and Apache-2.0 license](https://github.com/opencv/opencv_zoo/tree/47534e27c9851bb1128ccc0102f1145e27f23f98/models/face_recognition_sface) | 2021dec ONNX, pinned SHA-256; downloader saves license |
| MediaPipe Hand Landmarker | [Official task documentation](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker); review linked model card and task terms separately from Apache-2.0 library | Official float16 v1 task checksum verified; WASM from exact installed package |
| Optional voice anti-spoof | No weights/provider selected | User-supplied ONNX + checksum manifest; license/evaluation review required |
| Custom research networks | Project architecture/training source only | No trained weights or private datasets published |

Libraries include PyTorch/torchaudio, SpeechBrain, faster-whisper/CTranslate2, OpenCV, MediaPipe, NumPy, SciPy, scikit-learn, ONNX Runtime, FastAPI, cryptography, PyMongo, React and Recharts. Consult installed distribution LICENSE/NOTICE and transitive dependencies before redistribution. Library licenses do not grant rights to every upstream training dataset.

Local downloaded YuNet/SFace license files were inspected. ECAPA, Whisper and MediaPipe provider documentation was reviewed. No unrestricted model/data reuse is asserted where model-specific terms are unestablished. Keep notices with deployed model artifacts.
