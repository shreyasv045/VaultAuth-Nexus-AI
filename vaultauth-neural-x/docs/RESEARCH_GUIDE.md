# Research protocol

Question: Can adaptive multimodal biometric fusion improve authentication robustness compared with individual modalities while maintaining practical latency? There is no empirical answer yet. Collect consented data before making claims.

## Dataset layout and consent

Local `datasets/user_001/{voice,face,gesture,behavior}/` directories are Git-ignored. Offline datasets deliberately retained for research require separate explicit consent, access control, retention and deletion handling. Normal application capture does not archive raw audio or video. Do not place datasets or experiment output in public web directories.

## Gesture and fusion training

From `vaultauth-neural-x/`, activate the backend environment with runtime and development dependencies installed. For a POSIX shell, run the following with your own prepared datasets.

```bash
source backend/.venv/bin/activate
mkdir -p evaluation-output
python training/train_fusion_model.py datasets/fusion.npz --dataset-version study-v1
python training/train_gesture_model.py datasets/gesture-pairs.npz --dataset-version study-v1
```

The fusion training command prints the run directory. Replace `RUN_DIRECTORY` below with that path before running the separate evaluation.

```bash
python training/evaluate_models.py RUN_DIRECTORY/best_model.pt datasets/fusion.npz --kind fusion --output evaluation-output/test.json
```

NPZ arrays: `train_x`, `train_y`, `train_subjects`, `validation_x`, `validation_y`, `validation_subjects`, `test_x`, `test_y`, `test_subjects`. Labels 1 genuine / 0 impostor. Both classes required in every split. The loader rejects overlap among the supplied subject IDs. For pairs, supply both IDs in N×2 arrays. The loader cannot verify that all IDs are present or correct. Also separate sessions/devices to prevent leakage. Arrays must not contain objects/pickle.

Fusion X shape N×7 with order voice_score, voice_liveness, face_score, face_liveness, gesture_score, gesture_liveness, behavior_score. Use training-only transformations to map each feature into [0, 1]. The API checks the range, but the trainer does not enforce the range or semantic order. Behavior score is genuine-oriented (1 minus anomaly). Never replace missing modalities with fabricated perfect scores; collect complete observations for this architecture.

Gesture X shape N×2×T×F: each example is a pair of equal-length gesture feature sequences. The caller prepares the sequences. The helper returns one 155-value feature vector per frame and does not resample. Use `gesture_features` to produce coordinates, joint cosines, finger distances, palm normals, velocities and trajectory. Use the same fixed sequence length and preprocessing for enrollment/query. Positive pairs are same identity/gesture across different recordings; negative pairs have different identities/gestures. Training uses cosine embedding loss with margin 0.3. Evaluation maps cosine similarity to [0, 1] by adding one and dividing by two.

`training/config.json` controls batch size, learning rate, epochs, patience and seed. CUDA → MPS → CPU selection is automatic for training. Checkpoint selection uses validation loss and early stopping. The script chooses the lowest validation error among 101 evenly spaced thresholds from zero to one. It reports test metrics on every run. Keep a separate final holdout if you compare runs using those metrics. Each run creates a unique experiments directory with best_model.pt, configuration, dataset hash/version, date, history, validation/test metrics. Do not overwrite prior runs.

Enable `RESEARCH_ENABLED=true` outside production and configure `FUSION_CHECKPOINT` or `GESTURE_CHECKPOINT` before backend startup. The authenticated research APIs require a compatible checkpoint with a dataset version and validation flag. The flag records pipeline completion without imposing a minimum accuracy. These do not replace mandatory baseline login gates. `MultimodalTransformer` supplies an experimental four-token architecture for aligned embedding experiments; no trained weights or performance are claimed.

## Behavior

Optional behavioural enrollment collects 20 accepted windows separately from account registration. Each requires at least five key presses and 20 mouse movements. The app encrypts baseline windows. After restart it refits the forest on the next eligible monitoring request. No pickle is loaded from clients. `training/train_behavior_model.py` is a separate local experiment tool; it writes unencrypted training windows to `baseline.json` and validation and test scores to `report.json`. Protect these files under the dataset consent and retention policy.

## Evaluation and ablation

`evaluation/ablation.py` reads held-out CSV columns voice, face, gesture, behavior, label; reports voice, face, gesture, all three pairs of voice, face and gesture, all biometrics, and all plus behavior. These are score-level averaging baselines, not measurements of a trained fusion network. Choose thresholds on independent validation data. Metrics: accuracy, precision, recall, F1, ROC-AUC, FAR, FRR, approximate empirical EER and confusion matrix.

TP: genuine accepted. TN: impostor rejected. FP: impostor accepted. FN: genuine rejected. FAR=FP/(FP+TN), FRR=FN/(FN+TP). EER is an approximate sampled operating point; disclose sample size and uncertainty. Security Lab sends labeled scores from the selected JSON file to the backend for evaluation. It does not simulate attacks. Research threshold changes do not mutate runtime settings.

`evaluation/benchmark.py --audio <wav> --face <jpeg> --gesture <json> --output <json>` times selected service calls after one warmup. Audio runs speaker and ASR inference separately. Face runs single-frame sampling. Gesture compares a prepared sequence with itself. These timings exclude browser capture and full login. Samples are user-supplied; synthetic unit-test timings are not biometric benchmarks.

`evaluation/robustness.py` offers bounded local noise, lighting and speed perturbations and metric deltas. Run original and perturbed datasets through the same actual inference/evaluation path. `evaluation/drift.py` compares labeled genuine historical/recent scores using two-sample KS and mean shift; requires 30 observations in each cohort and recommends review, never template replacement.

## Required study controls

Pre-register splits and operating thresholds; report demographic, environmental and accessibility coverage; include confidence intervals and challenge usability failures. Measure liveness and identity separately. Test replay, static-image, mixed-identity and session-risk cases only against your own system with consented samples. A successful active challenge is not proof against all presentation attacks.
