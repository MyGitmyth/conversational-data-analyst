# Conversational Data Analyst

![CI](https://github.com/MyGitmyth/conversational-data-analyst/actions/workflows/ci.yml/badge.svg)

Convert natural-language business questions into a constrained semantic query plan, compile parameterized SQL, execute against a read-only database, and return inspectable results. This example uses a fictional completed-order dataset.

```mermaid
flowchart LR
  Q[Question] --> P[Rule or local LLM planner]
  P --> V[Allowlisted plan validation]
  V --> C[Parameterized SQL compiler]
  C --> G[Read-only SQLite + authorizer]
  G --> R[Rows + query provenance + chart metadata]
```

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[api]" httpx
conversational-data-analyst "revenue by region"
conversational-data-analyst "revenue 2026-01-01 to 2026-01-31"
conversational-data-analyst "average order value"
uvicorn data_analyst.api:app --host 127.0.0.1 --port 8000
```

Visit http://127.0.0.1:8000/docs for the API. Sample total revenue is $1,050 from seven completed orders. Revenue excludes cancelled orders and is stored in integer cents. Averages are returned in USD.

## Technical capabilities

- Catalog of four metrics, three grouping dimensions and bounded filters.
- Structured plan validation; user/model text is not executed as SQL.
- Parameterized filter values, SQLite read-only connection, database authorizer and query work budget.
- SQL and parameters shown with result rows and chart metadata.
- Optional local LLM planner: run `conversational-data-analyst --ollama "revenue by region"` after installing Ollama and pulling qwen3:4b. Model output is constrained to a validated plan.

## Evaluation

```bash
python -m unittest discover -s tests -v
python evaluation/run.py
```

The synthetic fixture supplies known answers for seven scalar questions, including revenue, order count, date filtering, units and average order value. The tests also cover grouping, validation, parameter binding, unsupported writes and invalid dates.

## Limitations

The default planner is rule-based, not a general natural-language SQL model. Unsupported or ambiguous wording may still be misinterpreted. The optional live model is not benchmarked. There is no production database, authentication, cross-tenant authorization, conversational memory or rendered chart UI; the API returns chart metadata. See [design notes](docs/design.md).
