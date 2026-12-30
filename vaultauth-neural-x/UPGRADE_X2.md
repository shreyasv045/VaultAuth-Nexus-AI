# VaultAuth Neural X2 implementation ledger

User brief: Adaptive Multimodal AI Identity Intelligence Platform.

Implementation sequence:
1. Versioned API, pretrained SFace/YuNet face verification with transient image processing and server-owned active challenges; optional face enrollment for accounts without a face template.
2. Replaceable neural anti-spoof interface; explicit degraded status without checkpoints. Versioned encrypted templates.
3. Consented behavior enrollment, Isolation Forest anomaly model, continuous session state, step-up enforcement, alerts, SSE and privacy deletion.
4. Transparent fusion/risk/explanations and optional checkpoint-gated learned encoders.
5. Frontend capture, monitoring, privacy, identity graph, security/research dashboards.
6. Dataset-driven training/evaluation, ablation, drift, benchmark, experiment metadata and model cards.
7. Automated API/security tests, builds, real MongoDB/model smoke checks and local Compose setup.

Runtime data and evaluation metrics must never be invented. Live camera/microphone usability needs the user's participation. No formal assurance certification is claimed.

## Implemented

The [validation record](../docs/validation.md) distinguishes automated checks, earlier model smoke tests and unverified live capture. Login requires voice and gesture. Face verification becomes mandatory after face enrollment. A mismatched face model version blocks login. No automatic template migration is supplied. Session risk and step-up are enforced server-side. Research APIs are authenticated and development-gated.

## Experimental and data-dependent boundaries

- Neural anti-spoof accepts a compatible validated ONNX checkpoint; none is bundled.
- The gesture Transformer and fusion MLP have training scripts and research endpoints. The four-modality Transformer has an architecture only. Normal login uses rule fusion plus mandatory gates.
- Active face actions are left/right turn and move closer, not blink tracking or certified presentation-attack detection.
- Assurance selection and robustness/drift/ablation are research utilities. Automatic production policy replacement and template adaptation are not enabled.
- Whisper runs with CPU int8 inference. There is no general model quantization workflow, iris or passkey login, federated training or formal certification.
- Monitoring is opt-in. Browser capture stops when the page unmounts. Navigation requests deactivation for the current activation. An explicit stop also disables the session flag. Physical-sensor usability requires live user validation.
