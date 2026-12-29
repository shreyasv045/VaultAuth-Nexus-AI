# Adaptive Multimodal Biometric Authentication Using Deep Speaker Embeddings, Facial Recognition, Temporal Gesture Modeling and Continuous Behavioral Risk Analysis

## Abstract
VaultAuth Neural X2 combines pretrained speaker/face embeddings, speech recognition, temporal gesture matching and optional behavioral session monitoring. A transparent fusion engine respects mandatory challenge gates; separately trained research models enable controlled experiments. Empirical accuracy claims await collected datasets.

## Introduction
Authentication decisions can degrade with environment, sensor quality, imitation and session theft. Independent biometric challenges and session signals offer complementary evidence but introduce usability, privacy and calibration costs.

## Problem statement
Investigate whether multimodal fusion improves robustness over individual modalities while maintaining practical latency. Do not assume independence between modalities or infer real-world protection from synthetic tests.

## Objectives
Provide working baseline authentication, server-owned challenges, encrypted templates, face upgrade, consented monitoring, step-up enforcement, explainable account-scoped events, model status and repeatable evaluation.

## Literature / technology background
ECAPA-TDNN supplies speaker embeddings; Whisper supplies transcription; OpenCV SFace supplies aligned face embeddings; YuNet supplies detection landmarks; MediaPipe supplies browser hand landmarks. DTW is the baseline temporal comparator. Transformers, Siamese training and MLP fusion are research architectures requiring data. Isolation Forest estimates deviation from a personal behavior baseline. See MODEL_CARDS.md for provenance and limitations.

## Existing system
X1 supports five-sample voice enrollment, three-sample gesture enrollment, voice→gesture authentication, encrypted profiles, revocable sessions, analytics and lockout countdowns.

## Proposed system
X2 adds consented face enrollment and voice→face→gesture verification when face is enrolled. It adds behavioral baselines, continuous risk, session step-up, live events, privacy controls and trained-model research interfaces.

## System architecture
Browser sensors → bounded API requests → challenge ownership/expiry/consumption → server inference → mandatory gates → rule fusion → risk → revocable session → consented statistical observations → step-up or termination. Optional research models never substitute untrained predictions.

## Algorithms
Cosine similarity compares normalized embeddings. DTW aligns dynamic hand features. Active face challenges compare detected nose displacement or relative face size across server-issued phases. Voice conditioning uses high-pass filtering, energy VAD and bounded RMS normalization. Behavioral scoring combines fitted Isolation Forest decisions with robust feature deviation. Session risk combines measured baseline risk, behavior, repeated face absence, age and coarse device-family change.

## AI models
See MODEL_CARDS.md. No neural anti-spoof checkpoint or custom gesture/fusion checkpoint is bundled. Their availability is explicit.

## Database design
Users, encrypted biometric profiles, pending encrypted enrollment samples, authentication attempts/challenges, sessions, encrypted behavior profiles, continuous events, alerts, audit records and rate counters. Continuous events/alerts have bounded retention. Local experiment artifacts are kept outside Git and are not shared across users by the API.

## Implementation
FastAPI sync inference routes use worker threads; models load once. React implements capture and privacy controls. MongoDB supports atomic state claims and single-use challenges. `/api/v2` is the current API, while baseline `/api/v1` compatibility routes share the same security checks.

## Security design
AES-GCM owner-associated encryption, HttpOnly SameSite cookies, JWT plus server revocation, exact Origin allowlist, request limits, rate limiting, per-factor cooldown, authenticated account isolation and explicit delete confirmation. Face requirements cannot be skipped through legacy routes. Pending step-up blocks protected data; failed or expired step-up revokes the session.

## Experimental methodology
Use subject-disjoint train/validation/test data, separate sessions and sensors, validation-only model/threshold selection, held-out evaluation and modality ablations. Preserve dataset versions, hashes and immutable run folders. Measure usability failures and missing modalities rather than discarding them silently.

## Evaluation metrics
Accuracy, precision, recall, F1, ROC-AUC, FAR, FRR, approximate EER, confusion matrix and warm inference latency. See RESEARCH_GUIDE.md for definitions and commands.

## Results template
| Experiment | Dataset/version | Subjects | Samples | Threshold | FAR | FRR | EER | F1 | Latency |
|---|---|---|---|---|---|---|---|---|---|
| Pending real data | Unavailable | — | — | — | — | — | — | — | — |

Unit tests establish software behavior, not biometric accuracy.

## Limitations
Active face geometry and deterministic voice checks cannot reliably defeat advanced replay/deepfakes. Browser hand/behavior telemetry is untrusted. Confidence indexes are not calibrated probabilities. Face is optional for existing profiles until explicitly enrolled. Personal baselines require real activity. Continuous monitoring runs while its visible page is active; it is not hidden device-wide surveillance. No formal AAL certification is claimed.

## Future work
Validate compatible anti-spoof checkpoints, evaluate presentation attacks, collect representative consented datasets, calibrate learned fusion, extend active face actions, add attested sensors and WebAuthn, evaluate on-device processing and demographic/accessibility outcomes.

## Conclusion
X2 supplies an executable baseline and research framework. Whether it improves robustness over individual modalities remains an empirical question, not a conclusion implied by its architecture.
