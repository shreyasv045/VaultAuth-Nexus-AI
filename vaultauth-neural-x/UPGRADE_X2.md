# VaultAuth Neural X2 implementation ledger

User brief: Adaptive Multimodal AI Identity Intelligence Platform.

Implementation sequence:
1. Versioned API, pretrained SFace/YuNet face verification with transient image processing and server-owned active challenges; compatible existing profiles.
2. Replaceable neural anti-spoof interface; explicit degraded status without checkpoints. Versioned encrypted templates.
3. Consented behavior enrollment, Isolation Forest anomaly model, continuous session state, step-up enforcement, alerts, SSE and privacy deletion.
4. Transparent fusion/risk/explanations and optional checkpoint-gated learned encoders.
5. Frontend capture, monitoring, privacy, identity graph, security/research dashboards.
6. Dataset-driven training/evaluation, ablation, drift, benchmark, experiment metadata and model cards.
7. Automated API/security tests, builds, real MongoDB/model smoke checks and deployment.

Runtime data and evaluation metrics must never be invented. Live camera/microphone usability needs the user's participation. No formal assurance certification is claimed.

## Implemented

Steps 1–7 have working code and automated validation. Face inference uses real pretrained models. The demo requires voice + gesture and adds mandatory face after consented enrollment; existing profiles remain usable. Session risk and step-up are enforced server-side. Research APIs are authenticated and development-gated.

## Experimental and data-dependent boundaries

- Neural anti-spoof accepts a compatible validated ONNX checkpoint; none is bundled.
- Gesture Transformer, fusion MLP and multimodal Transformer are research components. Custom weights and empirical accuracy require datasets. Normal login uses rule fusion plus mandatory gates.
- Active face actions are left/right turn and move closer, not blink tracking or certified presentation-attack detection.
- Assurance selection and robustness/drift/ablation are research utilities. Automatic production policy replacement and template adaptation are not enabled.
- Optional quantization, future iris/passkey/federated extensions and formal certification are not implemented.
- Monitoring is visible and page-scoped. Physical-sensor usability requires live user validation.
