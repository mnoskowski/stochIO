# StochIO

[![CI/CD](https://github.com/mnoskowski/stochIO/actions/workflows/ci.yml/badge.svg)](https://github.com/mnoskowski/stochIO/actions/workflows/ci.yml)

Algorithmic chemistry practice API built with **FastAPI**, **async SQLAlchemy 2.0**, **PostgreSQL 18**, **Docker**, and **Terraform on GCP**.

Instead of a static database of questions, StochIO deterministically generates problem parameters from 63-bit seeds. The app tracks accuracy and solve times per problem type to surface weak spots.

- **Live API Docs (europe-central2):** https://stochio-3rwl5safcq-lm.a.run.app/docs

- **Health check:** https://stochio-3rwl5safcq-lm.a.run.app/health *(scales to zero when idle)*

*Note: Initial loading may take a few seconds as the service scales up on demand (cold start).*

### Stack
- **Backend:** Python 3.12, FastAPI, Pydantic v2, async SQLAlchemy 2.0 (`asyncpg`), Alembic, `molmass`
- **Security:** Argon2id passwords, HS256 JWT cookies (`HttpOnly`, `SameSite=Lax`, `Secure` in prod), stateless HMAC-SHA256 problem tokens
- **Quality:** `uv`, `ruff` (including `ASYNC` rules), `pyright` (strict), `pytest` + `pytest-asyncio`
- **Infra & CI/CD:** Multi-stage non-root `Dockerfile`, Compose, Terraform (`infra/`), GitHub Actions CI/CD via GCP WIF

## Local Setup

### Docker Compose (full stack)
```bash
docker compose up --build
curl http://localhost:8000/health
```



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

## Infrastructure & CI/CD
- **Terraform (`infra/`):** Provisions APIs, Artifact Registry, Secret Manager containers, Cloud Run v2, and WIF.
- **IAM & CD:** Separate runtime and deploy identities with least-privilege, resource-scoped roles. Pushes to `main` run checks and Terraform validation first, then deploy via keyless OIDC and smoke-test end-points.
- **Secrets:** Managed in Secret Manager (`gcloud secrets versions add`); never stored in the repo.

## Trade-offs
- **`molmass` over `mendeleev`:** Keeps IUPAC parsing without pulling heavy scientific stacks into cold starts.
- **Stateless HMAC problem tokens:** Avoids DB writes for guest attempts and computes solve duration server-side.
- **Savepoint-isolated tests:** Rolls back per-test transactions for fast, clean runs *(details in `docs/`)*.

### Roadmap
- **Frontend:** Small guest sandbox served from the same container in React + Vite
- **Spaced Repetition:** FSRS-6 based spaced repetition using flashcards
- **Gap analysis:** Per-user gap analysis working alongside flashcards



