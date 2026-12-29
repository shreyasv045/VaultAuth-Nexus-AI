# Contributing

Follow [installation](docs/installation.md). Use a focused branch (for example codex/documentation-fix) and describe the issue, implementation and validation in a pull request.

Preserve dependency pins and pnpm lockfile unless an upgrade is intentional and tested. Format frontend source with Prettier; check TypeScript and Vite. Run pytest for changes to biometric processing, state transitions or controls. Use isolated databases, never a personal or deployed user database.

Document model input/output contracts, preprocessing, provenance, licensing, weights and evaluation protocol. Distinguish synthetic fixtures, pretrained integration, trained models and real evaluation. A checkpoint's “validated” flag is not independent evidence of effectiveness.

Never submit secrets, real biometric recordings/templates, typed content, session tokens, private datasets, logs, database dumps or unauthorized checkpoints. Use synthetic fixtures. Update documentation with behaviour changes. Do not weaken mandatory gates to make tests pass.

No source-code license has been selected; confirm contribution and reuse terms with the maintainer before substantial external contributions.
