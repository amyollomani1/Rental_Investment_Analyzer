# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

**Requirements-gathering phase. No application code exists yet.** The repo holds only planning docs under `docs/`. There are no build, lint or test commands yet; add them here once the code is scaffolded.

The product is a rental-property investment analyzer. It calculates per-property investment metrics (cash flow, cap rate, cash-on-cash return) and uses an AI agent to flag risks. The results are shown in a CLI and a React web UI.

## Docs layout and which file is authoritative

- `docs/roadmap/MVP.md` — **the current, structured MVP spec** (features FEAT-01…07, user stories US-01…09, formulas, default assumptions, data model sketch, release plan R1.0–R3, open `[DECIDE]` questions). Start here.
- `docs/roadmap/MVP.txt` — the user's original freeform notes that MVP.md was restructured from. Kept for reference; don't treat it as the spec.
- `docs/architecture/stack.txt` — the chosen tech stack (see below).
- `docs/roadmap/releases.md` and `docs/roadmap/implementation-order.md` — currently identical **placeholder templates from an unrelated product** (order checkout, multi-currency). They should be replaced with the release plan from MVP.md §8; one of them is redundant.
- Empty stub files waiting for content: `docs/architecture/Designdescisions.txt`, `docs/design/wireframes.md`, `docs/product/{AgentReccomendations,InvestmentSummary,Map,Userpage}.txt`, and `docs/roadmap/Future.txt` (heading only). The misspelled file names and the mix of `.txt`/`.md` are known; the user plans to reorganize the docs.

## Decisions already made (see MVP.md)

- **The MVP runs on sample JSON data only.** Live listing search (city/state/radius), user accounts, saved searches, email reports, the "Recommended" tab and the map view are deferred to R2/R3.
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
