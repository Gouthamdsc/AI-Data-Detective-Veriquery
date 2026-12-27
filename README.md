# AI-Data-Detective-Veriquery

**Team GenAI_DSC90_08:** Goutham Kumar Bairoju · Manideep Galipelli · Avila Kumar Rajaboina

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
make install          # or: pip install -r requirements.txt
cp .env.example .env  # add your API key; never commit .env
make data             # downloads Chinook into data/ (not committed)
make test
```

## Layout

```
src/veriquery/
  db/          read-only executor, schema inspection          (Goutham / Manideep)
  validator/   sqlglot AST allowlist                          (Goutham)
  llm/         provider adapter, SQL planning, verifier       (Manideep)
  api/         FastAPI backend, auth, roles                   (Goutham)
  ui/          Streamlit app                                  (Avila)
tests/         pytest suites (no API key needed)
eval/          gold questions, baseline + full-system runs
docs/          proposal, architecture, evaluation report
```

