"""VeriQuery Streamlit app (owner: Avila).

Day 3: schema browser - lists the tables, columns, row counts and joins of the
connected database, so analysts can see what they can ask about.
Day 5+: "Ask" tab runs the LLM-only baseline and shows SQL + evidence table.
Day 7: "Gold questions" tab browses the gold set with each gold answer and, once an
evaluation has been run, what the baseline answered and whether it matched.

Run:  streamlit run src/veriquery/ui/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # make `veriquery` importable

import pandas as pd
import streamlit as st

from veriquery.config import load_settings
from veriquery.db.executor import ExecutorError, ReadOnlyExecutor
from veriquery.db.schema import inspect_schema

st.set_page_config(page_title="VeriQuery", page_icon="🔎", layout="wide")


@st.cache_resource
def get_settings():
    return load_settings()


@st.cache_data
def get_schema(db_path: str):
    return inspect_schema(db_path)


def schema_tab(db_path: Path) -> None:
    tables = get_schema(str(db_path))
    st.caption(f"{len(tables)} tables in `{db_path.name}`")
    overview = pd.DataFrame(
        [{"table": t.name, "rows": t.row_count, "columns": len(t.columns),
          "links to": ", ".join(sorted({fk.ref_table for fk in t.foreign_keys})) or "—"}
         for t in tables.values()])
    st.dataframe(overview, hide_index=True, use_container_width=True)

    name = st.selectbox("Inspect a table", list(tables))
    t = tables[name]
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"**Columns of {name}**")
        st.dataframe(pd.DataFrame([{"column": c.name, "type": c.type, "primary key": c.pk,
                                    "required": c.notnull} for c in t.columns]),
                     hide_index=True, use_container_width=True)
    with right:
        st.markdown("**Joins**")
        if t.foreign_keys:
            for fk in t.foreign_keys:
                st.write(f"`{name}.{fk.column}` → `{fk.ref_table}.{fk.ref_column}`")
        else:
            st.write("No declared foreign keys.")
        preview = ReadOnlyExecutor(db_path, max_rows=5).execute(f'SELECT * FROM "{name}" LIMIT 5')
        st.markdown("**Sample rows**")
        st.dataframe(pd.DataFrame(preview.rows, columns=preview.columns), hide_index=True)


def ask_tab(settings, db_path: Path) -> None:
    st.info("Baseline mode: one LLM call writes SQL, a second writes the answer. "
            "No validation or number checking yet - this is what VeriQuery will improve on.")
    question = st.text_input("Ask a question about the data",
                             placeholder="Which 5 genres generated the most revenue?")
    if not st.button("Ask", type="primary") or not question.strip():
        return
    try:
        from veriquery.llm.baseline import Baseline
        from veriquery.llm.provider import make_provider
    except ImportError:
        st.warning("The baseline module is not in this version yet.")
        return
    executor = ReadOnlyExecutor(db_path, settings.max_rows, settings.query_timeout_s)
    with st.spinner("Asking the model..."):
        run = Baseline(make_provider(settings), executor).ask(question)
    if run.error:
        st.error(f"Could not answer: {run.error}")
    if run.sql:
        st.markdown("**SQL that was executed**")
        st.code(run.sql, language="sql")
    if run.result is not None:
        st.markdown(f"**Evidence** - {len(run.result.rows)} rows"
                    + (" (truncated)" if run.result.truncated else ""))
        df = pd.DataFrame(run.result.rows, columns=run.result.columns)
        st.dataframe(df.fillna("missing"), hide_index=True, use_container_width=True)
    if run.answer:
        st.markdown("**Answer (unverified)**")
        st.write(run.answer)
    st.caption(f"tokens {run.input_tokens}+{run.output_tokens} · "
               f"est. cost ${run.cost_usd:.4f} · {run.latency_ms:.0f} ms")


def gold_tab(db_path: Path) -> None:
    import json

    from veriquery.evaluation.gold import ROOT, load_gold, load_split

    try:
        questions = load_gold()
    except Exception as e:  # malformed YAML should not break the whole app
        st.error(f"Could not load the gold questions: {e}")
        return
    try:
        split = load_split()
        heldout = set(split["heldout"])
    except FileNotFoundError:
        heldout = set()
    results = {}
    res_file = ROOT / "eval" / "results" / "baseline_dev.jsonl"
    if res_file.exists():
        for line in res_file.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                results.setdefault(r["id"], r)  # first repeat

    cats = sorted({q["category"] for q in questions})
    c1, c2 = st.columns([1, 3])
    with c1:
        cat = st.selectbox("Category", ["all"] + cats)
    shown = [q for q in questions if cat == "all" or q["category"] == cat]
    overview = pd.DataFrame([{
        "id": q["id"], "category": q["category"],
        "split": "held-out 🔒" if q["id"] in heldout else "dev",
        "baseline": ("✅" if results[q["id"]]["relaxed"] else "❌") if q["id"] in results else "—",
        "reviewed by": q.get("reviewer") or "—", "question": q["question"]} for q in shown])
    st.dataframe(overview, hide_index=True, use_container_width=True)
    st.caption(f"{len(questions)} gold questions · {len(heldout)} held out (never used for tuning) · "
               + (f"baseline results from `{res_file.name}`" if results else "no evaluation run yet"))

    qid = st.selectbox("Open a question", [q["id"] for q in shown])
    q = next(x for x in questions if x["id"] == qid)
    st.markdown(f"**{q['id']} - {q['question']}**")
    if q.get("notes"):
        st.info(q["notes"])
    if q.get("formula"):
        st.markdown(f"Formula: `{q['formula']}`")
    left, right = st.columns(2)
    with left:
        st.markdown("**Gold SQL**")
        st.code(q["gold_sql"].strip(), language="sql")
        gold = ReadOnlyExecutor(db_path).execute(q["gold_sql"])
        st.dataframe(pd.DataFrame(gold.rows, columns=gold.columns).fillna("missing"),
                     hide_index=True, use_container_width=True)
    with right:
        r = results.get(qid)
        if qid in heldout:
            st.markdown("**Baseline**")
            st.write("Held-out question - only evaluated in the final run.")
        elif r is None:
            st.markdown("**Baseline**")
            st.write("Not evaluated yet.")
        else:
            verdict = "✅ matched" if r["relaxed"] else ("⚠️ error" if r["error"] else "❌ different result")
            st.markdown(f"**Baseline - {verdict}**")
            st.code(r["pred_sql"] or "(no SQL)", language="sql")
            if r["error"]:
                st.error(r["error"])
            elif r["pred_preview"] is not None:
                st.caption(f"{r['pred_row_count']} rows (first 5):")
                st.dataframe(pd.DataFrame(r["pred_preview"]), hide_index=True)
            if r.get("answer"):
                st.markdown(f"Answer: {r['answer']}")


def main() -> None:
    st.title("🔎 VeriQuery")
    st.caption("AI Data Detective - every number has a receipt.")
    try:
        settings = get_settings()
    except ValueError as e:
        st.error(f"Configuration problem: {e}. Check your .env file.")
        return
    db_path = settings.chinook_db
    if not db_path.exists():
        st.error(f"Database not found at `{db_path}`. Run `make data` first.")
        return
    tab_ask, tab_gold, tab_schema = st.tabs(["Ask", "Gold questions", "Schema"])
    with tab_schema:
        try:
            schema_tab(db_path)
        except ExecutorError as e:
            st.error(f"Could not read the database: {e}")
    with tab_ask:
        ask_tab(settings, db_path)
    with tab_gold:
        gold_tab(db_path)


main()
