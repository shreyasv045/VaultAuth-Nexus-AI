# API reference

The backend exposes 37 application routes under `/api/v2`. The frontend uses this prefix. The 19 enrollment, authentication, dashboard and health routes also have v1 aliases. Intelligence routes are v2-only. All mutations require an allowed Origin and are rate-limited by backend peer IP. Compose clients share the proxy address. Session-protected routes also check active account, revocation, expiry and step-up restrictions. Enrollment tokens use X-Enrollment-Token. Retry requires its server-issued single-use token.

| Method | Endpoint | Handler purpose | Authorization |
|---|---|---|---|
| POST | /api/v2/auth/{attempt_id}/retry | Retry an eligible face or gesture failure during ordinary login | Attempt ID and retryToken |
| POST | /api/v2/auth/challenge | start | Public with origin and rate checks |
| POST | /api/v2/auth/{attempt_id}/voice | voice | Attempt capability + proof |
| POST | /api/v2/auth/{attempt_id}/gesture | gesture | Attempt capability + proof |
| POST | /api/v2/auth/{attempt_id}/face | face | Attempt capability + proof |
| GET | /api/v2/sessions/me | me | Session cookie |
| POST | /api/v2/sessions/logout | logout | Session cookie |
| GET | /api/v2/analytics | analytics | Session cookie |
| DELETE | /api/v2/profile | Delete account | Session cookie and JSON confirmation `DELETE MY BIOMETRICS` |
| GET | /api/v2/research | research | Session cookie; development research opt-in |
| POST | /api/v2/enrollment/start | start | Public with origin and rate checks |
| POST | /api/v2/enrollment/challenge/{kind} | Issue a voice, gesture or consented face challenge | Enrollment capability |
| POST | /api/v2/enrollment/voice | voice | Enrollment capability |
| POST | /api/v2/enrollment/gesture | gesture | Enrollment capability |
| GET | /api/v2/enrollment/review | review | Enrollment capability |
| POST | /api/v2/enrollment/complete | complete | Enrollment capability |
| POST | /api/v2/enrollment/face | face | Enrollment capability |
| GET | /api/v2/health | health | Public |
| GET | /api/v2/model-health | model health | Public |
| GET | /api/v2/session/current | current | Session cookie |
| GET | /api/v2/session/risk | timeline | Session cookie |
| POST | /api/v2/session/monitoring | Enable or disable monitoring. An optional activation ID scopes cleanup to the matching activation. | Session cookie |
| POST | /api/v2/behavior/enrollment/start | Start baseline | Session cookie and explicit consent |
| POST | /api/v2/behavior/enrollment/sample | behavior sample | Session cookie |
| POST | /api/v2/session/signals | Submit behaviour statistics | Session cookie and active monitoring |
| POST | /api/v2/session/step-up | step up | Session cookie |
| GET | /api/v2/privacy/status | privacy | Session cookie |
| DELETE | /api/v2/privacy/behavior | Delete baseline and disable monitoring | Session cookie and `X-Confirm-Delete: DELETE BEHAVIOR` |
| POST | /api/v2/profile/face/challenge | Issue a face enrollment challenge | Session cookie, consent and ready face model |
| POST | /api/v2/profile/face | Submit a face capture | Session cookie, consent and challenge proof |
| GET | /api/v2/security-dashboard | dashboard | Session cookie |
| GET | /api/v2/events | events | Session cookie |
| GET | /api/v2/explanations | Recent decisions, empty array outside research mode | Session cookie |
| POST | /api/v2/security-lab/evaluate | lab | Session cookie; development research opt-in |
| POST | /api/v2/session/presence | Check face quality and presence | Session cookie, active monitoring, explicit consent and loaded face model |
| POST | /api/v2/research/fusion | Score seven normalized inputs | Session cookie, research mode and loaded fusion checkpoint |
| POST | /api/v2/research/gesture-embedding | Embed gesture frames | Session cookie, research mode and loaded gesture checkpoint |

Research mode requires `RESEARCH_ENABLED=true` outside production. During step-up the session cookie grants access only to session status, risk history, events, step-up and logout. Factor submissions use the new attempt ID and challenge proof. A successful step-up replaces the previous session.

See [request schemas](../vaultauth-neural-x/backend/app/schemas.py) and [intelligence routes](../vaultauth-neural-x/backend/app/api/intelligence.py). The native development backend serves `/openapi.json`. Swagger UI at `/docs` uses a per-response script nonce and loads assets from jsDelivr. The default Docker proxy only forwards `/api/` to FastAPI.

Do not publish real capabilities, biometric payloads or session cookies. Research numeric scores are not exposed as anonymous authentication feedback.
