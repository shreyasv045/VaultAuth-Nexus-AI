# Algorithms and operating policy

These values describe current source defaults, not calibrated population thresholds. See backend/app/config.py and services for exact implementation.

| Component | Input and method | Output / default |
|---|---|---|
| Audio quality | Bounded WAV decode, mono conversion, polyphase resampling to 16 kHz; 2–12 seconds, minimum RMS 0.01, maximum clipping 2% and maximum silence 65% | Waveform and quality statistics |
| ECAPA-TDNN | SpeechBrain pretrained CPU encoder, L2 normalization | 192-D embedding; cosine match >=0.65 |
| Voice template | Five phrase-verified samples; pairwise consistency >=0.65 | Normalized mean embedding |
| ASR | faster-whisper base.en CPU int8, VAD, English beam search; normalize words and digits | Exact phrase match; not semantic similarity |
| Voice indicators | Hash decoded PCM, repeated chunks and quality-derived index | Unique fingerprint, repeated active chunk fraction below 0.30 and liveness score at least 0.65 |
| Face | YuNet single-face detection, size/lighting/sharpness validation, alignment, SFace | 128-D normalized embedding; cosine >=0.45 |
| Face challenge | Timed frontal baseline and final pose/size; per-frame identity continuity | Turn requires a change beyond ±0.07 in normalized nose offset from the eye midpoint. Approach requires a face-to-frame width ratio more than 1.18 times its baseline. |
| Face template | Three consistent captures, frontal embedding per capture | Normalized average; version stored |
| Gesture identity | Wrist-centred landmarks scaled by palm length plus relative wrist path, sampled by frame index down to at most 90 frames, then DTW | Match >=0.72 against all three stored sequences |
| Gesture challenge | Absolute wrist positions, hold stability, motion axis and direction | Displacement >0.12 of frame width or height along the requested axis, with perpendicular displacement below 80% of that movement |
| Behaviour | Log-transformed timing statistics; Isolation Forest (100 trees, contamination 0.05) + robust deviation | Anomaly index; >=0.5 anomalous |
| Login fusion | Weights: voice/face/gesture 2; phrase, audio quality and liveness factors 1 | Required gates first; risk <50 required |
| Session policy | Initial risk + 70 × anomaly score + repeated face absence 25 + new browser/OS family 5 + age contribution up to 15 | Step-up >=50; terminate >=90 by default |

The login pipeline applies an 80 Hz high-pass filter, energy-based trimming and bounded RMS normalization before Whisper and ECAPA. Replay checks and optional ONNX inference use the resampled waveform before this conditioning. A loaded ONNX model must give a bona fide score of at least 0.8 by default.

Gesture login compares the first three seconds against all three stored sequences using the lowest similarity and checks the hand label. The next two seconds establish a hold. The server compares the median wrist position from 6.2 seconds onward with the hold median. Velocity features belong to the research encoder.

Login risk is capped at 100. Its components are `100 × (1 − weighted confidence)`, three points per previous failure up to 15, and 25 times the spread between available identity scores up to 20. Missing optional face values are omitted; enrolled face remains a mandatory gate. Cross-modal consistency is a rule-based discrepancy signal. Confidence is an uncalibrated index, not an identity probability.

The legacy risk_engine evaluator and RISK_THRESHOLD/RISK_WEIGHTS settings remain in source; normal login uses multimodal_fusion_service and its fixed policy. Do not imply those legacy settings tune active fusion.

Mirroring applies to video/canvas display only. LEFT/RIGHT instructions are mapped to the mirrored preview; backend coordinates and templates are unchanged. UP/DOWN are unchanged.

## Experimental networks

GestureEncoder uses a linear projection, sinusoidal positions, two Transformer encoder layers (four heads), mean pooling and a normalized 64-D output. Training uses positive/negative pairs with cosine embedding loss. It is not a trained production gesture model.

FusionMLP uses seven ordered scores and layers 7→32→16→1 with ReLU/dropout and BCE loss during training. Optional research inference is checkpoint-gated; it does not replace required login gates.

MultimodalTransformer projects four modalities into tokens with modality embeddings and two attention layers. Only an experimental architecture is supplied, not an evaluated deployment.

The gesture and fusion trainers check supplied subject IDs for overlap across splits, select checkpoints by validation loss and choose thresholds on validation data before reporting test metrics. The metadata flag “validated” means the script completed its checks, not external certification.
