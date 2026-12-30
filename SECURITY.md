# Security policy

VaultAuth Nexus AI is an engineering/research prototype, not a certified biometric security product. The 2.x application is the development line; no long-term support commitment is made.

## Reporting

Do not put credentials, biometric data, exploit details or private logs in public issues. Use GitHub's **Report a vulnerability** option if offered. Otherwise ask the maintainer to establish a private channel before sharing sensitive details. No security email or response-time guarantee is established.

## Boundaries

Required gates, single-use challenges, expiring state and revocable cookies control authentication. Templates use the established cryptography AESGCM implementation. The authentication API does not archive raw recordings. Derived replay fingerprints, risk scores and event history have separate [retention rules](docs/privacy.md). Offline research scripts can write sensitive outputs. Local data, weights, secrets and operational records must stay Git-ignored.

Browser landmarks and timing statistics are untrusted. There is no sensor attestation. Face motion and voice indicators do not establish comprehensive presentation-attack resistance. Neural anti-spoofing requires a compatible independently evaluated model. Active fusion is rule-based.

Compose is not a hardened public deployment. Require TLS, authenticated database/network controls, managed secrets and deployment review before external exposure. Account deletion is a multi-step operation, not a distributed transaction. Backups and interrupted deletion require operator handling. Key rotation and recovery factors are absent.

## Dependencies

Pins provide reproducibility, not a vulnerability-free guarantee. [Historical advisory notes](vaultauth-neural-x/SECURITY.md) are not a current certification. See [validation](docs/validation.md) for checks actually run. Review upstream advisories before deployment. Load only reviewed model artifacts, never arbitrary model uploads.
