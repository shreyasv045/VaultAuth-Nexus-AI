# Evaluation and research

Formal representative human evaluation is pending. No biometric accuracy, security improvement or participant-study metric is claimed. Automated tests use explicit inference doubles and synthetic signals; they verify orchestration and calculations.

From the application directory, with the backend virtual environment active and both runtime and development dependencies installed, run the following commands with your own data.

~~~bash
python scripts/calibrate_voice.py path/to/voice-scores.csv
python scripts/calibrate_gesture.py path/to/gesture-scores.csv
python evaluation/ablation.py path/to/scores.csv --output evaluation-output/ablation.json
python training/train_fusion_model.py datasets/fusion.npz --dataset-version study-v1
python training/train_gesture_model.py datasets/gesture-pairs.npz --dataset-version study-v1
~~~

Calibration expects **label,score** with both genuine and impostor labels and finite scores in [−1, 1]. Ablation expects numeric **label,voice,face,gesture,behavior** with 1 for genuine and 0 for impostor and compares simple average score baselines. Create output parent directories first. These are different input contracts.

FAR = FP/(FP+TN); FRR = FN/(FN+TP). The EER estimate averages FAR and FRR at their closest sampled ROC operating point. It is approximate, not necessarily an interpolated root. Metrics also include accuracy, precision, recall, F1, ROC-AUC and confusion counts where supported.

Split subjects, sessions and devices appropriately; select thresholds on validation data and reserve independent test observations. Report sample counts, model/version, hardware, uncertainty, demographic/accessibility coverage, quality rejections, latency and liveness separately. Do not use the bundled synthetic fixtures to claim recognition performance.

The [sample evaluator](../vaultauth-neural-x/evaluation/evaluate_samples.py) compares individual enrollment and query samples. Optional phrase and motion results are reported separately. It skips login voice conditioning, uses single face images and does not run full enrollment, fusion or session policy. Include rejected samples when reporting end-to-end errors.

The benchmark measures individual warm service calls. Perturbations and drift checks are offline functions. See [research guide](../vaultauth-neural-x/docs/RESEARCH_GUIDE.md) for NPZ contracts, feature order and checkpoint loading. Research APIs are authenticated and development opt-in; trained research models do not replace normal login.

No private dataset or model checkpoint is needed to run baseline synthetic tests. A full real-data study, trained-model comparison and benchmark require separately consented data. Use the ignored `evaluation-output/` and `experiments/` directories. Arbitrary JSON and CSV paths can be tracked by Git.
