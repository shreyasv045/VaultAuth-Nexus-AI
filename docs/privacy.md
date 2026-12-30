# Privacy and data lifecycle

Account details and biometric consent are explicit. Face enrollment is optional initially, but enrolled face becomes a required login factor. You can delete the behavioural baseline separately. Removing the enrolled face template requires deleting the account.

Raw WAV and face JPEG inputs are transient request data, not saved as recordings. Hand images stay in the browser; landmark sequences are sent to the server. Encrypted voice/face embeddings, gesture templates and behaviour windows remain sensitive biometric data.

Behaviour enrollment requires 20 windows with sufficient key and mouse activity. The browser briefly tracks key codes to calculate hold duration, skips password inputs, and sends aggregate durations/rates/counts, not text or key identities. Monitoring requires opt-in and ends when its component unmounts. Camera presence monitoring requires separate consent.

Temporary enrollment samples are encrypted and expire after 30 minutes. Challenges, sessions, rate limits and audio fingerprints have TTL indexes and explicit expiry checks. Continuous-auth events and security alerts have 30-day TTL. Ordinary authentication/audit history has no general automatic retention scheduler.

Account deletion disables the user before removing related templates and records; it is not a multi-document transaction. Backups, external exports and interrupted operations need an operator policy. Losing the encryption key prevents decryption; no automatic key rotation/recovery workflow exists.

The repository excludes real recordings, templates (including encrypted ones), accounts, logs, dumps, datasets and research output. Synthetic tests generate non-identifying signals/landmarks in memory. No production data is used in automated tests.
