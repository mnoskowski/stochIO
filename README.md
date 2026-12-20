# StochIO

[![CI/CD](https://github.com/mnoskowski/stochIO/actions/workflows/ci.yml/badge.svg)](https://github.com/mnoskowski/stochIO/actions/workflows/ci.yml)

Algorithmic chemistry practice API built with **FastAPI**, **async SQLAlchemy 2.0**, **PostgreSQL 18**, **Docker**, and **Terraform on GCP**.

Instead of a static database of questions, StochIO deterministically generates problem parameters from 63-bit seeds. User accuracy and solve-times are tracked across individual problem types, making it easy for the user to acknowledge their issues.

- **Live API (`europe-central2`):** https://stochio-3rwl5safcq-lm.a.run.app
- **Swagger UI:** https://stochio-3rwl5safcq-lm.a.run.app/docs
- **Health check:** https://stochio-3rwl5safcq-lm.a.run.app/health *(scales to zero when idle)*

### Stack
- **Backend:** Python 3.12, FastAPI, Pydantic v2, async SQLAlchemy 2.0 (`asyncpg`), Alembic, `molmass`
- **Security:** Argon2id password hashing, HS256 JWT in `HttpOnly` + `SameSite=Lax` cookies (`Secure` in prod), stateless HMAC-SHA256 problem tokens
- **Quality:** `uv`, `ruff` (lint + format + `ASYNC` rules), `pyright` (strict), `pytest` + `pytest-asyncio` (62 tests, savepoint rollback isolation)
- **Infra & CI/CD:** Multi-stage non-root `Dockerfile`, Docker Compose (`db` → `migrate` → `backend`), Terraform (`infra/`), keyless GitHub Actions CI/CD via GCP Workload Identity Federation

---

## Architecture
```mermaid
flowchart LR
    Dev["Git Push"] --> GHA["GitHub Actions CI/CD<br/>(ruff, pyright, pytest, tf validate)"]
    GHA -->|"OIDC (WIF)<br/>stochio-deployer SA"| AR["Artifact Registry<br/>(5 latest images)"]
    GHA -->|"gcloud run services update"| CR["Cloud Run v2<br/>(stochio-runtime SA)"]
    Client["Client / Swagger UI"] -->|HTTPS| CR
    CR -->|"/cloudsql Unix socket<br/>(IAM + mTLS)"| SQL[("Cloud SQL<br/>PostgreSQL 18")]
    CR -->|"per-secret IAM<br/>(secretAccessor)"| SM["Secret Manager<br/>(DATABASE_URL, SECRET_KEY)"]
```

## Infrastructure & CI/CD (`infra/`, `.github/workflows/ci.yml`)
- **Terraform** (`infra/`) manages GCP project APIs, Artifact Registry, Secret Manager containers, Cloud Run v2 (`0..2` instances, `/health` startup probe, `/cloudsql` socket mount), and Workload Identity Federation.
- **Least-privilege IAM:** `stochio-runtime` gets only `roles/cloudsql.client` and per-secret `roles/secretmanager.secretAccessor`; `stochio-deployer` gets `roles/artifactregistry.writer`, `roles/run.developer`, and `roles/iam.serviceAccountUser` scoped strictly to `stochio-runtime`.
- **Keyless CD:** Pushes to `main` (protected by SSH-signed commits) run `backend-checks` and `terraform` first. On success, GitHub Actions exchanges an OIDC token via WIF, pushes an immutable `:${GITHUB_SHA}` image, updates Cloud Run (`gcloud run services update`), and smoke-tests `/health`.
- **Secrets:** Provisioned with `gcloud secrets versions add` - lives only on GCP`.

### Roadmap
- **Frontend** - Small guest sandbox served from the same container in React + Vite.
- **Spaced Repetition** - FSRS-6 based spaced repetition using flashcards
- **Gap analysis** - Per-user gap analysis working along flashcards



