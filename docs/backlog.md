# Feature backlog

Owner: Goutham (maintained by all). Priority: P0 = needed for v0.2 core path, P1 = needed for v1.0, P2 = only if time allows.
Each item becomes a GitHub issue; put the issue number in the last column when it is created.

| ID | Pri | Feature | Owner | Acceptance criteria | Target | Issue |
|---|---|---|---|---|---|---|
| B01 | P0 | Read-only executor | Goutham | Writes fail at engine level; row cap; timeout; NULL kept; tests green | Day 1 ✅ | |
| B02 | P0 | Schema inspector | Manideep | Lists tables, columns, FKs, row counts for any SQLite file | Day 1 ✅ | |
| B03 | P0 | Config + secrets handling | Manideep | All limits from `.env`; key never in logs; invalid values rejected | Day 2 | |
| B04 | P0 | Gold question set (45) | Goutham, Avila | 45 questions, gold SQL runs on Chinook, second-member review recorded | Day 5 | |
| B05 | P0 | LLM provider adapter | Manideep | OpenAI, Anthropic, record and replay modes; tokens, latency, cost per call; cost cap | Day 4 | |
| B06 | P0 | LLM-only baseline | Manideep | One-shot SQL + answer; errors reported, never crash | Day 5 | |
| B07 | P0 | Evaluation runner | Manideep | Execution accuracy vs gold, latency, tokens, cost; JSON output | Day 6 | |
| B08 | P0 | SQL validator | Goutham | Rejects all 20 adversarial inputs; ≥40 unit tests; 0 false rejects on gold SQL | Day 11 | |
| B09 | P0 | Pipeline: LLM → validator → executor | Goutham | Typed errors surfaced to UI; one bounded repair | Day 12 | |
| B10 | P0 | Evidence view + charts | Avila | Shows SQL, result table, row count, truncation flag, auto chart | Day 10 | |
| B11 | P0 | Glossary + clarification | Manideep | ≥5 metrics; ≥80% of ambiguous set clarified; ≤10% unnecessary | Day 15 | |
| B12 | P0 | Numeric verifier | Manideep | 0 unsupported numbers shown as verified; ≥95% recall on injected errors | Day 17 | |
| B13 | P0 | Auth + roles | Goutham | Admin/analyst; every endpoint checks role; tests | Day 20 | |
| B14 | P0 | Multi-turn context | Manideep | ≥3 follow-ups incl. period change, regroup, reset; ≥80% correct turns | Day 20 | |
| B15 | P0 | Saved reports | Goutham, Avila | Save, reopen, rename, rerun, export with SQL/source/definitions/timestamp; owner-only | Day 22 | |
| B16 | P1 | Second database + onboarding wizard | Goutham, Manideep, Avila | Synthetic DB; ≥90% true joins discovered; admin approves | Day 25 | |
| B17 | P1 | Reproducibility receipts | Goutham | Rerun reproduces the same result hash | Day 26 | |
| B18 | P1 | Correction / flag workflow | Goutham, Avila | Analyst flags; admin reviews and records correction | Day 27 | |
| B19 | P1 | Operations dashboard | Avila | Outcomes, rejected SQL, p50/p95 latency, tokens, cost | Day 27 | |
| B20 | P1 | Held-out evaluation + ablations | Manideep | Baseline vs full on frozen split, 3 repeats, McNemar + bootstrap CI | Day 30 | |
| B21 | P1 | Usability study | Avila | 3 external testers; issues logged; ≥1 change shipped | Day 32 | |
| B22 | P2 | Answer cache | Manideep | Keyed by DB hash + normalized SQL + glossary version | Day 26 | |
| B23 | P2 | Docker startup | Goutham | `docker compose up` starts API + UI | Day 23 | |
