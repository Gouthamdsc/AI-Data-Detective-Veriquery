"""LLM-only text-to-SQL baseline (owner: Manideep).

This is the system VeriQuery must beat. It deliberately has NO glossary, NO
validator, NO repair and NO numeric verifier:

  1. one call: schema + question -> SQL
  2. run the SQL (still on the read-only executor, so the baseline cannot damage data)
  3. one call: question + raw rows -> natural-language answer written by the LLM

Usage:
  python -m veriquery.llm.baseline "Which 5 genres generated the most revenue?"
"""
from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass, field

from veriquery.db.executor import ExecutorError, QueryResult, ReadOnlyExecutor
from veriquery.db.schema import inspect_schema, schema_to_prompt
from veriquery.llm.provider import BaseProvider, LLMError

PROMPT_VERSION = "baseline-v1"

SQL_SYSTEM = (
    "You are a text-to-SQL assistant for a SQLite database. "
    "Return exactly one SQLite SELECT query that answers the question, "
    "inside a ```sql code block, and nothing else."
)

ANSWER_SYSTEM = (
    "You are a business analyst. Answer the question in 1-3 sentences "
    "using only the query result provided."
)

_SQL_BLOCK = re.compile(r"```(?:sql)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)


def extract_sql(text: str) -> str:
    """Pull the SQL out of a model reply. Raises LLMError if none is found."""
    m = _SQL_BLOCK.search(text)
    sql = (m.group(1) if m else text).strip().rstrip(";").strip()
    if not re.match(r"^(select|with)\b", sql, re.IGNORECASE):
        raise LLMError("Model reply did not contain a SELECT query")
    return sql


def rows_to_text(result: QueryResult, limit: int = 50) -> str:
    lines = [" | ".join(result.columns)]
    for r in result.rows[:limit]:
        lines.append(" | ".join("NULL" if v is None else str(v) for v in r))
    if len(result.rows) > limit or result.truncated:
        lines.append(f"... ({len(result.rows)} rows shown of more)")
    return "\n".join(lines)


@dataclass
class BaselineRun:
    question: str
    sql: str | None = None
    result: QueryResult | None = None
    answer: str | None = None
    error: str | None = None
    error_kind: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0     # wall-clock, including free-tier pacing waits
    model_ms: float = 0.0       # time spent inside model calls only
    wait_ms: float = 0.0        # deliberate pacing / retry waits
    prompt_version: str = PROMPT_VERSION
    calls: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.error is None


class Baseline:
    def __init__(self, provider: BaseProvider, executor: ReadOnlyExecutor):
        self.provider = provider
        self.executor = executor
        self.schema_text = schema_to_prompt(inspect_schema(executor.db_path))

    def _track(self, run: BaselineRun, resp) -> None:
        run.input_tokens += resp.input_tokens
        run.output_tokens += resp.output_tokens
        run.cost_usd += resp.cost_usd
        run.model_ms += resp.latency_ms
        run.wait_ms += resp.wait_ms
        run.calls.append(resp.latency_ms)

    def ask(self, question: str, answer: bool = True) -> BaselineRun:
        """answer=False skips the second model call (the prose answer). Execution
        accuracy only grades the SQL, so evaluations can halve their API requests."""
        run = BaselineRun(question)
        t0 = time.perf_counter()
        try:
            resp = self.provider.complete(
                SQL_SYSTEM, f"Database schema:\n{self.schema_text}\n\nQuestion: {question}")
            self._track(run, resp)
            run.sql = extract_sql(resp.text)
            run.result = self.executor.execute(run.sql)
            if not answer:
                run.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
                return run
            resp = self.provider.complete(
                ANSWER_SYSTEM,
                f"Question: {question}\n\nSQL:\n{run.sql}\n\nResult:\n{rows_to_text(run.result)}")
            self._track(run, resp)
            run.answer = resp.text.strip()
        except (LLMError, ExecutorError) as e:
            run.error = f"{type(e).__name__}: {e}"
            run.error_kind = type(e).__name__
        run.latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        return run


def main(argv: list[str]) -> int:
    from veriquery.config import load_settings
    from veriquery.llm.provider import make_provider

    if len(argv) < 2:
        print('Usage: python -m veriquery.llm.baseline "your question"')
        return 2
    s = load_settings()
    b = Baseline(make_provider(s), ReadOnlyExecutor(s.chinook_db, s.max_rows, s.query_timeout_s))
    run = b.ask(" ".join(argv[1:]))
    print("SQL:\n", run.sql)
    if run.result:
        print("\nResult:\n" + rows_to_text(run.result, 20))
    print("\nAnswer:", run.answer)
    print(f"\nerror={run.error} tokens={run.input_tokens}+{run.output_tokens} "
          f"cost=${run.cost_usd:.4f} model={run.model_ms:.0f}ms "
          f"(+{run.wait_ms:.0f}ms free-tier waits) total={run.latency_ms:.0f}ms")
    return 0 if run.ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
