# AI-Data-Detective-Veriquery

**VeriQuery — a conversational business analyst where every number has a receipt.**

Ask questions about sales and customers in plain English. The LLM drafts SQL; the database and Python compute every number; the app shows the SQL, the evidence table and a verified explanation.

**Team GenAI_DSC90_08:** Goutham Kumar Bairoju · Manideep Galipelli · Avila Kumar Rajaboina

## Status

| Milestone | Scope | Status |
|---|---|---|
| v0.1 | Feasibility, read-only executor, gold set, LLM-only baseline | in progress (Day 5 of 8) |
| v0.2 | Integrated end-to-end workflow | — |
| v1.0 | Tested product and final evidence | — |

Done so far: read-only executor, schema inspector, config, LLM provider adapter (OpenAI / Anthropic / record / replay), LLM-only baseline, 45 gold questions, Streamlit schema browser, security threat model, backlog.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # add your API key and model; never commit .env
python scripts/download_chinook.py
python -m pytest -q
```

Run the app:

```bash
streamlit run src/veriquery/ui/app.py
```

Ask the baseline one question from the terminal (needs `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` in `.env`):

```bash
PYTHONPATH=src python -m veriquery.llm.baseline "Which 5 genres generated the most revenue?"
```

Tests never call a paid API: they use a scripted fake model or `LLM_PROVIDER=recorded`.

## Layout

```
src/veriquery/
  config.py    settings from .env                     (Manideep)
  db/          read-only executor, schema inspection   (Goutham / Manideep)
  validator/   sqlglot SQL allowlist                    (Goutham, Week 2)
  llm/         provider adapter, baseline, verifier     (Manideep)
  api/         FastAPI backend, auth, roles             (Goutham, Week 3)
  ui/          Streamlit app                            (Avila)
tests/         pytest suites (no API key needed)
eval/gold/     45 gold questions with reviewed SQL
docs/          proposal, architecture, security, backlog, data profile, licence review
```

## Documentation

- [Proposal](docs/proposal.md) · [Architecture](docs/architecture.md) · [Security threat model](docs/security.md)
- [Backlog](docs/backlog.md) · [Chinook profile](docs/chinook_profile.md) · [Licence review](docs/licence_review.md)
- [Progress log](PROGRESS.md)

## Licence and data

Chinook sample database: MIT licence, fictional customers and sales (https://github.com/lerocha/chinook-database). Database files are downloaded by script and never committed.
