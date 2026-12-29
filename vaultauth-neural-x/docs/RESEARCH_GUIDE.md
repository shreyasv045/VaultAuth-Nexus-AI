# Research protocol

Question: Can adaptive multimodal biometric fusion improve authentication robustness compared with individual modalities while maintaining practical latency? There is no empirical answer yet. Collect consented data before making claims.

## Dataset layout and consent

Local `datasets/user_001/{voice,face,gesture,behavior}/` directories are Git-ignored. Offline datasets deliberately retained for research require separate explicit consent, access control, retention and deletion handling. Normal application capture does not write raw audio/video. Do not place datasets or experiment output in public web directories.

## Gesture and fusion training

Run from the project root using `backend/.venv/bin/python`:

```
training/train_fusion_model.py datasets/fusion.npz --dataset-version study-v1
training/train_gesture_model.py datasets/gesture-pairs.npz --dataset-version study-v1
training/evaluate_models.py experiments/<run>/best_model.pt datasets/fusion.npz --kind fusion --output evaluation-output/test.json
```

NPZ arrays: `train_x`, `train_y`, `train_subjects`, `validation_x`, `validation_y`, `validation_subjects`, `test_x`, `test_y`, `test_subjects`. Labels 1 genuine / 0 impostor. Both classes required in every split. All identities must be disjoint across splits; pair subjects must list both identities in N×2 arrays. Also separate sessions/devices to prevent leakage. Arrays must not contain objects/pickle.

Fusion X shape N×7 with order voice_score, voice_liveness, face_score, face_liveness, gesture_score, gesture_liveness, behavior_score. Normalize each feature using training-only transformations. Behavior score is genuine-oriented (1 minus anomaly). Never replace missing modalities with fabricated perfect scores; collect complete observations for this architecture.

Gesture X shape N×2×T×F: each example is a pair of temporally resampled gesture feature sequences. Use `gesture_features` to produce coordinates, joint cosines, finger distances, palm normals, velocities and trajectory. Use the same fixed sequence length and preprocessing for enrollment/query. Positive pairs are same identity/gesture across different recordings; negative pairs have different identities/gestures. Trained with cosine contrastive loss, not a pretrained identity claim.

`training/config.json` controls batch size, learning rate, epochs, patience and seed. CUDA → MPS → CPU selection is automatic for training. Checkpoint selection uses validation loss and early stopping. Threshold selection uses validation observations; the untouched test split provides final metrics. Each run creates a unique experiments directory with best_model.pt, configuration, dataset hash/version, date, history, validation/test metrics. Do not overwrite prior runs.

Set `FUSION_CHECKPOINT` or `GESTURE_CHECKPOINT` to validated checkpoints for authenticated research APIs. These do not replace mandatory baseline login gates. `MultimodalTransformer` supplies an experimental four-token architecture for aligned embedding experiments; no trained weights or performance are claimed.

## Behavior

Normal app enrollment collects 20 real activity windows and encrypts all statistical templates. The Isolation Forest is reconstructed deterministically from encrypted windows after restart. No pickle is loaded from clients. `training/train_behavior_model.py` is a separate local experiment tool; retain its local baseline file only with dataset consent.

## Evaluation and ablation

`evaluation/ablation.py` reads held-out CSV columns voice, face, gesture, behavior, label; reports voice, face, gesture, all pair combinations, all biometrics, and all plus behavior. These are score-level averaging baselines, not measurements of a trained fusion network. Choose thresholds on independent validation data. Metrics: accuracy, precision, recall, F1, ROC-AUC, FAR, FRR, approximate empirical EER and confusion matrix.

TP: genuine accepted. TN: impostor rejected. FP: impostor accepted. FN: genuine rejected. FAR=FP/(FP+TN), FRR=FN/(FN+TP). EER is an approximate sampled operating point; disclose sample size and uncertainty. Security Lab evaluates user-supplied labeled local score observations, never fabricates attack samples or runs offensive actions. Research threshold changes do not mutate runtime settings.

`evaluation/benchmark.py --audio <wav> --face <jpeg> --gesture <json> --output <json>` loads real models and measures each supplied sample after warmup. Samples are user-supplied; synthetic unit-test timings are not biometric benchmarks.

`evaluation/robustness.py` offers bounded local noise, lighting and speed perturbations and metric deltas. Run original and perturbed datasets through the same actual inference/evaluation path. `evaluation/drift.py` compares labeled genuine historical/recent scores using two-sample KS and mean shift; requires 30 observations in each cohort and recommends review, never template replacement.

## Required study controls

Pre-register splits and operating thresholds; report demographic, environmental and accessibility coverage; include confidence intervals and challenge usability failures. Measure liveness and identity separately. Test replay, static-image, mixed-identity and session-risk cases only against your own system with consented samples. A successful active challenge is not proof against all presentation attacks.
