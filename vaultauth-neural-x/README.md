# VaultAuth Nexus AI
### Multimodal biometric authentication with opt-in session monitoring

A React + FastAPI research platform combining pretrained voice and face embeddings, spoken challenges, active face movement, temporal hand gestures, encrypted templates, behavioral anomaly detection, session risk and controlled model experiments.

**Research prototype, not a certified biometric security product.** Continuous monitoring is opt-in and runs visibly on the Continuous Authentication page. Leaving the page stops browser capture. The page requests server-side deactivation on exit. Use **Stop monitoring** while connected for an explicit stop. No random scores, canned successful authentication, DSP speaker fallback, or mock production model adapters are included. Login requires the speaker and speech models, face models for face-enrolled accounts and the anti-spoof model only when configured as required.

The historical directory name is preserved. See the [repository overview](../README.md) and [current validation](../docs/validation.md).

## Quick start with Docker

Requirements: Docker Desktop running, internet access for packages and model weights, and sufficient disk/RAM for CPU PyTorch and Whisper (8 GB RAM recommended).

```bash
cd vaultauth-neural-x
python3 scripts/generate_env.py
docker compose up --build
```

Open **http://localhost:8080** or **http://127.0.0.1:8080**. Both loopback origins are explicitly allowed. First startup downloads real ECAPA, Whisper, YuNet and SFace weights; inspect `docker compose logs -f backend`. `/health` reports model readiness. Model weights and MongoDB data persist in separate named volumes. The database and API have no public host ports in this compose setup. Docker is a local development deployment, not a hardened public installation.

The generator creates `backend/.env` with fresh secrets and refuses to overwrite it. Never commit that file. Securely back up the encryption key; losing it makes templates unrecoverable. There is no key-rotation or account-recovery workflow.

## Local installation

Use Python 3.12, Node.js 22+, pnpm 11, MongoDB 7+, Chrome or Edge, a microphone and a camera. Browser capture requires localhost or HTTPS.

```bash
cd vaultauth-neural-x
python3 scripts/generate_env.py
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python download_face_models.py --directory pretrained_models
# Start MongoDB on localhost:27017 (or use the optional Docker command below), then:
python run.py
```

In another terminal:

```bash
cd vaultauth-neural-x/frontend
corepack enable
pnpm install --frozen-lockfile
python3 ../scripts/download_hand_model.py
pnpm dev
```

Open **http://localhost:5173**. Vite proxies `/api` to port 8000; frontend code has no embedded API host. `npm install`, `npm run dev`, and `npm run build` also work; pnpm's committed lockfile is the reproducible installation path.

To run only MongoDB in Docker for the local Python backend, run from the application directory (`vaultauth-neural-x/`):

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d mongodb
```

### Model loading

- SpeechBrain `1.1.1` uses `speechbrain.inference.classifiers.EncoderClassifier` with `speechbrain/spkrec-ecapa-voxceleb`.
- PyTorch and torchaudio are pinned together at `2.11.0`; Hugging Face Hub `0.30.2` and SpeechBrain's `FetchConfig` are verified together. The ECAPA revision is pinned to `0f99f2d0ebe89ac095bcc5903c4dd8f72b367286`.
- faster-whisper `1.1.1` loads `base.en` by default, with CPU int8 inference.
- Weights cache under `backend/pretrained_models/`. Initial downloads require network access and may take several minutes.
- MediaPipe assets are served locally, including the official float16 hand landmarker task and WASM files copied from the exact installed package. The download script prints a SHA-256 digest for provenance; no fake model is supplied.
- `LOAD_MODELS=false` permits API/health exploration but disables enrollment and biometric login. It does not enable fake authentication.

Reference APIs: [SpeechBrain EncoderClassifier](https://speechbrain.readthedocs.io/en/latest/API/speechbrain.inference.classifiers.html), [MediaPipe Hand Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker/web_js), [faster-whisper](https://github.com/SYSTRAN/faster-whisper).

## Architecture

```mermaid
flowchart TD
    U[React browser] --> M[Microphone · AudioWorklet PCM/WAV]
    U --> C[Camera · MediaPipe Hand Landmarker]
    M --> A[Audio validation · resample 16 kHz]
    A --> W[Whisper ASR · exact normalized phrase]
    W --> L[Replay and quality indicators plus optional ONNX check]
    L --> V[ECAPA embedding and cosine similarity]
    U --> F[Optional face capture]
    F --> I[YuNet and SFace matching plus movement]
    C --> G[21 landmarks · temporal features]
    G --> D[DTW identity · hold and direction challenge]
    V --> E[Mandatory authentication gates]
    I --> E
    D --> E
    E --> R[Fixed weighted fusion and login risk]
    R --> S[Signed cookie + revocable server session]
    S --> P[Protected dashboard and analytics]
    DB[(MongoDB)] --> T[Decrypt enrolled templates]
    T --> V
    T --> I
    T --> D
```

Synchronous FastAPI route handlers run in the framework thread pool, keeping heavy ML and database work off the event loop. The speaker, ASR and face services load at startup and use inference locks. MongoDB stores encrypted baseline windows. The backend caches fitted behavioural models in process memory. This is a CPU-oriented single-service design, not a distributed inference queue.

## Enrollment

1. Enter a lowercase username (3–32 characters, letters/digits/underscore), display name, and explicit biometric consent.
2. Record five independently generated phrases. Speak digits individually. Quality, phrase, liveness indicators and pairwise speaker consistency must pass.
3. Perform the same distinctive **three-second dynamic gesture** three times, using the same hand. A still pose is rejected. Every new sample must match all prior samples.
4. If face consent is selected, complete three active face captures. Otherwise, add face later from authenticated Privacy settings. Once enrolled, face is mandatory at subsequent logins.
5. Review actual sample counts, quality and consistency. Commit to create an active account with encrypted voice centroid and three temporal gesture templates.

An unpredictable enrollment bearer token is held only in browser memory; the database stores its SHA-256 digest. Temporary samples are encrypted and TTL-indexed for deletion after 30 minutes. Reloading loses the token; restart enrollment. The server activates the account after storing the profile. An interrupted response can leave a completed account.

## Authentication

1. Start with an enrolled username. A random attempt ID binds all state.
2. Read the fresh phrase before the 60-second challenge expires. The server consumes the challenge atomically before expensive processing.
3. The server checks audio quality, exact normalized ASR output, deterministic liveness indicators, then speaker similarity. Failure closes the attempt.
4. If face is enrolled, complete its random turn/closer challenge first. Then capture your enrolled gesture for 3 seconds; hold still for 2 seconds; move in the server-selected direction for the final 2.2 seconds. Directions and arrows refer to the **mirror preview**. Only the displayed video and landmarks are mirrored; verification uses original camera coordinates, with horizontal prompts mapped accordingly. The server separately compares the first 3 seconds and checks the hold/motion trajectory.
5. All mandatory gates must pass before weighted risk scoring. Success issues an HttpOnly SameSite=Strict signed session cookie. The dashboard validates the token **and** database session and active account on every request.

For ordinary login, eligible face or gesture failures offer **Retry face only** or **Retry gesture only**. Passed earlier factors remain bound to the original attempt. Each retry requires a server-issued, single-use token and gets a fresh challenge; the original three-minute attempt deadline never extends. Three failures of the same factor trigger the three-minute account cooldown. Expiry, cooldown, risk denial, and failed session step-up require a fresh login.

The UI shows only completed server gates; processing text describes pending work, not fictitious per-stage timing. Real processing durations are stored with attempts; enrollment responses include measured ASR/embedding timing. Detailed numeric authentication scores are not exposed anonymously.

## API map

The frontend uses `/api/v2`. Core routes retain v1 aliases; intelligence routes are v2-only. See the [complete API reference](../docs/api-reference.md). Outside production, the native API exposes `/openapi.json`. Swagger UI at `/docs` loads its scripts and styles from jsDelivr. State-changing browser calls must carry an allowed `Origin` header; command-line API callers must supply one too.

| Route | Purpose | Protection |
|---|---|---|
| `GET /health` | Database and model readiness | Public |
| `POST /enrollment/start` | Begin enrollment with consent | Origin + IP limit |
| `POST /enrollment/challenge/{voice,gesture,face}` | Fresh sample challenge | Enrollment token |
| `POST /enrollment/voice` | Multipart WAV + challengeId + nonce | Enrollment token |
| `POST /enrollment/gesture` | Temporal frames + hand + proof | Enrollment token |
| `POST /enrollment/face` | Active face capture when selected | Enrollment token + proof |
| `GET /enrollment/review` | Safe enrollment summary | Enrollment token |
| `POST /enrollment/complete` | Encrypt and activate profile | Enrollment token |
| `POST /auth/challenge` | Start attempt and voice challenge | Origin + IP limit |
| `POST /auth/{attemptId}/voice` | Verify voice and issue face or gesture challenge | Attempt capability + proof |
| `POST /auth/{attemptId}/face` | Verify face and movement, then issue gesture challenge | Attempt capability + proof |
| `POST /auth/{attemptId}/retry` | Refresh an eligible failed face or gesture challenge | Attempt ID + single-use retry token |
| `POST /auth/{attemptId}/gesture` | Verify gesture and create session | Attempt capability + proof |
| `GET /sessions/me` | Validate current session | Cookie + database |
| `POST /sessions/logout` | Revoke session and clear cookie | Cookie + Origin |
| `GET /analytics` | Own history and audit events | Cookie + database |
| `GET /research` | Configured algorithms and thresholds | Cookie + development opt-in |
| `DELETE /profile` | Confirmed account/template deletion | Cookie + exact confirmation |

Gesture payload: `{challengeId, nonce, hand: "Right"|"Left", frames: [{t: milliseconds, points: [[x,y,z], ...21]}]}`. Raw coordinates are sent so the server can normalize identity features while retaining absolute trajectory for challenge validation. The frontend never supplies a trusted pass/fail result.

## Database and security

Core collections include `users`, `biometric_profiles`, `enrollments`, `auth_attempts`, `challenges`, `sessions`, `audit_events`, `rate_limits`, `audio_fingerprints`.

- Unique username/profile indexes. TTL cleanup for challenges, enrollments, sessions, rate limits, and audio fingerprints. The server checks challenge, enrollment and session expiry directly. Replay fingerprints expire after one day and remain effective until MongoDB removes them.
- AES-256-GCM, fresh 96-bit nonce for each encryption, owner-bound authenticated data. Stored envelope records ciphertext, nonce, algorithm, and template version. Model and pipeline versions are stored alongside profiles.
- A server attempt state machine serializes stages and permits bounded retries of failed face/gesture factors. Challenge consumption uses MongoDB atomic `find_one_and_update`; old or failed challenges cannot be replayed. In-flight crashes fail closed and require a new attempt.
- Server-side failed-attempt counters: separate voice, face and gesture counters trigger a 3-minute cooldown after 3 failures of one factor. All factor counters reset when a cooldown begins or login succeeds. IP rate limits use atomic MongoDB counters, shared across workers.
- JWT HS256 with explicit issuer/audience/expiry; session revocation and account status are checked independently. Cookie Secure is mandatory in production. Logout invalidates a captured token through the database.
- Origin checks and SameSite=Strict cookies protect mutations from browser cross-site requests. Explicit credentialed CORS, request size limits, shape/finite-value validation, CSP, frame protection, referrer and permissions policies.
- Dashboard data is always scoped to the authenticated user. Analytics cover the most recent 500 attempts and 50 events; success rates include only SUCCESS and FAILED results. A failed factor can temporarily count as FAILED until a retry starts.
- Deletion first disables the account, then removes profiles, sessions, attempts, challenges and personal audit records. Interrupted deletion may require operator cleanup but cannot leave a usable account. MongoDB standalone write sequences are not multi-document transactions.

## Configuration

See `backend/.env.example` for every default. The settings parser validates secrets and rejects unsafe production combinations.

| Variable | Meaning |
|---|---|
| `JWT_SECRET` | At least 32 characters; generated secret recommended |
| `BIOMETRIC_ENCRYPTION_KEY` | Base64-encoded 32-byte AES key |
| `MONGODB_URI`, `MONGODB_DATABASE` | Database connection and namespace |
| `ALLOWED_ORIGINS` | Comma-separated explicit browser origins |
| `APP_ENV`, `DEBUG`, `COOKIE_SECURE` | Environment and transport security |
| `LOAD_MODELS`, `MODEL_DIRECTORY`, `ASR_MODEL` | Model loading/cache configuration |
| `VOICE_THRESHOLD`, `GESTURE_THRESHOLD` | Development match thresholds |
| `VOICE_CONSISTENCY_THRESHOLD`, `GESTURE_CONSISTENCY_THRESHOLD` | Enrollment pairwise match thresholds |
| `LIVENESS_THRESHOLD`, `RISK_THRESHOLD` | Deterministic indicator threshold; RISK_THRESHOLD is legacy and not the active fusion cutoff |
| `RISK_WEIGHTS` | Legacy helper weights; active fusion uses fixed weights in multimodal_fusion_service.py |
| `CHALLENGE_SECONDS`, `SESSION_MINUTES` | Challenge and session lifetime |
| `LOCKOUT_FAILURES`, `LOCKOUT_SECONDS` | Per-factor failure limit (3) and cooldown duration (180 seconds) |
| `RATE_LIMIT_PER_MINUTE` | Global mutating-request limit per peer IP |
| `RESEARCH_ENABLED` | Authenticated development research configuration page |
| `EVALUATION_REPORT_PATH` | Optional path to an offline calibration JSON report |
| `STORE_RAW_SAMPLES` | Must remain false; raw retention is intentionally unsupported |

The local Nginx proxy currently shares one backend peer IP across browser clients, so its backend IP limit is conservative and global to that proxy. Public deployments need a trusted edge rate limiter and explicitly configured proxy trust; do not blindly trust client-supplied forwarding headers.

## Testing and evaluation

```bash
cd backend
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
python -m compileall -q app
cd ../frontend
pnpm build
```

Unit and API integration tests cover challenge expiry/consumption/ownership, quality validation, normalization, DTW alignment, direction and hold checks, authenticated encryption, risk gates, rate limiting, enrollment, correct login, wrong phrase/speaker/gesture/direction, expired sessions, token replay after logout, lockout, and deletion. Tests use **mongomock and explicit deterministic inference doubles**, not fabricated accuracy claims. They validate orchestration, not real-world FAR/FRR. Set `TEST_MONGODB_URI=mongodb://127.0.0.1:27017` when running pytest to execute the API suite against real MongoDB, including concurrent single-use challenge consumption. Each test uses and deletes a randomly named `vaultauth_test_*` database.

Optional calibration consumes independently generated labeled **similarity** scores, with CSV header `label,score` and labels `genuine` / `impostor`:

```bash
python scripts/calibrate_voice.py path/to/labeled-voice-scores.csv
python scripts/calibrate_gesture.py path/to/labeled-gesture-scores.csv
```

Install `requirements-dev.txt` for Matplotlib. Outputs include JSON sample counts/GAR/FAR/FRR/approximate empirical EER, all threshold operating points as CSV, and ROC/FAR-FRR/distribution plots. Use disjoint speaker/gesture samples for threshold selection and final evaluation. Development defaults are **not universal calibrated thresholds**. Without a configured report, the protected `/research` page shows evaluation metrics as unavailable. It also displays actual recent per-account inference timings. Set `EVALUATION_REPORT_PATH=../evaluation-output/voice-report.json` (relative to the backend working directory), or the corresponding gesture report, to load real offline evaluation results. Invalid or absent reports show unavailable metrics.

## Limitations and production work

- No pretrained anti-spoof classifier is bundled. `antiSpoofModelAvailable` is **false** unless a compatible validated ONNX checkpoint is configured. Fresh challenges and deterministic signal checks cannot reliably defeat voice conversion, TTS or all replay attacks. Exact audio fingerprint detection only catches identical decoded waveforms; re-encoding can defeat it.
- Client landmarks are untrusted sensor evidence even though the server makes every decision. A malicious client can forge coordinates and timestamps. There is no hardware attestation, depth camera, trusted camera path, or server video-based presentation attack detector.
- Gesture consistency does not prove unique human identity. Camera viewpoint and user ability affect accuracy. Use representative calibration and a fallback/recovery policy before real deployment.
- Phrase matching is strict and may reject valid utterances when ASR makes errors. Generated digits should be spoken separately. Short phrases can be less reliable for speaker recognition than longer speech.
- No always-on device-wide monitoring, recovery factor, admin console, key rotation, production retention scheduler, multi-document transaction deployment, or independently validated biometric accuracy claim.
- Production needs HTTPS, restricted database credentials, managed secrets, authenticated internal networks, dependency/security review, durable audit/retention policies, operational monitoring and privacy/legal review. Current Docker settings are localhost research defaults.

## Troubleshooting

- **DEGRADED health**: inspect backend logs, restore MongoDB, install full ML dependencies, verify model network access and restart. No weak speaker fallback runs.
- **Microphone/camera denied**: allow permissions in browser settings, close applications using the device, use localhost or HTTPS, and retry. Tracks stop after capture or page unmount.
- **Hand tracker unavailable**: run `python3 scripts/download_hand_model.py` after frontend installation, then rebuild if using production assets.
- **Low-quality audio**: move closer, reduce noise, avoid clipping, speak at normal volume for 2–10 seconds.
- **Expired challenge/network timeout**: start a fresh attempt. A consumed challenge is deliberately unusable even after a response is lost.
- **Gesture failure**: use the same hand, repeat your first three seconds, hold visibly still, then move at least roughly 12% of screen width/height in the direction shown by the arrow in the mirror preview.
- **429/cooldown**: the login page displays the remaining server-enforced cooldown as a minutes-and-seconds countdown and disables retry until it expires. Checking an existing lock does not extend it.
- **Lost encryption key**: existing profiles cannot be decrypted; restore your key backup or recreate profiles through an administrative data reset.

## Repository map

`backend/app/api/` contains route orchestration; `services/` contains isolated ML, challenge, crypto, quality, gesture and risk logic; `security/` contains session and request controls; `tests/` contains deterministic verification. `frontend/src/components/` contains capture and shared interface components; `pages/` contains routed flows. `scripts/` contains setup and evaluation tools.


## Verified implementation and remaining checks

See [VERIFICATION.md](VERIFICATION.md) for executed checks, environment details, and remaining human sensor testing. Real ECAPA and Whisper inference can be repeated with:

```bash
cd backend
.venv/bin/python ../scripts/smoke_models.py
```

This uses SpeechBrain's public example audio, produces a real normalized embedding and transcript, and never enrolls an account. It is a model compatibility smoke test, not an accuracy evaluation.

See [SECURITY.md](SECURITY.md) for the remaining ML-toolchain advisories and deployment boundaries.


## X2 workspaces and operation

- `/security-dashboard`: your authentication totals, session state, risk history and live account events. The API also returns alert records. The displayed anti-spoof count tracks voice-liveness failures, including heuristic rejections. It does not establish confirmed spoofing.
- `/continuous-auth`: explicit behavior consent, 20 baseline windows, opt-in observations roughly every 30 seconds by default, optional transient face presence, risk timeline and step-up prompt. Use both keyboard and pointer while collecting windows. Typed content and pointer coordinates never leave the browser; only statistics are sent. Presence is not identity verification.
- `/settings/privacy`: stored-modality inventory, face enrollment for existing accounts, behavioral deletion and link to full authenticated account deletion. Face enrollment uses real SFace inference and three active captures. Raw frames are not saved.
- `/model-monitoring`: model states, versions, hardware and actual available inference statistics. `NOT TRAINED`, `DEGRADED` and `UNAVAILABLE` are distinct from readiness.
- `/identity-graph`: stored modalities and current session verification gates.
- `/explainability`: your measured decision factors in development research mode.
- `/security-lab`: authenticated development-only evaluation of supplied local labeled score observations, with defensive attack coverage descriptions.

`RESEARCH_ENABLED=true` and non-production mode enable protected research endpoints. The example configuration disables research by default. The research view shows the active cutoff. Login requires risk below 50. Research pages never manufacture accuracy or events.

### API and state enforcement

The frontend uses `/api/v2`. Baseline `/api/v1` endpoints remain for compatibility and share the same face requirements and session enforcement. Additional APIs include `/model-health`, `/session/current`, `/session/risk`, `/session/monitoring`, `/session/signals`, `/session/presence`, `/session/step-up`, `/behavior/enrollment/start`, `/behavior/enrollment/sample`, `/privacy/status`, `/profile/face`, `/events`, and `/security-lab/evaluate`.

Authentication state is voice → face (when enrolled) → gesture → fusion → authenticated. Atomic claims prevent out-of-order/replayed submissions. Three failed challenges of either voice, face or gesture trigger a 180-second cooldown; counters reset at cooldown start or successful login.

During step-up, access is limited to session status, risk history, events, reauthentication and logout. Reauthentication requires fresh biometric challenges. A recorded factor failure revokes the session. The server enforces the deadline on session access. Successful step-up rotates the session and invalidates the previous cookie. High aggregate scores never override required gates. Research `AAL-*` selector utilities are experimental names and do not claim standards compliance; the active demo always requires voice and gesture, plus face when enrolled.

### Model and risk configuration

| Setting | Meaning |
|---|---|
| `FACE_THRESHOLD` | SFace cosine threshold, default 0.45; requires dataset calibration |
| `ANTISPOOF_MANIFEST` | Validated ONNX model manifest; absent means DEGRADED |
| `ANTISPOOF_REQUIRED` | Fail closed when a required neural anti-spoof model is absent |
| `ANTISPOOF_THRESHOLD` | Bonafide output threshold, default 0.8 |
| `FUSION_CHECKPOINT`, `GESTURE_CHECKPOINT` | Validated research model checkpoints, absent by default |
| `CONTINUOUS_INTERVAL_SECONDS` | Minimum behavior observation interval, default 30 |
| `STEP_UP_THRESHOLD`, `TERMINATION_THRESHOLD` | Session risk policy, defaults 50 and 90 |
| `STEP_UP_GRACE_SECONDS` | Time to finish step-up, default 180 |

Face capture now opens a preview first. Centre your face and let the camera focus, then start the challenge: a three-second preparation countdown, a frontal hold, and the server-selected movement. Identity matching uses the frontal hold; every movement frame must still match the same face. Login errors distinguish visibility, lighting/blur, movement, capture timing, continuity, and identity without exposing internal scores.

Face images are sent only after explicit capture consent. Browser/OS family is coarse session metadata, not invasive fingerprinting and not proof of identity. Session confidence is an uncalibrated rule/risk index. Client-provided hand/behavior telemetry can be forged; this is a research limitation, not solved by encryption or fusion.

## Research and report material

See [model cards](docs/MODEL_CARDS.md), [dataset/training/evaluation guide](docs/RESEARCH_GUIDE.md), and [project report](docs/PROJECT_REPORT.md). Training includes Siamese gesture Transformer and fusion MLP, checks for subject overlap in supplied splits, validation checkpoint selection, early stopping, evaluation on the supplied test split and unique experiment folders. A four-modality Transformer architecture is experimental. The normal demo does not require custom training.

`evaluation/` contains held-out metrics/confusion/ROC, ablation comparisons, benign robustness perturbations, drift review and real sample latency benchmarking. Dataset and experiment folders are Git-ignored. Do not upload retained offline research biometrics without separate consent. No empirical biometric accuracy results are included.

Biometric systems are probabilistic and can falsely accept or reject. Environment, population and accessibility affect outcomes. Real deployment requires demographic/accessibility testing, privacy review, calibrated thresholds and a security audit. Active face challenges are not certified presentation-attack detection. No trained anti-spoof model is bundled; this remains explicitly DEGRADED until one is supplied and validated.
