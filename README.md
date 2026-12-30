# VaultAuth Nexus AI

### Multimodal biometric authentication with opt-in session monitoring

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square)
![PyTorch](https://img.shields.io/badge/PyTorch-2.11-EE4C2C?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square)
![MongoDB](https://img.shields.io/badge/MongoDB-7-47A248?style=flat-square)

VaultAuth Nexus AI is a full-stack biometric authentication research prototype that combines pretrained speaker and face models with spoken challenges and temporal hand gestures. A React interface captures consented inputs, while a FastAPI backend validates challenges, compares biometric templates and enforces mandatory checks before applying rule-based score fusion. MongoDB stores encrypted templates and revocable sessions. After login, optional behavioural monitoring uses a personal baseline to update session risk and request reauthentication or terminate a session. The project explores the engineering challenges of combining heterogeneous biometric signals, protecting sensitive data and building reproducible evaluation tools without treating model integration as evidence of real-world security or accuracy.

**Status:** engineering prototype; representative biometric evaluation pending. Neural voice anti-spoof weights are not supplied. Learned gesture/fusion models require training. Monitoring is opt-in and page-scoped.

## Application preview

![VaultAuth Nexus AI landing page with enrollment and authentication controls](docs/screenshots/landing-page.png)

## Problem and objectives

Voice varies with microphones, noise and illness; face verification depends on lighting and pose; gestures vary with speed and motor ability. A single successful comparison does not establish trustworthy capture or prevent session misuse. This project investigates multiple required checks, fresh challenges, encrypted templates and risk-driven session controls. It does **not** establish improved security or accuracy without a representative comparative study.

Implemented objectives: integrate pretrained recognition, verify random spoken challenges, match temporal gestures, enforce required factors, detect behavioural deviation, protect templates, and provide reproducible evaluation tools.

## Features and models

| Feature | Technology / implementation | Status |
|---|---|---|
| Registration and enrollment | Consent, five voice samples, three repetitions of one gesture and three face captures if selected | Implemented |
| Speaker verification | SpeechBrain ECAPA-TDNN, 192-D normalized embeddings, cosine matching | Pretrained integration |
| Speech challenge | Server-side faster-whisper; exact normalized words/digits; expiring one-use proof | Implemented |
| Voice liveness indicators | Decoded-waveform duplication, repeated chunks, quality and fresh phrase | Heuristic; not validated anti-spoofing |
| Face identity | OpenCV YuNet detection and aligned SFace 128-D embeddings | Pretrained integration |
| Face movement | Random gentle turn or closer movement, continuity and timing | Active geometric challenge |
| Gesture matching | MediaPipe 21 landmarks, temporal features, DTW, hold/direction challenge | Implemented baseline |
| Failed-factor retry | Eligible face or gesture retries preserve earlier checks until the original deadline | Ordinary login only |
| Behaviour | Isolation Forest and robust deviation on keyboard and mouse statistics from 20 accepted baseline windows | Personal enrollment required |
| Fusion | Fixed weighted scores, mandatory gates and cross-modal checks | Rule-based |
| Continuous session monitoring | Browser sends periodic statistics and, with separate consent, face frames | Opt-in on `/continuous-auth` |
| Adaptive risk and step-up | Restrictions, fresh biometric login, rotation or revocation | Implemented |
| Analytics and privacy | Personal history, audit stream, baseline and account deletion, public model status | Implemented |
| Evaluation | FAR/FRR/approximate EER, ROC, calibration, ablation, latency, drift | Offline tools and score evaluation API, formal study pending |
| Neural gesture / fusion | Transformer gesture encoder, fusion MLP, checkpoint-gated research APIs | Research only, excluded from login |
| Multimodal Transformer | Four-modality experimental architecture | Architecture only |
| Neural voice anti-spoof | ONNX adapter with checksum manifest | Optional, no weights bundled |

See the [25-module inventory](docs/architecture.md), [model cards](vaultauth-neural-x/docs/MODEL_CARDS.md), and [third-party notices](THIRD_PARTY_NOTICES.md).

## Technology stack

| Area | Technologies |
|---|---|
| Languages | Python, TypeScript, JavaScript |
| Frontend | React 19, Vite, React Router, Recharts, MediaPipe Tasks Vision, AudioWorklet |
| Backend | FastAPI, Uvicorn, Pydantic, PyMongo |
| Neural inference | PyTorch, torchaudio, SpeechBrain, faster-whisper, OpenCV YuNet/SFace |
| Numerical / ML | NumPy, SciPy, scikit-learn Isolation Forest, DTW |
| Storage / controls | MongoDB 7, AES-256-GCM, signed JWT cookies with server-side revocation |
| Development | pytest, mongomock or isolated real MongoDB, TypeScript, Prettier, Docker Compose |

## Architecture

```mermaid
flowchart TD
    UI[React browser] --> Voice[Transient WAV]
    UI --> Face[Face frames if enrolled]
    UI --> Hand[MediaPipe temporal landmarks]
    Voice --> ASR[Whisper phrase check]
    Voice --> Speaker[ECAPA cosine comparison]
    Voice --> Indicators[Replay and quality indicators]
    Face --> Identity[YuNet and SFace plus movement]
    Hand --> Gesture[DTW identity plus hold and motion]
    ASR --> Gates[Mandatory gates]
    Speaker --> Gates
    Indicators --> Gates
    Identity --> Gates
    Gesture --> Gates
    Gates --> Fusion[Rule-based weighted fusion]
    Fusion --> Session[Revocable session]
    Session --> Monitor[Opt-in page-scoped signals]
    Monitor --> Behavior[Behaviour score if available]
    Monitor --> Presence[Optional face presence and quality]
    Behavior --> Risk[Session risk]
    Presence --> Risk
    Risk --> Policy[Allow / monitor / step-up / terminate]
    Session --> Sessions[Session record in MongoDB]
    DB[(MongoDB)] --> Templates[Decrypt enrolled templates for comparison]
    Templates --> Speaker
    Templates --> Identity
    Templates --> Gesture
```

Voice and gesture are mandatory. Face verification becomes mandatory once enrolled. Behaviour affects session risk only after login.

On the monitoring page, the browser attempts to submit statistics roughly every 30 seconds by default, following the configured server interval. A new anomaly score requires a completed baseline and at least five key presses and 20 mouse movements in the window. Otherwise the server can reuse the previous score. Optional camera checks assess face presence and quality without comparing the face to the enrolled identity. Three consecutive missing or low-quality samples add risk. The server updates risk when it receives signals. Monitoring is limited to the page where the user enabled it.

## Enrollment and authentication

### Enrollment

```mermaid
flowchart TD
    Consent[Account details and consent] --> Voice[Five voice samples]
    Voice --> Gesture[Repeat one gesture three times]
    Gesture --> Face{Face selected at signup?}
    Face -->|Yes| Capture[Three face captures]
    Face -->|No| Review[Review]
    Capture --> Review
    Review --> Store[Encrypt templates and activate account]
```

### Authentication

The diagram shows ordinary login. Retry arrows apply only when the server offers a retry and the account is outside cooldown.

```mermaid
flowchart TD
    Start[Username and fresh voice challenge] --> Voice{Voice and phrase pass?}
    Voice -->|No| End[Reject or cooldown]
    Voice -->|Yes| Face{Face enrolled?}
    Face -->|Yes| Verify[Face identity and movement]
    Verify -->|Pass| Gesture[Gesture identity and motion]
    Verify -->|Fail| RetryF[Fresh face-only retry]
    RetryF --> Verify
    Face -->|No| Gesture
    Gesture -->|Fail| RetryG[Fresh gesture-only retry]
    RetryG --> Gesture
    Gesture -->|Pass| Risk{Required gates and risk pass?}
    Risk -->|Yes| Session[Signed and revocable session]
    Risk -->|No| End
```

- Each retry needs a single-use token and a fresh challenge. The original three-minute deadline stays fixed. A failed voice check or a final risk denial requires a new attempt.
- By default, three recorded failures at the same stage trigger a three-minute account cooldown. An expired or invalid challenge submitted during an active attempt can count as a failure. Successful login or the start of cooldown resets the stage counters. Challenges default to 60 seconds and sessions to 15 minutes.
- Step-up restricts access and requires fresh checks for all enrolled factors. Success replaces the session. A recorded verification failure revokes it. The server checks the step-up deadline on session access.
- Login requires ECAPA and Whisper, plus the face models for face-enrolled accounts. Neural voice anti-spoofing is optional by default. Setting `ANTISPOOF_REQUIRED=true` blocks login if its model is unavailable.

Previews are mirrored and arrows match displayed movement. Captured pixels/landmarks retain original coordinates. Face turns should be small enough to keep both eyes visible.

## Installation

```bash
git clone https://github.com/shreyasv045/VaultAuth-Nexus-AI.git
cd VaultAuth-Nexus-AI/vaultauth-neural-x
python3 scripts/generate_env.py
docker compose up --build
```

Open [localhost:8080](http://localhost:8080). Docker must be running. First build/start downloads packages and weights; allow several GB of disk and 8 GB available RAM as a practical starting point, not a measured minimum. CPU inference is the default. Live enrollment needs a microphone/webcam and browser permissions.

The generator creates **backend/.env**, never prints secrets and refuses to overwrite an existing file. Losing the encryption key prevents template recovery. Do not commit this file.

On Windows with Docker Desktop use **py scripts/generate_env.py**. Linux uses Docker Engine with Compose; macOS uses Docker Desktop. Native installation and model setup are in the [installation guide](docs/installation.md) and [application guide](vaultauth-neural-x/README.md). The historical application directory is preserved for existing local paths and Docker data.

## Algorithms and evaluation

Speaker and face matching use normalized embeddings and cosine similarity:

```math
\cos(\theta)=\frac{A\cdot B}{\|A\|\,\|B\|}
```

Gesture matching aligns temporal sequences with DTW. Behaviour uses Isolation Forest plus robust deviation. [Login fusion](vaultauth-neural-x/backend/app/services/multimodal_fusion_service.py) gives each available identity score twice the weight of each phrase, quality or liveness score. It adds penalties for previous failures and disagreement between identity scores. Login requires all mandatory checks and risk below 50. The research view shows the active login cutoff. The legacy `RISK_THRESHOLD` setting does not control this decision. The confidence value is an **uncalibrated index**.

[Session risk](vaultauth-neural-x/backend/app/services/session_intelligence.py) starts from login risk and considers behavioural deviation, repeated face absence, browser/OS familiarity and session age. The default thresholds are 50 for step-up and 90 for revocation.

$$
FAR=\frac{FP}{FP+TN},\qquad FRR=\frac{FN}{FN+TP}
$$

EER is approximated at a sampled threshold where FAR and FRR are closest. The voice and gesture calibration scripts generate JSON, threshold CSV and plots from supplied labeled scores. Latency benchmarks require local samples. Drift comparison is an offline function for two sets of genuine scores. Ablation compares score averages; it does not measure a trained neural fusion model.

**No representative participant study or real-world FAR/FRR/EER result is claimed.** Synthetic fixtures validate calculations and control flow only. See [evaluation](docs/evaluation.md) and the [research protocol](vaultauth-neural-x/docs/RESEARCH_GUIDE.md).

## API and development

The frontend calls **/api/v2**. Core routes retain v1 aliases. Intelligence routes are v2-only. See the [API reference](docs/api-reference.md).

Research endpoints require an authenticated session, non-production mode and `RESEARCH_ENABLED=true`. Research is disabled by default. The gesture and fusion research endpoints also need trained checkpoints. The research view reads an optional offline report from `EVALUATION_REPORT_PATH`.

The native development backend serves the schema at `http://localhost:8000/openapi.json`. Swagger UI at `/docs` uses a page-specific script nonce and requires access to jsDelivr. The Docker proxy exposes the app and `/api/` paths.

```bash
cd vaultauth-neural-x/backend
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q --disable-warnings
python -m pip check
cd ../frontend
pnpm install --frozen-lockfile
pnpm check:format
pnpm build
```

CI checks synthetic application logic and research architecture mechanics with CPU PyTorch. It does not use cameras, microphones, private data or pretrained checkpoints.

## Security, privacy and responsible AI

- AES-256-GCM protects templates and behaviour baselines with fresh nonces and owner binding.
- Single-use challenges, allowed origins, rate limits, cooldowns and revocable HttpOnly cookies constrain requests.
- The application processes raw audio and face frames transiently. Hand images stay in the browser. MongoDB stores derived templates and attempt metadata. Replay checks store audio fingerprints with a one-day expiry, separate from account deletion.
- Leaving the monitoring page stops browser collection. The browser also requests server-side deactivation on exit. Use **Stop monitoring** for an explicit stop while connected. Behaviour reports contain aggregate statistics and exclude typed text.
- Browser telemetry is forgeable. There is no sensor attestation, certified presentation-attack detection or proven deepfake resistance.
- Demographic differences, accessibility, illness, fatigue, noise and lighting require representative evaluation. A recovery factor is absent.
- Compose is a local demonstration setup. TLS, managed secrets, retention policies, dependency review and deployment hardening remain necessary.

Read [SECURITY.md](SECURITY.md) and [privacy](docs/privacy.md). No compliance or security certification is claimed.

## Repository map

```text
.
├── README.md, SECURITY.md, CONTRIBUTING.md, THIRD_PARTY_NOTICES.md
├── .github/workflows/ci.yml
├── docs/                       # Current technical and validation documents
└── vaultauth-neural-x/          # Preserved application directory
    ├── backend/app/            # API, inference, security and database
    ├── backend/tests/          # Synthetic algorithm and integration tests
    ├── backend/.env.example    # Supported settings without real secrets
    ├── frontend/src/           # Capture, login, dashboards and monitoring
    ├── frontend/public/        # PCM worklet; downloaded assets ignored
    ├── scripts/               # Setup, downloads and calibration
    ├── training/              # Gesture/fusion/behaviour research
    ├── evaluation/            # Metrics, ablation, robustness, drift, latency
    ├── docs/                  # Model cards and research protocol
    └── docker-compose.yml
```

## Research relevance and next steps

The project connects speech processing, computer vision, temporal alignment, anomaly detection and secure software engineering. Does requiring multiple biometric checks improve robustness at practical latency under disjoint-user and cross-device evaluation? This remains a research question.

Next steps: representative consented datasets, calibrated thresholds, measured liveness evaluation, trained research checkpoints, recovery/accessibility options and deployment hardening. Integrating ECAPA, Whisper and SFace is not original training of these pretrained models.

## Documentation and licensing

- [Architecture and module inventory](docs/architecture.md)
- [Algorithms and thresholds](docs/algorithms.md)
- [Installation](docs/installation.md)
- [API reference](docs/api-reference.md)
- [Privacy](docs/privacy.md)
- [Evaluation](docs/evaluation.md)
- [Validation](docs/validation.md)
- [Contributing](CONTRIBUTING.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)

No original-source license has been selected. Publication does not relicense third-party models or datasets. Weights, private datasets, real biometric samples, credentials and database contents are excluded.
