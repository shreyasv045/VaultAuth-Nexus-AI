# Algorithms and operating policy

These values describe current source defaults, not calibrated population thresholds. See backend/app/config.py and services for exact implementation.

| Component | Input and method | Output / default |
|---|---|---|
| Audio quality | Bounded WAV decode, mono conversion, polyphase resampling to 16 kHz; duration, clipping, silence and variation checks | Waveform and quality statistics |
| ECAPA-TDNN | SpeechBrain pretrained CPU encoder, L2 normalization | 192-D embedding; cosine match >=0.65 |
| Voice template | Five phrase-verified samples; pairwise consistency >=0.65 | Normalized mean embedding |
| ASR | faster-whisper base.en CPU int8, VAD, English beam search; normalize words and digits | Exact phrase match; not semantic similarity |
| Voice indicators | Hash decoded PCM, repeated chunks and quality-derived index | Fresh waveform and liveness threshold 0.65; not deepfake detection |
| Face | YuNet single-face detection, size/lighting/sharpness validation, alignment, SFace | 128-D normalized embedding; cosine >=0.45 |
| Face challenge | Timed frontal baseline and final pose/size; per-frame identity continuity | Raw turn delta beyond ±0.07 or closer size ratio >1.18 |
| Face template | Three consistent captures, frontal embedding per capture | Normalized average; version stored |
| Gesture identity | Wrist/palm normalization, shape and velocity sequence, temporal resampling, DTW | Match >=0.72 against all three stored sequences |
| Gesture challenge | Absolute wrist positions, hold stability, motion axis and direction | >0.12 displacement; no dominant diagonal movement |
| Behaviour | Log-transformed timing statistics; Isolation Forest (100 trees, contamination 0.05) + robust deviation | Anomaly index; >=0.5 anomalous |
| Login fusion | Weights: voice/face/gesture 2; phrase, audio quality and liveness factors 1 | Required gates first; risk <50 required |
| Session policy | Initial risk + anomaly*70 + repeated face absence 25 + new browser/OS family 5 + age contribution up to15 | Step-up >=50; terminate >=90 by default |

Login risk = (1-weighted confidence)*100 + min(failed attempts,5)*3 + cross-modal contribution, capped at 100. Missing optional face values are omitted; enrolled face remains a mandatory gate. Cross-modal consistency is a rule-based discrepancy signal. Confidence is an uncalibrated index, not an identity probability.

The legacy risk_engine evaluator and RISK_THRESHOLD/RISK_WEIGHTS settings remain in source; normal login uses multimodal_fusion_service and its fixed policy. Do not imply those legacy settings tune active fusion.

Mirroring applies to video/canvas display only. LEFT/RIGHT instructions are mapped to the mirrored preview; backend coordinates and templates are unchanged. UP/DOWN are unchanged.

## Experimental networks

GestureEncoder uses a linear projection, sinusoidal positions, two Transformer encoder layers (four heads), mean pooling and a normalized 64-D output. Training uses positive/negative pairs with cosine embedding loss. It is not a trained production gesture model.

FusionMLP uses seven ordered scores and layers 7→32→16→1 with ReLU/dropout and BCE loss during training. Optional research inference is checkpoint-gated; it does not replace required login gates.

MultimodalTransformer projects four modalities into tokens with modality embeddings and two attention layers. Only an experimental architecture is supplied, not an evaluated deployment.

Training validates disjoint subject splits, selects a checkpoint with validation loss and uses a validation-selected threshold for test evaluation. The metadata flag “validated” means the script completed its checks, not external certification.
