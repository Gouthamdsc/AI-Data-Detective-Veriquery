"""LLM provider adapter (owner: Manideep).

One interface for every model call: `provider.complete(system, user) -> LLMResponse`.

Modes (LLM_PROVIDER in .env):
  openai     call the OpenAI Chat Completions API
  anthropic  call the Anthropic Messages API
  record     call the real API (LLM_RECORD_BACKEND=openai|anthropic) AND save each response
  recorded   replay saved responses only; never touches the network (used by CI and tests)

Every call reports tokens, latency and estimated cost, and a running spend total is
checked against DAILY_COST_CAP_USD before each paid call.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path


class LLMError(Exception):
    """Recoverable model failure (network, HTTP error, malformed reply, missing recording)."""


class CostCapExceeded(LLMError):
    pass


@dataclass
class LLMResponse:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float
    cached: bool = False


def request_key(model: str, system: str, user: str, temperature: float) -> str:
    payload = json.dumps([model, system, user, temperature], ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()[:24]


class BaseProvider:
    def __init__(self, model: str, price_in: float = 0.0, price_out: float = 0.0,
                 cost_cap_usd: float = float("inf")):
        self.model = model
        self.price_in = price_in
        self.price_out = price_out
        self.cost_cap_usd = cost_cap_usd
        self.spent_usd = 0.0
        self.calls = 0

    def _cost(self, tin: int, tout: int) -> float:
        return (tin * self.price_in + tout * self.price_out) / 1_000_000

    def complete(self, system: str, user: str, temperature: float = 0.0,
                 max_tokens: int = 1024) -> LLMResponse:
        if self.spent_usd >= self.cost_cap_usd:
            raise CostCapExceeded(
                f"Spending cap of ${self.cost_cap_usd:.2f} reached; no further model calls today.")
        t0 = time.perf_counter()
        text, tin, tout = self._call(system, user, temperature, max_tokens)
        if not isinstance(text, str) or not text.strip():
            raise LLMError("Model returned an empty reply")
        cost = self._cost(tin, tout)
        self.spent_usd += cost
        self.calls += 1
        return LLMResponse(text, self.model, tin, tout,
                           round((time.perf_counter() - t0) * 1000, 1), round(cost, 6))

    def _call(self, system, user, temperature, max_tokens):  # pragma: no cover
        raise NotImplementedError


def _post_json(url: str, headers: dict, body: dict, timeout: float = 60.0) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise LLMError(f"HTTP {e.code} from model API: {detail}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise LLMError(f"Model API unreachable: {e}") from e
    except json.JSONDecodeError as e:
        raise LLMError("Model API returned malformed JSON") from e


class OpenAIProvider(BaseProvider):
    URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self, api_key: str, **kw):
        super().__init__(**kw)
        self.api_key = api_key

    def _call(self, system, user, temperature, max_tokens):
        data = _post_json(self.URL, {"Authorization": f"Bearer {self.api_key}"}, {
            "model": self.model, "temperature": temperature, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}]})
        try:
            text = data["choices"][0]["message"]["content"]
            u = data.get("usage", {})
            return text, int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError("Unexpected OpenAI response shape") from e


class AnthropicProvider(BaseProvider):
    URL = "https://api.anthropic.com/v1/messages"

    def __init__(self, api_key: str, **kw):
        super().__init__(**kw)
        self.api_key = api_key

    def _call(self, system, user, temperature, max_tokens):
        data = _post_json(self.URL, {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}, {
            "model": self.model, "temperature": temperature, "max_tokens": max_tokens,
            "system": system, "messages": [{"role": "user", "content": user}]})
        try:
            text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
            u = data.get("usage", {})
            return text, int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))
        except (KeyError, TypeError) as e:
            raise LLMError("Unexpected Anthropic response shape") from e


class RecordedProvider(BaseProvider):
    """Replays responses saved as JSON files keyed by request hash. No network, no cost."""

    def __init__(self, recordings_dir: Path, **kw):
        super().__init__(**kw)
        self.dir = Path(recordings_dir)

    def _call(self, system, user, temperature, max_tokens):
        f = self.dir / f"{request_key(self.model, system, user, temperature)}.json"
        if not f.exists():
            raise LLMError(f"No recorded response for this prompt ({f.name}). "
                           "Run once with LLM_PROVIDER=record to create it.")
        rec = json.loads(f.read_text())
        return rec["text"], rec.get("input_tokens", 0), rec.get("output_tokens", 0)


class RecordingProvider(BaseProvider):
    """Wraps a real provider and saves every response for later replay."""

    def __init__(self, inner: BaseProvider, recordings_dir: Path):
        super().__init__(model=inner.model, price_in=inner.price_in, price_out=inner.price_out,
                         cost_cap_usd=inner.cost_cap_usd)
        self.inner = inner
        self.dir = Path(recordings_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def _call(self, system, user, temperature, max_tokens):
        text, tin, tout = self.inner._call(system, user, temperature, max_tokens)
        f = self.dir / f"{request_key(self.model, system, user, temperature)}.json"
        f.write_text(json.dumps({"model": self.model, "system": system, "user": user,
                                 "temperature": temperature, "text": text,
                                 "input_tokens": tin, "output_tokens": tout},
                                ensure_ascii=False, indent=1))
        return text, tin, tout


def make_provider(settings) -> BaseProvider:
    common = dict(model=settings.llm_model or "recorded", price_in=settings.llm_price_in_per_mtok,
                  price_out=settings.llm_price_out_per_mtok, cost_cap_usd=settings.daily_cost_cap_usd)
    p = settings.llm_provider
    if p == "recorded":
        return RecordedProvider(settings.recordings_dir, **common)
    if p == "openai":
        return OpenAIProvider(settings.llm_api_key, **common)
    if p == "anthropic":
        return AnthropicProvider(settings.llm_api_key, **common)
    if p == "record":
        backend = os.environ.get("LLM_RECORD_BACKEND", "openai").lower()
        inner = (AnthropicProvider if backend == "anthropic" else OpenAIProvider)(
            settings.llm_api_key, **common)
        return RecordingProvider(inner, settings.recordings_dir)
    raise ValueError(f"Unknown provider {p!r}")


def response_to_dict(r: LLMResponse) -> dict:
    return asdict(r)
