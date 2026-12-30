# Verification record

Current publication checks: [docs/validation.md](../docs/validation.md). Entries below are historical.

## X2 — 2026-09-27

- 55 backend tests pass with mongomock; the same 55 tests passed against real MongoDB in isolated disposable databases. New tests cover mandatory face state/replay, consent, encrypted behavior enrollment, step-up blocking, rotation, failed/expired step-up, critical-risk termination, deletion, neural checkpoint gates and research permissions. Inference doubles test orchestration, not biometric accuracy.
- Real YuNet/SFace inference on an official OpenCV test image produced a normalized 128-dimensional embedding; pinned model checksums verified. No user face data was used.
- TypeScript and Vite production builds pass. Docker builds/startup and face model setup pass. Model-monitoring browser inspection shows real services READY, anti-spoof DEGRADED, custom models NOT TRAINED.
- Python imports, compile checks, unused-name checks and pip dependency consistency pass. Secrets, model binaries, datasets and experiments are Git-ignored. No commit or push was made.
- Live personal face capture and behavior-baseline usability still require the user. No empirical accuracy, neural anti-spoof effectiveness, or trained research weights are claimed.

## Previous X1 record (historical)

## Executed checks

- **32 backend tests pass against real MongoDB 7**, including enrollment and login with explicit inference doubles, incorrect speaker/phrase/gesture/direction, expiry and reuse, concurrent challenge consumption (one winner), lockout, account isolation, session expiry/revocation, profile deletion, request/origin validation, degraded readiness, protected research reports, and calibration outputs.
- Earlier deterministic runs against mongomock pass as well. Test doubles exist only under `backend/tests`; production services load real models.
- **Real model inference passes** on the official SpeechBrain example audio: SpeechBrain 1.1.1 / ECAPA produces 192 dimensions with unit norm; faster-whisper transcribes “the birch canoe slid on the smooth planks.” Repeated with the matched PyTorch/torchaudio 2.11.0 stack after upgrade.
- **TypeScript and Vite production build pass**, both locally and inside the frontend Docker image. Lazy-loaded routes keep the individual JavaScript chunks below the default build warning threshold.
- **Backend Docker image builds** with the CPU ML stack. Complete Compose stack starts and the frontend container can reach the API.
- **Docker health response:** database ready, speaker model ready, ASR ready, overall READY. Anti-spoof model explicitly unavailable; deterministic checks only.
- Python compile/import checks, Ruff unused-name/import checks, formatting, and `pip check` pass.
- Official MediaPipe hand model is downloaded and SHA-256 verified; matching package WASM assets are served locally.
- Calibration utility test generates and validates its JSON report, threshold CSV and PNG plot using explicitly labeled test-only fixture scores. These fixture metrics are not biometric accuracy results.
- Browser inspection: desktop at 1366×768, mobile at 390×844, enrollment form, unauthenticated dashboard redirect to login, and Docker health page. No private account or real biometric enrollment was created during these checks.
- The historical X1 audit reported no frontend findings and two Python toolchain findings. It does not establish the current dependency status. See [security notes](SECURITY.md).

## Intentionally not claimed

- This historical test run did not include human microphone or camera enrollment and login.
- No camera permission, microphone permission, physical hand capture, or real-time personal voice capture was performed by the agent. Capture cleanup/error paths were reviewed in source; physical-device behavior needs the manual check below.
- No population-level FAR, FRR, EER, certified liveness performance, accessibility certification, or production penetration-test result is claimed.
- Browser-supplied hand landmarks are not attested. X1 used deterministic voice checks. X2 retains those checks and adds optional ONNX inference. Page-scoped monitoring does not establish sensor authenticity.

## Repeat checks for the current application

From `backend` with the virtual environment active:

```bash
pytest -q --disable-warnings
TEST_MONGODB_URI=mongodb://127.0.0.1:27017 pytest -q --disable-warnings
python -m compileall -q app ../scripts
python -m pip check
python ../scripts/smoke_models.py
```

The real-database tests create and remove only randomly named `vaultauth_test_*` databases. Use a development MongoDB instance.

From `frontend`:

```bash
pnpm install --frozen-lockfile
pnpm build
pnpm check:format
pnpm audit
```

## Manual acceptance check for the current application

1. Open http://localhost:8080 and check System Health.
2. Enroll an identity with consent, five clear voice samples and three repetitions of one dynamic three-second gesture.
3. If face enrollment was selected, complete three face challenges. Confirm review counts and create the profile.
4. Authenticate with the current phrase, complete the face challenge if enrolled, then repeat the gesture, hold still, and move in the indicated direction shown in the mirror preview.
5. Check the protected dashboard, analytics and measured history. End the session and confirm the dashboard redirects to login.
6. Repeat with an intentionally wrong phrase and wrong gesture to observe rejection. Do not infer calibrated accuracy from a handful of trials.
7. Check microphone/camera indicators turn off after capture and after navigating away. Deny each permission once and verify the retry guidance.
8. Optionally delete the test profile using the authenticated confirmation flow.

## Local runtime

When started with Compose, the frontend is served at http://localhost:8080. MongoDB was also bound to loopback for integration tests using `docker-compose.local.yml`. Stop this project's containers without deleting its persisted data:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml stop
```
