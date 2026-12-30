# Security status and boundaries

This is a research prototype. Do not use it as the only factor protecting valuable assets.

## Dependency review

An [earlier X1 review](https://github.com/shreyasv045/VaultAuth-Nexus-AI/blob/07c5dee/vaultauth-neural-x/SECURITY.md) recorded findings for setuptools and PyTorch. Those results were specific to that environment. The current [runtime requirements](backend/requirements.txt) pin torch and torchaudio to 2.11.0 and SpeechBrain to 1.1.1. The backend Dockerfile installs CPU wheels. The project does not pin the entire Python dependency tree.

Review the installed packages, frontend lockfile and deployment images before deployment. The [CI workflow](../.github/workflows/ci.yml) checks dependency consistency, tests, formatting and builds. It does not run a vulnerability audit.

## Sensor and biometric limits

Server decisions do not make browser sensor inputs trustworthy. Forged hand landmarks, virtual microphones/cameras, voice conversion and sophisticated replay remain threats. Deterministic voice checks are not a trained anti-spoof model. There is no trusted capture attestation. X2 adds opt-in session risk and enforced step-up, but client telemetry remains forgeable.

The API processes uploaded audio and consented face frames as request data without archiving raw recordings in MongoDB. Temporary request buffering can involve disk storage. See the [data lifecycle](../docs/privacy.md) for derived records. Hand camera frames remain local. Encrypted mathematical templates are sensitive and should be governed by appropriate consent and retention policies. Model weights are trusted code/configuration artifacts: only use official reviewed sources, not arbitrary user-provided model packages.

## Operational boundaries

Use HTTPS, strong generated keys, restricted MongoDB credentials, edge rate limiting, and a trusted proxy configuration for any deployment beyond localhost. The example database has no authentication and is suitable only for the isolated local Compose network or loopback development port. The app intentionally refuses wildcard CORS and insecure production cookies.

Registration and deletion use separate writes. Activation follows profile creation and can precede a lost response. Deletion disables the account first. Interrupted operations can leave records requiring operator cleanup. No recovery flow, key rotation, or independently measured FAR/FRR claim is provided.


## X2 additions

Behavior baselines are encrypted; trained personal models are ephemeral in-process caches reconstructed from those encrypted windows. The browser does not send key content or pointer coordinates. Optional presence is not face identity proof. SSE checks session validity during streaming. Face-required profiles enforce face in both API versions; step-up restrictions apply to legacy endpoints too. Per-account research details and deletion require authentication.

Model files are deployment artifacts, not user-uploadable code. The PyTorch loader uses weights-only loading and checks the checkpoint kind, validation flag, dataset version and state dictionary. The ONNX adapter checks the supplied digest, sample rate and class order, then checks for two finite logits at inference. These checks do not authenticate the provider or independently establish model quality. Independent liveness, calibration, demographic and accessibility evaluation remains necessary.
