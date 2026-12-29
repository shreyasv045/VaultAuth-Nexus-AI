# Security status and boundaries

This is a research prototype. Do not use it as the only factor protecting valuable assets.

## Dependency review

The X1 dependency review recorded the following results; it is not a current X2 audit. The frontend lockfile passes `pnpm audit` with no known advisories at the time of this build. The Python audit was reduced to two distinct advisories (one reported twice by the feed):

- **PYSEC-2026-3447 / CVE-2026-59890**, setuptools 81.0.0: Unicode-normalization behavior can fail to exclude files when publishing source distributions. SpeechBrain 1.1.1 constrains setuptools below 82. This application does not build or publish source distributions and has no such API. Do not use this ML environment to publish packages; update the upstream-compatible toolchain when available.
- **PYSEC-2025-194 / CVE-2025-3000**, PyTorch 2.11.0: a `torch.jit.script` memory-corruption advisory, with an indicated fix at 2.13.0. The available matching torchaudio wheels on the development platform stop at 2.11.0. The application uses eager inference with a pinned official ECAPA model and exposes no model upload or script compilation endpoint. This narrows exposure but does not constitute a vulnerability waiver or production security certification.

Do not silently ignore these advisories in deployment checks. Re-evaluate the supported SpeechBrain/PyTorch/torchaudio set before production deployment.

## Sensor and biometric limits

Server decisions do not make browser sensor inputs trustworthy. Forged hand landmarks, virtual microphones/cameras, voice conversion and sophisticated replay remain threats. Deterministic voice checks are not a trained anti-spoof model. There is no trusted capture attestation. X2 adds opt-in session risk and enforced step-up, but client telemetry remains forgeable.

Raw microphone recordings are released after request handling. Face images are uploaded transiently only with explicit consent; they are not written to disk or MongoDB. Hand camera frames remain local. Encrypted mathematical templates are sensitive and should be governed by appropriate consent and retention policies. Model weights are trusted code/configuration artifacts: only use official reviewed sources, not arbitrary user-provided model packages.

## Operational boundaries

Use HTTPS, strong generated keys, restricted MongoDB credentials, edge rate limiting, and a trusted proxy configuration for any deployment beyond localhost. The example database has no authentication and is suitable only for the isolated local Compose network or loopback development port. The app intentionally refuses wildcard CORS and insecure production cookies.

Multi-document operations fail closed but are not MongoDB transactions. Interrupted registration/deletion may leave disabled records requiring operator cleanup. No recovery flow, key rotation, or independently measured FAR/FRR claim is provided.


## X2 additions

Behavior baselines are encrypted; trained personal models are ephemeral in-process caches reconstructed from those encrypted windows. The browser does not send key content or pointer coordinates. Optional presence is not face identity proof. SSE checks session validity during streaming. Face-required profiles enforce face in both API versions; step-up restrictions apply to legacy endpoints too. Per-account research details and deletion require authentication.

Model files are deployment artifacts, not user-uploadable code. Research PyTorch checkpoints use weights-only loading and strict architecture metadata. Anti-spoof ONNX artifacts require a checksum/class-order manifest. This verifies file provenance/shape, not scientific effectiveness. Independent liveness, calibration, demographic and accessibility evaluation remains necessary.
