"""Turn an evaluation .jsonl into a Markdown report (owner: Manideep).

    PYTHONPATH=src python -m veriquery.evaluation.report eval/results/baseline_dev.jsonl
    PYTHONPATH=src python -m veriquery.evaluation.report eval/results/baseline_dev.jsonl --out docs/eval/baseline_v0.1.md

Every failure is listed - the course asks for all failures, not a showcase.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path


def load(path: Path) -> tuple[list[dict], dict]:
    recs = [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
    meta_p = Path(path).with_suffix(".meta.json")
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    return recs, meta


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.1f}%" if d else "—"


def percentile(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def summarize(recs: list[dict]) -> dict:
    by_rep = defaultdict(list)
    for r in recs:
        by_rep[r["repeat"]].append(r)
    reps = {k: {"n": len(v), "strict": sum(r["strict"] for r in v),
                "relaxed": sum(r["relaxed"] for r in v),
                "errors": sum(bool(r["error"]) for r in v)} for k, v in sorted(by_rep.items())}
    relaxed_rates = [v["relaxed"] / v["n"] for v in reps.values() if v["n"]]
    model_s = [r["model_ms"] / 1000 for r in recs if not r["error"]]
    correct = sum(r["relaxed"] for r in recs)
    cost = sum(r["cost_usd"] for r in recs)
    return {
        "records": len(recs), "repeats": reps,
        "relaxed_mean": statistics.mean(relaxed_rates) if relaxed_rates else 0.0,
        "relaxed_min": min(relaxed_rates) if relaxed_rates else 0.0,
        "relaxed_max": max(relaxed_rates) if relaxed_rates else 0.0,
        "p50_s": percentile(model_s, 0.5), "p95_s": percentile(model_s, 0.95),
        "tokens_in": sum(r["input_tokens"] for r in recs),
        "tokens_out": sum(r["output_tokens"] for r in recs),
        "wait_s": sum(r["wait_ms"] for r in recs) / 1000,
        "cost": cost, "cost_per_correct": cost / correct if correct else None,
        "error_kinds": Counter(r["error_kind"] for r in recs if r["error_kind"]),
    }


def failure_reason(r: dict) -> str:
    if r["error"]:
        return r["error"].split("\n")[0][:120]
    if r["strict"] is False and r["relaxed"] is False:
        if r["pred_row_count"] != r["gold_row_count"]:
            return f"wrong number of rows ({r['pred_row_count']} vs gold {r['gold_row_count']})"
        return "same number of rows, different values"
    return ""


def render(recs: list[dict], meta: dict, title: str) -> str:
    s = summarize(recs)
    L = [f"# {title}", ""]
    if meta:
        L += [f"- **Model:** {meta.get('model') or '—'} via `{meta.get('provider')}` · prompt `{meta.get('prompt_version')}`",
              f"- **Split:** {meta.get('split')} ({meta.get('questions')} questions) × {meta.get('repeats')} repeat(s)",
              f"- **Run segments:** {len(meta.get('segments', [])) or 1}"
              + (" · prose answers skipped for some/all questions (`--sql-only`); accuracy grades SQL only"
                 if any(r.get('sql_only') for r in recs) else ""),
              f"- **Code:** commit `{meta.get('git_commit')}` · Chinook sha256 `{meta.get('chinook_sha256_16')}` · started {meta.get('started_at')}",
              ""]
    L += ["## Headline", "",
          f"Execution accuracy (relaxed): **{100 * s['relaxed_mean']:.1f}%**"
          + (f" (range {100 * s['relaxed_min']:.1f}–{100 * s['relaxed_max']:.1f}% over {len(s['repeats'])} repeats)"
             if len(s["repeats"]) > 1 else ""), "",
          "| Repeat | Questions | Strict | Relaxed | Errors |", "|---|---|---|---|---|"]
    for k, v in s["repeats"].items():
        L.append(f"| {k} | {v['n']} | {v['strict']} ({pct(v['strict'], v['n'])}) | "
                 f"{v['relaxed']} ({pct(v['relaxed'], v['n'])}) | {v['errors']} |")
    L += ["", "*Strict* = same columns in the same order. *Relaxed* = every gold column is found among the "
          "predicted columns with identical values (extra columns and different names allowed).", ""]

    cats = defaultdict(lambda: [0, 0])
    for r in recs:
        cats[r["category"]][0] += r["relaxed"]
        cats[r["category"]][1] += 1
    L += ["## By category", "", "| Category | Correct (relaxed) |", "|---|---|"]
    for c, (ok, n) in sorted(cats.items()):
        L.append(f"| {c} | {ok}/{n} ({pct(ok, n)}) |")

    L += ["", "## Latency, tokens and cost", "",
          f"- Model latency per question: p50 **{s['p50_s']:.1f}s**, p95 **{s['p95_s']:.1f}s** "
          f"(free-tier pacing waits excluded; they added {s['wait_s'] / 60:.1f} min in total)",
          f"- Tokens: {s['tokens_in']:,} in + {s['tokens_out']:,} out "
          f"({(s['tokens_in'] + s['tokens_out']) / max(len(recs), 1):,.0f} per question)",
          f"- Estimated cost: ${s['cost']:.4f}"
          + (f" (${s['cost_per_correct']:.4f} per correct answer)" if s["cost_per_correct"] else "")
          + (" — free tier, prices set to 0" if s["cost"] == 0 else ""), ""]
    if s["error_kinds"]:
        L += ["Errors by type: " + ", ".join(f"{k} × {v}" for k, v in s["error_kinds"].most_common()), ""]

    fails = [r for r in recs if not r["relaxed"]]
    L += [f"## All failures ({len(fails)})", ""]
    if not fails:
        L.append("None.")
    for r in sorted(fails, key=lambda r: (r["id"], r["repeat"])):
        L += [f"### {r['id']} (repeat {r['repeat']}, {r['category']}) — {failure_reason(r)}", "",
              f"**Q:** {r['question']}", "",
              "Predicted SQL:", "```sql", (r["pred_sql"] or "(none)").strip(), "```",
              "Gold SQL:", "```sql", r["gold_sql"].strip(), "```", ""]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", help="eval/results/<name>.jsonl")
    ap.add_argument("--out", default="", help="write Markdown here instead of printing")
    ap.add_argument("--title", default="Evaluation report")
    a = ap.parse_args(argv)
    recs, meta = load(Path(a.results))
    if not recs:
        print("No records in", a.results)
        return 1
    md = render(recs, meta, a.title)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md)
        print("Wrote", a.out)
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
