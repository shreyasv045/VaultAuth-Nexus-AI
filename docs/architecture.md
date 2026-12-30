# Architecture and module inventory

Source inspection: 2026-12-29. “Implemented” means wired code exists, not independently validated biometric accuracy. Current execution evidence is in [validation](validation.md).

React/Vite captures PCM audio using AudioWorklet, JPEG face sequences and MediaPipe hand landmarks. FastAPI performs inference and verification in synchronous handlers on its thread pool. Speaker, speech and face inference use locks. PyMongo persists challenge/attempt state, encrypted templates and revocable sessions. Nginx serves the production frontend and proxies API calls. MongoDB and model caches use named Docker volumes.

| Module | Backend / frontend connection | Status and requirements |
|---|---|---|
| 1. Registration | enrollment.start / Enrollment | Implemented; temporary enrollment record first, then pending user during profile creation |
| 2. Enrollment | enrollment routes / Enrollment capture components | Five voice samples, three repetitions of one gesture and three captures of the same face if selected |
| 3. Speaker verification | speaker_service + voice_pipeline / VoiceRecorder | Real ECAPA weights required |
| 4. ASR | speech_service / challenge phrase | Real faster-whisper model required |
| 5. Random voice challenge | challenge_service / ChallengeCard | Random words + six digits; one-use nonce, owner and expiry |
| 6. Voice anti-spoof | spoof_service + optional ONNX / model status | Heuristics active; neural model unavailable without manifest/weights |
| 7. Face verification | face_service / FaceCapture | YuNet and SFace weights; mandatory once enrolled |
| 8. Face liveness | verify_capture / timed prompts | Geometric turn/closer challenge; no blink or passive PAD |
| 9. Hand recognition | gesture_service / HandTracker | Browser MediaPipe task and matching WASM required |
| 10. Dynamic gesture | temporal preparation/DTW / hold and arrow | Identity first 3 seconds, hold 2 seconds, direction for about 2.2 seconds |
| 11. Behaviour | behavior_service / useBehavior, Intelligence | 20 personal consented windows; no typed-content upload |
| 12. Multimodal fusion | multimodal_fusion_service / gate indicators | Fixed weighted scores and required gates; research MLP separate |
| 13. Continuous authentication | session/signals and presence / continuous-auth | Opt-in, page-scoped; periodic signals, not device-wide |
| 14. Adaptive risk | session_intelligence / risk dashboard | Rule-based policy including behavioural anomaly |
| 15. Step-up | session/step-up, auth, require_session / Login | Restricted session, fresh factors, rotation or revocation |
| 16. Session management | security/sessions / API cookie | Expiring signed cookie plus database revocation/account status |
| 17. Encryption | crypto_service / no plaintext template display | AES-256-GCM via cryptography; per-owner AAD |
| 18. Analytics | dashboard and intelligence routes / dashboards | Own-account bounded histories, not population accuracy |
| 19. Security monitoring | audit + security_alerts / security dashboard | Event history and risk-triggered alerts |
| 20. Authentication history | auth_attempts / Dashboard | Pending, failed and success states; retries remain same attempt |
| 21. AI model monitoring | model_metadata and monitoring API / model-monitoring | Process status and available timings. DTW status does not test browser hand assets, and behaviour status does not query a personal baseline. |
| 22. Research | training/, evaluation/, research routes / Research, Security Lab | Development opt-in; data/checkpoints needed; no fabricated scores |
| 23. Privacy | privacy and profile deletion / settings/privacy | Consent, behaviour deletion, face enrollment, account removal |
| 24. Database | database.py / all API clients | MongoDB indexes, TTL for expiring records, isolated test support |
| 25. Audit logging | audit_service / analytics | Account-scoped event metadata; no raw biometric recording |

## State and data

Enrollment uses a bearer capability whose digest is stored; temporary samples are encrypted with a 30-minute TTL. Authentication uses an unpredictable attempt ID, one-use challenge and guarded state transitions. Eligible face and gesture retries during ordinary login use a separate one-use server capability. Previous gates stay valid only until the original three-minute deadline.

Collections include users, biometric_profiles, enrollments, auth_attempts, challenges, sessions, audit_events, rate_limits, audio_fingerprints, behavior_profiles, continuous_auth_events, security_alerts, model_metadata and experiments. The server checks enrollment, challenge, attempt and session deadlines directly. MongoDB removes expired fingerprint records asynchronously. Rate limits use minute buckets. The experiments collection has an index, while training writes reports and checkpoints to local files. Session-risk/alert records have 30-day TTL; ordinary audit/attempt history has no automatic retention policy.

## Operational boundaries

Face identity matching is distinct from optional post-login face-presence detection. The latter checks a usable face, not the enrolled identity. Behaviour and presence signals feed session risk. The Continuous Authentication page removes browser listeners and stops camera capture on unmount. On exit the browser sends a best-effort stop request scoped to its activation. Camera and behaviour samples use separate interval checks. The server recalculates risk on accepted signal or presence requests.

Authentication fusion does not use trained research models. Transformer and MLP classes plus dataset-driven training/checkpoint loading are real research code, but no trained weights or independent experimental results are included. The multimodal Transformer has no integrated training/runtime decision path.

Historical X1/X2 labels may remain in documents, package/cache names and model versions. Public display branding is VaultAuth Nexus AI; identifiers were preserved to avoid resetting local data.
