# Publication validation — 2026-12-29

The table records the original publication checks. See the follow-up below for later runs. Historical records in the application folder are explicitly historical. Passing tests do not establish biometric accuracy or spoof resistance.

| Check | Result | Evidence and limits |
|---|---|---|
| TypeScript and Vite production build | PASS | Local build after public-brand text updates |
| Frontend formatting | PASS | Prettier check across src; one existing file reformatted |
| Frontend lint | NOT AVAILABLE | No ESLint script configured; TypeScript and formatting checked |
| Backend synthetic/API suite | PASS | 67 tests in Linux Docker with mongomock |
| Real MongoDB integration | PASS | Same 67 tests against disposable vaultauth_test_* databases; fixtures delete only their own DBs |
| Dependency consistency | PASS | pip check in test container; local pip check also passed |
| Native macOS backend suite | BLOCKED | SciPy 1.15.2 native Mach-O loader error; reinstalling same version did not resolve it. Linux Docker suite passes |
| Python syntax | PASS | AST parsing of all 67 source/test/script Python files |
| Docker configuration / build | PASS | Fresh Docker build/start completed; frontend proxy reaches READY backend; pip check passes |
| Running API/database/models | PASS | Health reported database, ECAPA, ASR and face READY |
| Real speech inference | PASS | Real normalized 192-D ECAPA output and Whisper phrase match on official public example; no enrollment |
| Face verification | PARTIAL | Real models load; synthetic identity/movement/continuity tests pass; live personal camera accuracy unverified |
| Gesture and behaviour | PASS (logic) | DTW, motion, anomaly scoring, encrypted baseline and policy tests; live hardware usability unverified |
| Fusion, sessions and step-up | PASS (logic) | Required gates, account isolation, expiry, revocation and step-up tests |
| Evaluation utilities | PASS (fixtures) | Calibration reports/plots and research metric tests; no real-data biometric results |
| Privacy and large-file review | PASS for publication candidates | Source/config/docs only; local environment, weights, databases, data and dependencies excluded |
| Secret scan | PASS for staged source | Gitleaks 8.30.1 checksum verified; staged-source scan found no leaks; local environment secrets separately detected, confirmed ignored and absent from staged blobs |
| Git history | EMPTY before publication | Existing main branch had no commits or remote; no old history to expose/rewrite |
| Public preview | PASS | Signed-out desktop landing page captured from the running Docker app. Live microphone and personal camera checks remain unverified. |
| Full dependency vulnerability audit | NOT RUN | Historical advisory notes retained; no current vulnerability-free claim |
| GitHub push | PASS | [Initial commit](https://github.com/shreyasv045/VaultAuth-Nexus-AI/commit/a18589558120a728a08d650f25b1142cf3c7cdc7) matched origin/main and passed a Gitleaks history scan |
| Fresh GitHub clone | PASS for build and tests | Generated ignored environment, installed frozen frontend dependencies in Node 22 Alpine, ran Prettier and production build. All 67 backend tests passed in the rebuilt application image. The clone reused this image. A cold model download and full sensor login were outside this check. |
| GitHub Actions | PASS | [Both jobs passed on the initial release](https://github.com/shreyasv045/VaultAuth-Nexus-AI/actions/runs/52485706307) |

## Changes made during preparation

Added repository-level documentation, current architecture/module inventory, API reference, privacy, evaluation and installation guides, contribution/security/third-party notices, and lightweight CI. Preserved the application's directory, dependency pins, lockfile, data volumes and model caches. Display branding changed to VaultAuth Nexus AI; underlying service IDs remain compatible.

Expanded Git/Docker exclusions and corrected stale X1 documentation about face and continuous monitoring. Test settings now clear matching host environment fields before construction: Docker's RESEARCH_ENABLED had contaminated two tests. Application authentication logic was not weakened or redesigned.

## Documentation follow-up

Against application revision [07c5dee](https://github.com/shreyasv045/VaultAuth-Nexus-AI/commit/07c5dee), all 67 backend tests passed with mongomock using the alternate macOS 12 ARM64 wheel of the pinned SciPy 1.15.2 in a temporary directory. The default local SciPy wheel had failed to load. The frontend build passed with the frozen lockfile in Node 22 Alpine after a native Rollup loading failure. Neither check changed dependency pins.

The API reference matched all 37 v2 routes in the generated development schema. Synthetic fixtures exercised one epoch each of gesture and fusion training, checkpoint evaluation, score ablation and both calibration scripts in a temporary copy. These checks cover software execution only. No participant data or deployed checkpoints were produced.

## Remaining validation

A representative consented participant study, measured FAR/FRR/EER, demographic/accessibility assessment, trained research checkpoints, validated neural anti-spoofing, and production deployment assessment remain outstanding. Do not present synthetic tests or model readiness as those results.
