# Privacy and data lifecycle

Account details and biometric consent are explicit. Face enrollment is optional initially, but enrolled face becomes a required login factor. You can delete the behavioural baseline separately. Removing the enrolled face template requires deleting the account.

Raw WAV and face JPEG inputs are transient request data, not saved as recordings. Hand images stay in the browser; landmark sequences are sent to the server. Encrypted voice/face embeddings, gesture templates and behaviour windows remain sensitive biometric data.

Behaviour enrollment requires 20 windows with sufficient key and mouse activity. The browser briefly tracks key codes to calculate hold duration, skips password inputs, and sends aggregate durations/rates/counts, not text or key identities. Monitoring requires opt-in. Leaving the page stops browser collection and requests deactivation for that monitoring activation. A network failure or forced browser shutdown can prevent delivery. Use **Stop monitoring** while connected for an explicit stop. Camera presence checks require separate consent. An open background tab can keep collecting signals.

Deleting the behavioural baseline removes the stored windows, evicts the local cached model and disables monitoring for the account’s sessions. It clears the cached behaviour score in existing sessions. Previously recorded risk events and the last overall risk assessment remain.

Temporary enrollment samples are encrypted. The enrollment token expires after 30 minutes. Completing enrollment removes the temporary record. When adding face verification later, accepted samples are stored as encrypted embeddings in the existing profile, outside that 30-minute expiry.

The server checks challenge and session deadlines on access. Rate limits use per-minute counters with two-minute expiry. Replay checks store hashes of decoded audio with a one-day expiry. These hashes are independent of the account and can continue to match until MongoDB removes the records. MongoDB TTL cleanup is asynchronous. Continuous-auth events and security alerts have 30-day TTL. Ordinary authentication/audit history has no general automatic retention scheduler.

Account deletion disables the account before removing profiles, sessions, attempts and user-linked history in separate operations. It does not clear global replay fingerprints, peer rate counters or unlinked audit entries. Backups, external exports and interrupted operations need an operator policy. Losing the encryption key prevents decryption; no automatic key rotation/recovery workflow exists.

The repository excludes real recordings, templates (including encrypted ones), accounts, logs, dumps, datasets and research output. Synthetic tests generate non-identifying signals/landmarks in memory. No production data is used in automated tests.
