"""Evaluation runner (owner: Manideep).

Runs a system on gold questions and scores execution accuracy against the gold SQL.

    PYTHONPATH=src python -m veriquery.evaluation.run --split dev --repeats 1
    PYTHONPATH=src python -m veriquery.evaluation.run --split dev --resume     # continue after a stop
    PYTHONPATH=src python -m veriquery.evaluation.run --split heldout --final  # ONLY for the final report

Built for the Gemini free tier:
  * every answer is appended to a .jsonl file immediately, so nothing is lost;
  * if the API stays overloaded or the daily quota/cost cap is hit, the run stops
    cleanly, and `--resume` continues from the first unanswered question;
  * latency is reported as model time only (free-tier pacing waits are listed apart).

The held-out split is frozen: it can only be run with --final, so prompts are never
tuned on it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from veriquery.db.executor import ReadOnlyExecutor
from veriquery.evaluation.compare import fingerprint, relaxed_match, strict_match
from veriquery.evaluation.gold import ROOT, load_gold, load_split, select

STOP_KINDS = {"RateLimited", "CostCapExceeded"}  # quota / overload: stop and resume later


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, timeout=5).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _file_hash(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16] if Path(p).exists() else "missing"


def done_keys(out: Path) -> set[tuple[str, int]]:
    if not out.exists():
        return set()
    keys = set()
    for line in out.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            keys.add((r["id"], r["repeat"]))
    return keys


def score_one(system, gold_exec: ReadOnlyExecutor, q: dict, repeat: int, split_name: str,
              sql_only: bool = False) -> dict:
    gold = gold_exec.execute(q["gold_sql"])
    t0 = time.perf_counter()
    run = system.ask(q["question"], answer=not sql_only)
    wall_ms = round((time.perf_counter() - t0) * 1000, 1)
    om = bool(q.get("order_matters", False))
    rec = {
        "id": q["id"], "category": q["category"], "split": split_name, "repeat": repeat,
        "question": q["question"], "gold_sql": q["gold_sql"].strip(), "pred_sql": run.sql,
        "answer": run.answer, "sql_only": sql_only, "error": run.error, "error_kind": run.error_kind,
        "gold_hash": fingerprint(gold.columns, gold.rows, om), "gold_row_count": len(gold.rows),
        "pred_hash": None, "pred_row_count": None, "pred_preview": None,
        "strict": False, "relaxed": False,
        "input_tokens": run.input_tokens, "output_tokens": run.output_tokens,
        "cost_usd": round(run.cost_usd, 6), "model_ms": round(run.model_ms, 1),
        "wait_ms": round(run.wait_ms, 1), "wall_ms": wall_ms,
    }
    if run.result is not None:
        rows = run.result.rows
        rec.update(pred_hash=fingerprint(run.result.columns, rows, om), pred_row_count=len(rows),
                   pred_preview=[list(r) for r in rows[:5]],
                   strict=strict_match(gold.rows, rows, om) and not run.result.truncated,
                   relaxed=relaxed_match(gold.rows, rows, om) and not run.result.truncated)
    return rec


def run_eval(system, gold_exec: ReadOnlyExecutor, questions: list[dict], split_name: str,
             repeats: int, out: Path, log=print, sql_only: bool = False) -> dict:
    """Run and append records to `out`. Returns {'written', 'skipped', 'stopped'}."""
    out.parent.mkdir(parents=True, exist_ok=True)
    already = done_keys(out)
    written = skipped = 0
    with out.open("a") as f:
        for repeat in range(1, repeats + 1):
            for i, q in enumerate(questions, 1):
                if (q["id"], repeat) in already:
                    skipped += 1
                    continue
                rec = score_one(system, gold_exec, q, repeat, split_name, sql_only)
                if rec["error_kind"] in STOP_KINDS:
                    log(f"\nStopped at {q['id']} (repeat {repeat}): {rec['error']}\n"
                        f"Nothing was recorded for it. Run again later with --resume.")
                    return {"written": written, "skipped": skipped, "stopped": True}
                f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
                f.flush()
                written += 1
                mark = "PASS" if rec["relaxed"] else ("ERROR" if rec["error"] else "FAIL")
                log(f"[r{repeat} {i:>2}/{len(questions)}] {q['id']} {mark:5s} "
                    f"model {rec['model_ms'] / 1000:5.1f}s  {q['question'][:60]}")
    return {"written": written, "skipped": skipped, "stopped": False}


def main(argv=None) -> int:
    from veriquery.config import load_settings
    from veriquery.llm.baseline import PROMPT_VERSION, Baseline
    from veriquery.llm.provider import make_provider

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", default="baseline", choices=["baseline"])
    ap.add_argument("--split", default="dev", choices=["dev", "heldout", "all"])
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions (smoke test)")
    ap.add_argument("--out", default="", help="results .jsonl (default eval/results/<system>_<split>.jsonl)")
    ap.add_argument("--resume", action="store_true", help="continue an existing results file")
    ap.add_argument("--final", action="store_true", help="required to run the frozen held-out split")
    ap.add_argument("--sql-only", action="store_true",
                    help="skip the prose-answer call (halves API requests; accuracy grades SQL only)")
    ap.add_argument("--ids", default="", help="comma-separated gold ids to run, e.g. G01,G02")
    a = ap.parse_args(argv)

    if a.split in ("heldout", "all") and not a.final:
        print("The held-out split is frozen until the final evaluation. "
              "Use --split dev while developing, or add --final for the final report.")
        return 2

    s = load_settings()
    if s.llm_provider == "recorded" and not (s.recordings_dir.exists() and any(s.recordings_dir.iterdir())):
        print("LLM_PROVIDER=recorded but there are no recordings yet. "
              "Set LLM_PROVIDER=record (with LLM_RECORD_BACKEND=gemini) for the first run.")
        return 2
    questions = select(load_gold(), load_split(), a.split)
    if a.ids:
        wanted = {x.strip().upper() for x in a.ids.split(",") if x.strip()}
        questions = [q for q in questions if q["id"] in wanted]
    if a.limit:
        questions = questions[: a.limit]

    out = Path(a.out) if a.out else ROOT / "eval" / "results" / f"{a.system}_{a.split}.jsonl"
    if out.exists() and not a.resume:
        print(f"{out} already exists. Use --resume to continue it, or --out for a new file.")
        return 2

    meta_file = out.with_suffix(".meta.json")
    meta = {
        "system": a.system, "split": a.split, "repeats": a.repeats, "questions": len(questions),
        "model": s.llm_model, "provider": s.llm_provider, "prompt_version": PROMPT_VERSION,
        "sql_only": a.sql_only, "git_commit": _git_commit(), "chinook_sha256_16": _file_hash(s.chinook_db),
        "started_at": dt.datetime.now().isoformat(timespec="seconds"),
        "settings": s.public_dict(),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    # Keep a history of every run segment (first run + each --resume) for reproducibility.
    history = json.loads(meta_file.read_text()).get("segments", []) if meta_file.exists() else []
    meta["segments"] = history + [{k: meta[k] for k in ("started_at", "git_commit", "sql_only", "model")}]
    meta_file.write_text(json.dumps(meta, indent=2))
    print(f"Running {a.system} on {len(questions)} {a.split} questions x {a.repeats} "
          f"with {s.llm_model or s.llm_provider} -> {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")

    exec_ = ReadOnlyExecutor(s.chinook_db, s.max_rows, s.query_timeout_s)
    system = Baseline(make_provider(s), exec_)
    res = run_eval(system, exec_, questions, a.split, a.repeats, out, sql_only=a.sql_only)
    print(f"\nwritten {res['written']}, already done {res['skipped']}"
          + (" - STOPPED early, resume later" if res["stopped"] else " - complete"))
    print(f"Make the report:  PYTHONPATH=src python -m veriquery.evaluation.report {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    return 1 if res["stopped"] else 0


if __name__ == "__main__":
    sys.exit(main())
