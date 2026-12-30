# X2 model cards

All operating thresholds are development defaults, not population-wide accuracy claims. Missing evaluation metrics are unavailable. The repository supplies no trained research weights. Test fixtures exercise model mechanics only.

| Component | Purpose and input | Output | Source / state | Limitations / hardware |
|---|---|---|---|---|
| ECAPA-TDNN | 16 kHz speech, speaker verification | 192-dimensional normalized embedding | SpeechBrain spkrec-ecapa-voxceleb, pinned revision in speaker service | Voice/channel variation; not an anti-spoof classifier; CPU runtime |
| Whisper base.en | Speech recognition | Normalized transcript and phrase agreement | faster-whisper pretrained English model | Accents, noise, spoken numbers; CPU int8 |
| YuNet + SFace | Detection, alignment and embedding per frame in a capture sequence | Normalized 128-D embedding and quality per frame | OpenCV Zoo pinned revision 47534e27c9851bb1128ccc0102f1145e27f23f98; model licenses copied during download | Pose/lighting/demographic variation; CPU; no certified presentation attack resistance |
| Face active liveness | Server-selected turn left/right or move closer | Timing and identity continuity plus a pose change or relative face-width increase | Explicit geometric checks over transient images | Does not reliably defeat video, deepfakes or camera injection; blink detection is not implemented |
| Voice anti-spoof adapter | Mono waveform [1,N], 16 kHz | Two softmax scores when loaded, calibration unknown | Optional ONNX model, checksum manifest, exact class order | No model shipped: DEGRADED; a compatible validated checkpoint is required; CPU |
| Gesture DTW | Wrist-relative hand shape, scaled wrist path and hand label | Similarity and hold/direction gate | Deterministic baseline | Client landmarks are untrusted; imitation/injection limits; CPU |
| Gesture Siamese Transformer | Temporal shape, angles, distances, palm direction, velocities, path | 64-dimensional normalized embedding | Pairwise cosine embedding loss. The UI reports NOT TRAINED when no checkpoint loads | Requires representative disjoint identities and independent evaluation; CUDA/MPS/CPU training; CPU checkpoint service |
| Behavior | Timing/movement statistics, no key content | Isolation Forest decision plus robust-deviation risk index | Personal baseline of 20 consented windows | Changes due to fatigue, accessibility, hardware; untrusted browser telemetry; CPU |
| Rule fusion | Measured modality scores and mandatory gates | Risk, uncalibrated confidence index, explanation | Active baseline. Face is omitted only for accounts without face enrollment | No calibrated identity probability; gates cannot be overridden by a high aggregate |
| Learned fusion MLP | Seven ordered normalized modality scores | Sigmoid match score and its complement. The latter does not identify a spoof | Training CLI, held-out evaluation, checkpoint-gated research API | Does not control normal login; requires independent probability calibration |
| Multimodal Transformer | Four modality embeddings | Identity logit | Experimental architecture; no checkpoint supplied | Requires modality-aligned labeled datasets; not activated in normal authentication |

Official face model sources: [YuNet](https://github.com/opencv/opencv_zoo/tree/47534e27c9851bb1128ccc0102f1145e27f23f98/models/face_detection_yunet), [SFace](https://github.com/opencv/opencv_zoo/tree/47534e27c9851bb1128ccc0102f1145e27f23f98/models/face_recognition_sface). Detection and recognition follow OpenCV's aligned embedding pipeline, not image histogram matching.

## Anti-spoof manifest contract

Supply `ANTISPOOF_MANIFEST=/absolute/path/model.json` with `file`, `sha256`, `version`, `sampleRate: 16000`, and `classes: ["bonafide", "spoof"]`. The ONNX network must accept float32 [1,N] and emit finite logits [1,2]. A model expecting spectrograms or another class order needs a reviewed adapter; do not rename its files to pretend compatibility. Set `ANTISPOOF_REQUIRED=true` only after validating a compatible model; missing required inference then fails closed.

## Template compatibility

AES-GCM envelopes have a separate `encryptionVersion`; profile metadata includes `templateVersion`, ECAPA/ASR/gesture versions and SFace version. Login checks the stored face version for face-required accounts and blocks mismatches. There is no automated migration flow. Voice, ASR and gesture versions are recorded but login does not check their compatibility. Accounts without a required face can add one from authenticated Privacy settings.
