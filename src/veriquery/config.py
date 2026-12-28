"""Central configuration, loaded from environment / .env (owner: Manideep).

No secrets live in code. Every limit the safety layers use comes from here, so a
run can be reproduced by recording the Settings snapshot (`settings.public_dict()`).
"""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

try:  # python-dotenv is optional at import time so tests run without it
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:  # pragma: no cover
    pass


def _get(name: str, default: str) -> str:
    return os.environ.get(name, default).strip()


def _float(name: str, default: float) -> float:
    raw = _get(name, str(default))
    try:
        return float(raw)
    except ValueError as e:
        raise ValueError(f"{name} must be a number, got {raw!r}") from e


def _int(name: str, default: int) -> int:
    raw = _get(name, str(default))
    try:
        return int(raw)
    except ValueError as e:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from e


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    llm_model: str
    llm_api_key: str
    llm_price_in_per_mtok: float
    llm_price_out_per_mtok: float
    llm_min_interval_s: float
    chinook_db: Path
    app_state_db: Path
    recordings_dir: Path
    max_rows: int
    query_timeout_s: float
    daily_cost_cap_usd: float

    def public_dict(self) -> dict:
        """Snapshot for logs and reproducibility receipts. Never includes the API key."""
        d = asdict(self)
        d["llm_api_key"] = "set" if self.llm_api_key else "missing"
        return {k: str(v) for k, v in d.items()}


VALID_PROVIDERS = {"openai", "anthropic", "gemini", "recorded", "record"}


def load_settings() -> Settings:
    provider = _get("LLM_PROVIDER", "recorded").lower()
    if provider not in VALID_PROVIDERS:
        raise ValueError(f"LLM_PROVIDER must be one of {sorted(VALID_PROVIDERS)}, got {provider!r}")

    def path(name: str, default: str) -> Path:
        p = Path(_get(name, default))
        return p if p.is_absolute() else ROOT / p

    s = Settings(
        llm_provider=provider,
        llm_model=_get("LLM_MODEL", ""),
        llm_api_key=_get("LLM_API_KEY", ""),
        llm_price_in_per_mtok=_float("LLM_PRICE_IN_PER_MTOK", 0.0),
        llm_price_out_per_mtok=_float("LLM_PRICE_OUT_PER_MTOK", 0.0),
        llm_min_interval_s=_float("LLM_MIN_INTERVAL_S", 0.0),
        chinook_db=path("CHINOOK_DB", "data/chinook.sqlite"),
        app_state_db=path("APP_STATE_DB", "data/app_state.sqlite"),
        recordings_dir=path("RECORDINGS_DIR", "eval/recordings"),
        max_rows=_int("MAX_ROWS", 1000),
        query_timeout_s=_float("QUERY_TIMEOUT_S", 5.0),
        daily_cost_cap_usd=_float("DAILY_COST_CAP_USD", 2.0),
    )
    if s.max_rows <= 0 or s.query_timeout_s <= 0:
        raise ValueError("MAX_ROWS and QUERY_TIMEOUT_S must be positive")
    if provider in {"openai", "anthropic", "gemini", "record"} and not (s.llm_api_key and s.llm_model):
        raise ValueError(f"LLM_PROVIDER={provider} needs LLM_API_KEY and LLM_MODEL in .env")
    return s
