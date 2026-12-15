# MVP Spec — Rental Investment Analyzer

> Status: **DRAFT**. Restructured from `MVP.txt`. Items marked **[DECIDE]** need an answer before building.

## 1. Goal

Show that the full pipeline works from start to finish: load property listings from Zillow links, calculate investment metrics, have an AI agent assess each property's risks, store the results in Postgres, and show them in a CLI and a React page. Deploy it to Azure with Terraform and CI/CD.

The MVP is a **working skeleton built on Zillow links the user supplies** (US-10). Listing search, accounts and emails come in later releases (see §8).

## 2. Users and stories

**Persona: Mary**, a part-time real-estate investor. She wants to see quickly which properties in an area are worth a closer look.

| ID | Story | In MVP? |
|----|-------|---------|
| US-01 | As Mary, I want to see a table of properties with their key investment numbers, so I can compare them at a glance. | ✅ |
| US-02 | As Mary, I want to sort and filter the table (e.g. positive cash flow only), so I can focus on good candidates. | ✅ |
| US-03 | As Mary, I want a short AI-written summary of risks for each property, so I know what to investigate. | ✅ |
| US-04 | As Mary, I want to click a property and open its original listing. | ✅ |
| US-05 | As Mary, I want to see the assumptions behind the numbers (down payment, rate, vacancy…), so I can trust them. | ✅ (read-only) |
| US-06 | As Mary, I want to change those assumptions and see the numbers update. | ❌ R1.1 |
| US-07 | As Mary, I want to search a city/state + radius with real listings. | ❌ R2 |
| US-08 | As Mary, I want to save a search and get emailed the best matches daily/weekly. | ❌ R3 |
| US-09 | As Mary, I want an account where I manage my email, password and report settings. | ❌ R3 |
| US-10 | As Mary, ideally i want to add zillow link, and then the software scrapes the information and calculates the metrics. Mary can add multiple zillow links at a time| 

## 3. Features in scope

### FEAT-01 — Listing ingestion from Zillow links
- `analyzer add <url> <url> ...` takes one or more Zillow links (CLI arguments only in the MVP).
- HasData's Zillow Property API turns each link into JSON. The response is validated with Pydantic and stored in Postgres, with the raw response in a JSONB column.
- **Unique key:** Zillow's `zpid`. A link that is already stored is skipped without an API call, unless `--refresh` is passed, which re-fetches and updates it.
- **Missing rent, tax, insurance or HOA:** filled with a default from the assumptions config and listed in `estimated_fields`, so the UI can mark it as estimated. Proposed defaults: rent 0.7% of price per month, tax 1.1% of price per year, insurance 0.5% of price per year, HOA $0. **[DECIDE]** Confirm for your market.
- **HasData fields used** (everything is under `property` in the response):

| Our field | HasData field |
|---|---|
| `zpid`, `listing_url`, `listed_date` | `id`, `url`, `datePosted` |
| `address`, `city`, `state`, `zip` | `address.street`, `.city`, `.state`, `.zipcode` |
| `lat`, `lng` | `geo.latitude`, `geo.longitude` |
| `listing_price` | `price` |
| `estimated_market_value` | `zestimate.zestimate` |
| `estimated_monthly_rent` | `zestimate.rentZestimate` |
| `annual_property_tax` | `resoData.taxAnnualAmount`, else the latest `taxHistory[].taxPaid` |
| `annual_insurance` | Not provided, always estimated |
| `hoa_monthly` | $0 if `resoData.hasAssociation` is false. **Todo:** the fee field is unknown until we have a sample with an HOA. Until then it defaults to $0 and is marked as estimated |
| `beds`, `baths`, `sqft`, `year_built` | `beds`, `baths`, `area.livingArea`, `yearBuilt` |

- Tests use a trimmed real response, never live calls (free tier is limited; each call costs 10 credits).
- **Acceptance:** adding the same link twice leaves one record and makes one API call. A bad link or failed fetch is reported and skipped, and the rest continue.

### FEAT-02 — Investment metrics (deterministic, no AI)
Calculated in Python from the record plus a set of **default assumptions**:

| Assumption | Default (proposed) |
|---|---|
| Down payment | 25% |
| Interest rate | 7.0% |
| Loan term | 30 years |
| Closing costs | 3% of price |
| Maintenance | 8% of rent |
| Vacancy | 5% of rent |
| Property management | 10% of rent |

Outputs per property:
- Monthly mortgage payment (P&I)
- Monthly operating expenses (tax + insurance + HOA + maintenance + vacancy + management)
- **Monthly cash flow** = rent − operating expenses − mortgage
- **Cap rate** = (annual rent − annual operating expenses) / price
- **Cash-on-cash return** = annual cash flow / (down payment + closing costs)

- **Acceptance:** unit tests cover each formula with hand-checked examples. Assumptions live in one config object, ready to become user-editable in R1.1.

### FEAT-03 — AI risk assessment
- For each property, one LLM call takes the record plus the calculated metrics and returns **structured Pydantic output**:
  - `risk_level`: low / medium / high
  - `risks`: list of short strings (e.g. "Rent estimate is 20% above area median", "Built 1952 — check roof/electrical")
  - `summary`: 1–2 sentences
- The AI **never calculates** the financial metrics. It only interprets them.
- Results are stored alongside the property, with the model name and a timestamp. Properties are only re-assessed when their input changes.
- **Acceptance:** an invalid LLM response is retried once, then recorded as "assessment unavailable" without failing the run.

### FEAT-04 — API


### FEAT-05 — CLI view
- `analyzer list [--sort cash_flow] [--positive-only]` prints a table in the terminal.

### FEAT-06 — Web UI: Investment Summary
- Single page, React + TS (Vite).
- Table columns: address, listing price / est. value, est. rent, monthly expenses (hover shows the breakdown), mortgage, **cash flow**, **cap rate**, **CoC return**, risk level, plus an expandable row with the AI risks and summary.
- Sort by any numeric column. Filters: city, "positive cash flow only", min cash flow.
- Clicking the address opens `listing_url` in a new tab.
- An "Assumptions" panel shows the defaults (read-only).
- Tabs for **Recommended** and **User** do *not* exist in the MVP.

### FEAT-07 — Deployment
- Docker Compose for local development (db, api, web).
- Azure Container Apps + ACR + managed Postgres + Key Vault (LLM API key, DB password), provisioned with Terraform. Terraform state is kept in Blob storage.
- GitHub Actions: lint + test on PR. Build, push and deploy on merge to `main`.
- **Acceptance:** a fresh `terraform apply` + pipeline run produces a public URL that shows the table.

## 4. Out of scope for MVP
- Search by city/state/radius
- User accounts, login, password management
- Saved searches, scheduled email reports
- "Recommended" tab, map view
- Editable assumptions

## 5. Non-functional
- No secrets in the repo. Locally they live in `.env`; in the cloud, in Key Vault.
- LLM cost: properties are assessed only when new or changed. Log token usage per run.
- The page loads in under 2 s with the sample dataset.

## 6. Data model (sketch)
- `properties` — typed columns for the fields above + `raw JSONB` + `source`, `created_at`, `updated_at`
- `property_metrics` — property_id, assumptions hash, the calculated metrics
- `property_assessments` — property_id, input hash, risk_level, risks JSONB, summary, model, created_at

## 7. Open questions
1. **[DECIDE] Listing data source for R2.** Zillow has no public listings API, and scraping it breaks their terms. Options: RentCast, ATTOM, Realtor/MLS-based APIs, or user-pasted listings. This choice shapes the R2 search design, and it affects the MVP sample schema too, so that the schema maps onto the real source.
2. **[DECIDE] Rent estimate source.** Comes with the sample data for now. Later from the API, or a simple comps model?
3. **[DECIDE]** Are the default assumptions above right for your target market?
4. **[DECIDE]** What should "Recommended" mean (R2)? Proposal: the top N by a combined score (cash flow + CoC + risk level), ranked by the agent with a one-line reason for each.
5. **[DECIDE]** Is the map view (Map.txt) wanted, and in which release?
6. Is the sample data made up or real? If it's taken from real listings, check the terms for reuse.

## 8. Proposed release plan
| Release | Theme | Features |
|---|---|---|
| **R1.0 MVP** | End-to-end pipeline on user-supplied Zillow links | FEAT-01 … FEAT-07 |
| R1.1 | Interactive assumptions | Editable assumptions panel, recalculated in the browser or via API |
| R2 | Real data | Data-source integration, city/state/radius search, "Recommended" tab, map view |
| R3 | Accounts and reports | Sign-up/login, User tab (email, password, report on/off + frequency), saved searches, scheduled email of agent-picked properties (adds a scheduler + email provider to the stack) |

**Answer to "What will the user do when they want to update the query?"** In R3, each search the user saves is a *saved search* that they own. They edit it from the User tab, and each saved search has its own email schedule.
