# PROGRESS — VeriQuery (GenAI_DSC90_08)

Update at least weekly. One entry per week; never rewrite old entries.
Format: what was done · who · experiments/results · design changes · obstacles/fixes · links to commits/issues.

---

## Week 0 — 10 Dec 2026 to 27 Dec 2026 (Days 1–3)

**Completed**
- Repository scaffold: folder layout, CI workflow, `.env.example`, Makefile, requirements — *Manideep*
- Schema inspector (tables, columns, foreign keys, row counts) and Chinook download script — *Manideep*
- Config module: all limits from `.env`, API key masked in logs, invalid values rejected — *Manideep*
- Read-only SQLite executor (`mode=ro` + `query_only`, row cap, timeout, NULL preservation) with 12 tests — *Goutham*
- Security threat model `docs/security.md` (15 threats, 6 layers, test for each) — *Goutham*
- Prioritised backlog with acceptance criteria `docs/backlog.md` — *Goutham*
- Licence review (Chinook: MIT, fictional customers) and architecture diagram — *Avila*
- Streamlit schema browser (`src/veriquery/ui/app.py`) — *Avila*
- Proposal committed in `docs/` — *Goutham*

**Chinook file:** release v1.4.5, `sha256` prefix `bdf635be69850bd3`, invoices 2009-01-01 to 2013-12-22.

**Design changes**
- Team agreed to push directly to `main` (instead of branch + pull request) to keep the history simple; every member runs `make test` before pushing and pulls with `--rebase` first.
- `.env.example` comments moved to their own lines: python-dotenv read `KEY=   # comment` as the value of KEY.

**Obstacles / fixes**
- PR #1 (scaffold) was merged and then reverted by mistake through GitHub's Revert button; restored by reverting the revert.
- A README paste in the terminal got stuck in a `heredoc>` prompt; fixed by appending from the starter file with `sed` instead.

**Links**
- Commits: see `git log --since=2026-12-10`
- Issues: 

**Model for all experiments:** gemini-3.7-flash (Gemini API, free tier), chosen 28 Dec 2026. First successful baseline answer: "How many customers do we have?" -> SELECT count(*) FROM Customer -> 59 (correct), 713+257 tokens. gemini-3.8-flash returned repeated HTTP 503 (overloaded) that evening and gemini-2.5-flash returned 404; added retries for 429/503/timeouts.
