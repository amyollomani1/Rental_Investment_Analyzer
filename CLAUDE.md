# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

**FEAT-01 (listing ingestion) is built; nothing else is.** The backend is in `backend/`. Known gap: the HOA fee field in HasData's response is unknown (their docs don't publish the format), so properties with an HOA get an estimated $0. Don't guess field names; get a sample.

The product is a rental-property investment analyzer. It calculates per-property investment metrics (cash flow, cap rate, cash-on-cash return) and uses an AI agent to flag risks. The results are shown in a CLI and a React web UI.

## Commands

Start the database from the repo root: `docker compose up -d --wait db` (Postgres 16 on port 5433).

Run the rest from `backend/`:

- Set up: `python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev]'`
- Migrate: `.venv/bin/alembic upgrade head`
- New migration: `.venv/bin/alembic revision --autogenerate -m "..."`
- Test: `.venv/bin/pytest` (needs the database running; uses a separate `analyzer_test` database). One test: `.venv/bin/pytest tests/test_ingest.py::test_name`
- Lint and format: `.venv/bin/ruff check . && .venv/bin/ruff format .`
- Add listings: `.venv/bin/analyzer add <zillow-url> ... [--refresh]`
- Save one raw HasData response: `.venv/bin/analyzer sample <zillow-url> tests/fixtures/raw/<name>.json` (git-ignored, because it contains agent contact details). This is a live call that costs 10 credits, so never run it without asking. Tests must never call HasData.

## Docs layout and which file is authoritative

- `docs/roadmap/MVP.md` — **the current, structured MVP spec** (features, user stories, formulas, default assumptions, data model sketch, release plan, open `[DECIDE]` questions). Start here.
- `docs/roadmap/implementation-order.md` — release checklist, still partly placeholder (the "Basic Order Checkout" line is from an unrelated template).
- `docs/architecture/stack.txt` — the chosen tech stack (see below).
- Empty stubs waiting for content: `docs/architecture/Designdescisions.txt`, `docs/design/wireframes.md`.

## Decisions already made (see MVP.md)

- **The MVP gets listings from Zillow links the user supplies**, fetched through HasData (FEAT-01 in MVP.md). Listing search (city/state/radius), user accounts, saved searches, email reports, the "Recommended" tab and the map view are deferred to R2/R3.
- **Financial metrics are deterministic Python code, never calculated by the LLM.** The AI agent only returns structured (Pydantic) output: `risk_level`, `risks[]`, `summary`.
- Assumptions (down payment, rate, vacancy, management, etc.) live in one config object with defaults. They are read-only in the MVP and become user-editable in R1.1.
- Zillow has no public listings API, and scraping it breaks their terms. The real data source is an open `[DECIDE]` item and must be settled before R2 search is designed.

## Planned stack (docs/architecture/stack.txt)

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic
- DB: PostgreSQL 16 (raw source records in a JSONB column)
- Agent: LLM call with structured Pydantic output
- Frontend: React + TypeScript (Vite)
- Local: Docker Compose (db, api, web)
- Cloud: Azure Container Apps, ACR, managed Postgres, Key Vault. IaC: Terraform with state in Azure Blob. CI/CD: GitHub Actions.
