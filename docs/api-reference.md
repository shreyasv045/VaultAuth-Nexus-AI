# API reference

Generated from route decorators on 2026-12-29. Frontend uses v2. Enrollment/auth/dashboard/health also have v1 aliases; intelligence routes are v2-only. All mutations require an allowed Origin and are IP-rate-limited. Session-protected routes also check active account, revocation, expiry and step-up restrictions. Enrollment tokens use X-Enrollment-Token. Retry requires its server-issued single-use token.

| Method | Endpoint | Handler purpose | Authorization |
|---|---|---|---|
| POST | /api/v2/auth/{attempt_id}/retry | retry factor | Attempt capability + proof |
| POST | /api/v2/auth/challenge | start | Public; mutation origin/rate checks |
| POST | /api/v2/auth/{attempt_id}/voice | voice | Attempt capability + proof |
| POST | /api/v2/auth/{attempt_id}/gesture | gesture | Attempt capability + proof |
| POST | /api/v2/auth/{attempt_id}/face | face | Attempt capability + proof |
| GET | /api/v2/sessions/me | me | Session cookie |
| POST | /api/v2/sessions/logout | logout | Session cookie |
| GET | /api/v2/analytics | analytics | Session cookie |
| DELETE | /api/v2/profile | delete profile | Session cookie |
| GET | /api/v2/research | research | Session cookie; development research opt-in |
| POST | /api/v2/enrollment/start | start | Public; mutation origin/rate checks |
| POST | /api/v2/enrollment/challenge/{kind} | challenge | Enrollment capability |
| POST | /api/v2/enrollment/voice | voice | Enrollment capability |
| POST | /api/v2/enrollment/gesture | gesture | Enrollment capability |
| GET | /api/v2/enrollment/review | review | Enrollment capability |
| POST | /api/v2/enrollment/complete | complete | Enrollment capability |
| POST | /api/v2/enrollment/face | face | Enrollment capability |
| GET | /api/v2/health | health | Public; mutation origin/rate checks |
| GET | /api/v2/model-health | model health | Public; mutation origin/rate checks |
| GET | /api/v2/session/current | current | Session cookie |
| GET | /api/v2/session/risk | timeline | Session cookie |
| POST | /api/v2/session/monitoring | monitoring | Session cookie |
| POST | /api/v2/behavior/enrollment/start | behavior start | Session cookie |
| POST | /api/v2/behavior/enrollment/sample | behavior sample | Session cookie |
| POST | /api/v2/session/signals | signals | Session cookie |
| POST | /api/v2/session/step-up | step up | Session cookie |
| GET | /api/v2/privacy/status | privacy | Session cookie |
| DELETE | /api/v2/privacy/behavior | delete behavior | Session cookie |
| POST | /api/v2/profile/face/challenge | add face challenge | Session cookie |
| POST | /api/v2/profile/face | add face | Session cookie |
| GET | /api/v2/security-dashboard | dashboard | Session cookie |
| GET | /api/v2/events | events | Session cookie |
| GET | /api/v2/explanations | explanations | Session cookie |
| POST | /api/v2/security-lab/evaluate | lab | Session cookie; development research opt-in |
| POST | /api/v2/session/presence | presence | Session cookie |
| POST | /api/v2/research/fusion | research fusion | Session cookie; development research opt-in |
| POST | /api/v2/research/gesture-embedding | research gesture | Session cookie; development research opt-in |

Payload contracts are in backend/app/schemas.py and the inline intelligence models. Development OpenAPI is served at /openapi.json and /docs on the backend. Do not publish real capabilities, biometric payloads or session cookies. Research numeric scores are not exposed as anonymous authentication feedback.
