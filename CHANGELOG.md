# Changelog

All notable changes to VeriQuery. Format: newest release first; each entry says what changed and who led it.

## v0.1 — Feasibility and baseline

**Goal:** prove the idea is feasible, measure an LLM-only baseline, and lock the evaluation set before any tuning.

### Added
- **Read-only executor** (`src/veriquery/db/executor.py`): SQLite opened with `mode=ro` + `PRAGMA query_only`, row cap, wall-clock timeout, NULLs preserved, result hashing — *Goutham*
- **Schema inspector** and Chinook download script with file hash — *Manideep*
- **Config** from `.env`; API key never written to logs — *Manideep*
- **LLM provider adapter** for Gemini, OpenAI and Anthropic, plus record/replay mode for free, reproducible test runs; free-tier pacing, retries for HTTP 429/503 and timeouts, spending cap — *Manideep*
- **LLM-only text-to-SQL baseline** (one call writes SQL, one writes the answer; no validation or verification) — *Manideep*
- **45 gold questions** with gold SQL, each reviewed by a second member; expected answers fingerprinted in `eval/gold/expected.json` — *Goutham (G01–G30), Avila (G31–G45)*
- **Frozen dev / held-out split**: 36 dev, 9 held-out (20%, every category represented, seed 2026) — *Avila*
- **Evaluation runner and report**: strict and relaxed execution accuracy, model latency p50/p95 (free-tier waits excluded), tokens, cost, every failure listed; resumable after quota stops; held-out split runnable only with `--final` — *Manideep*
- **Streamlit app**: Ask (baseline), Gold questions browser, Schema browser — *Avila*
- **Docs**: proposal, architecture, security threat model, backlog, Chinook data profile, licence review — *all*

### Baseline result
See `docs/eval/baseline_v0.1.md` (dev split, `gemini-3.7-flash`, free tier).

### Known limitations
- No SQL validator yet: the baseline's SQL runs unchecked (still on the read-only connection, so it cannot change data). Validator arrives in Week 2.
- Answers are not verified against the evidence; numbers in the baseline's explanation can be wrong.
- One run on the free tier; repeated runs (×3) come with the full-system comparison.

### Reproduce
```bash
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python scripts/download_chinook.py
python -m pytest -q
PYTHONPATH=src python -m veriquery.evaluation.report eval/results/baseline_dev.jsonl
```
Replaying the recorded model replies needs no API key: set `LLM_PROVIDER=recorded` and `LLM_MODEL=gemini-3.7-flash` in `.env`.
