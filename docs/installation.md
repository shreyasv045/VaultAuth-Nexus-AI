# Installation and reproducibility

Clone [the repository](https://github.com/shreyasv045/VaultAuth-Nexus-AI). Start each native setup block at the repository root in a new terminal. Generate `backend/.env` only once and skip that step if it already exists. Keep that directory name for an existing Docker installation: changing the Compose project name can select different named data volumes.

## Recommended: Docker

Prerequisites: Docker Desktop on macOS/Windows, or Docker Engine + Compose on Linux; Python 3 for secret generation; network access for packages/models; a recent Chromium browser, microphone and camera. CPU inference is configured. Allow multiple GB of disk and about 8 GB available RAM as a starting point, not a measured minimum.

~~~bash
cd VaultAuth-Nexus-AI/vaultauth-neural-x
python3 scripts/generate_env.py
docker compose config --quiet
docker compose up --build
~~~

Windows uses **py scripts/generate_env.py**. Visit http://localhost:8080 or http://127.0.0.1:8080. Model startup may take several minutes. Inspect **docker compose logs -f backend** locally, but do not publish logs containing personal data. **docker compose stop** preserves named MongoDB/model volumes. Do not use volume-deleting commands unless intentionally discarding data.

## Native backend

Python 3.12, MongoDB 7, and matching pinned dependencies are expected. Linux may need libsndfile1 and libgomp1; macOS/Windows wheel availability depends on architecture. Native Windows has not been separately validated. On macOS, see the [validation notes](validation.md) for the SciPy and Rollup loading issues and Docker alternative.

~~~bash
cd vaultauth-neural-x
python3 scripts/generate_env.py
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python download_face_models.py --directory pretrained_models
python run.py
~~~

PowerShell activation: **.venv\Scripts\Activate.ps1**. Windows venv creation: **py -3.12 -m venv .venv**. Before starting the backend, run a local MongoDB service or, from the application directory, **docker compose -f docker-compose.yml -f docker-compose.local.yml up -d mongodb**. This optional override binds MongoDB only to loopback.

## Native frontend

Use Node 22 and pnpm 11.19.0, matching Docker. Preserve pnpm-lock.yaml.

~~~bash
cd vaultauth-neural-x/frontend
corepack enable
corepack prepare pnpm@11.19.0 --activate
pnpm install --frozen-lockfile
python3 ../scripts/download_hand_model.py
pnpm dev
~~~

Open http://localhost:5173. Vite proxies /api to 127.0.0.1:8000. Production build: **pnpm build**. Browser media requires localhost or HTTPS. The download script validates the MediaPipe task SHA-256 and copies matching package WASM; copying source alone does not supply those ignored assets.

## Models

| Model | Local cache / setup |
|---|---|
| ECAPA | backend/pretrained_models/ecapa plus huggingface cache; auto-download pinned revision on startup |
| Whisper base.en | backend/pretrained_models/whisper; auto-download, CPU int8; alias not revision-pinned |
| YuNet + SFace | backend/pretrained_models; explicit downloader or Docker initialization; pinned SHA-256 |
| MediaPipe | frontend/public/models and mediapipe/wasm; download script after frontend dependencies |
| Anti-spoof ONNX | Not included; explicit manifest/validated compatible weights required |
| Research gesture/fusion | Not included; train with consented disjoint datasets, then configure checkpoint path |

Keep the complete caches to reduce repeat downloads. A fully offline startup has not been verified. For Docker, mount optional artifacts into the backend container or place them in its model volume and configure paths visible inside the container. Runtime speaker, face and ASR use CPU. Research training can select CUDA, MPS or CPU. Upstream model licenses are separate from source licensing; see [notices](../THIRD_PARTY_NOTICES.md).

## Configuration and troubleshooting

**backend/.env.example** is the authoritative template. The generator creates unique JWT and 32-byte encryption secrets without printing them and refuses overwrite. There is intentionally no duplicate root .env file.

Common issues: start Docker first; allow microphone/camera permissions; use exactly an allowed localhost/127.0.0.1 origin; await model readiness; download MediaPipe assets after installing dependencies; speak digits individually; use good face lighting and a small turn. Follow the mirror-preview arrows. Eligible ordinary face and gesture failures allow a retry within the original three-minute attempt. Step-up requires fresh verification. By default, three failures in the same stage trigger a three-minute account cooldown.

LOAD_MODELS=false allows API exploration but denies biometric login. RESEARCH_ENABLED must be explicitly enabled in development for research views. The overall READY status at `/api/v2/health` covers MongoDB, speaker verification, ASR and neural anti-spoofing when required. Check face and optional anti-spoof status separately. Browser hand tracking requires its own assets. Missing required anti-spoof weights with ANTISPOOF_REQUIRED=true block authentication.

See the [application guide](../vaultauth-neural-x/README.md) for full settings and additional operational notes.
