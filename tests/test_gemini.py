"""Gemini provider tests. Google's API is faked: no network, no key needed."""
import io
import json
import urllib.error

import pytest

from veriquery.config import load_settings
from veriquery.llm import provider as prov
from veriquery.llm.provider import GeminiProvider, LLMError, RateLimited, make_provider


def gemini_reply(text="```sql\nSELECT 1\n```", thought=None, tin=120, tout=15, thoughts=40):
    parts = ([{"text": thought, "thought": True}] if thought else []) + [{"text": text}]
    return {"candidates": [{"content": {"parts": parts}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": tin, "candidatesTokenCount": tout,
                              "thoughtsTokenCount": thoughts}}


def http_429(retry_delay="7s"):
    body = json.dumps({"error": {"code": 429, "details": [{"retryDelay": retry_delay}]}}).encode()
    return urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO(body))


def make(monkeypatch, replies, **kw):
    """GeminiProvider whose HTTP layer returns/raises the scripted replies in order."""
    sent, sleeps, sent_timeouts = [], [], []
    queue = list(replies)

    def fake_post(url, headers, body, timeout=60.0):
        sent_timeouts.append(timeout)
        sent.append((url, headers, body))
        r = queue.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(prov, "_post_json", fake_post)
    p = GeminiProvider("test-key", model="gemini-test", sleep=sleeps.append, **kw)
    return p, sent, sleeps


def test_request_shape_and_text(monkeypatch):
    p, sent, _ = make(monkeypatch, [gemini_reply()])
    r = p.complete("SYSTEM", "USER")
    url, headers, body = sent[0]
    assert url.endswith("/models/gemini-test:generateContent")
    assert headers == {"x-goog-api-key": "test-key"}
    assert body["systemInstruction"]["parts"][0]["text"] == "SYSTEM"
    assert body["contents"][0]["parts"][0]["text"] == "USER"
    assert body["generationConfig"]["temperature"] == 0.0
    assert r.text == "```sql\nSELECT 1\n```"


def test_thinking_text_is_dropped_but_its_tokens_are_counted(monkeypatch):
    p, _, _ = make(monkeypatch, [gemini_reply(text="answer", thought="internal reasoning")])
    r = p.complete("s", "u")
    assert r.text == "answer"
    assert r.input_tokens == 120 and r.output_tokens == 15 + 40


def test_429_waits_then_retries(monkeypatch):
    p, sent, sleeps = make(monkeypatch, [prov.RateLimited("429", 7.0), gemini_reply(text="ok")])
    assert p.complete("s", "u").text == "ok"
    assert len(sent) == 2 and 7.0 in sleeps


def test_503_overloaded_is_retried_with_growing_waits(monkeypatch):
    def fake_urlopen(req, timeout=60):
        body = b'{"error": {"code": 503, "status": "UNAVAILABLE"}}'
        raise urllib.error.HTTPError("u", 503, "Unavailable", {}, io.BytesIO(body))

    monkeypatch.setattr(prov.urllib.request, "urlopen", fake_urlopen)
    sleeps = []
    p = GeminiProvider("k", model="m", sleep=sleeps.append, max_retries=3)
    with pytest.raises(RateLimited, match="overloaded"):
        p.complete("s", "u")
    assert sleeps == [15.0, 30.0, 45.0]


def test_timeout_is_retried(monkeypatch):
    def fake_urlopen(req, timeout=60):
        raise TimeoutError("The read operation timed out")

    monkeypatch.setattr(prov.urllib.request, "urlopen", fake_urlopen)
    sleeps = []
    p = GeminiProvider("k", model="m", sleep=sleeps.append, max_retries=2)
    with pytest.raises(RateLimited, match="timeout"):
        p.complete("s", "u")
    assert sleeps == [15.0, 30.0]


def test_calls_wait_up_to_two_minutes(monkeypatch):
    seen = {}

    def fake_post(url, headers, body, timeout=60.0):
        seen["timeout"] = timeout
        return gemini_reply()

    monkeypatch.setattr(prov, "_post_json", fake_post)
    GeminiProvider("k", model="m").complete("s", "u")
    assert seen["timeout"] == 120.0


def test_429_gives_up_after_max_retries(monkeypatch):
    p, sent, _ = make(monkeypatch, [prov.RateLimited("429", 1.0)] * 3, max_retries=2)
    with pytest.raises(RateLimited):
        p.complete("s", "u")
    assert len(sent) == 3


def test_other_errors_are_not_retried(monkeypatch):
    p, sent, _ = make(monkeypatch, [LLMError("HTTP 400"), gemini_reply()])
    with pytest.raises(LLMError):
        p.complete("s", "u")
    assert len(sent) == 1


def test_empty_or_blocked_reply_is_an_error(monkeypatch):
    p, _, _ = make(monkeypatch, [{"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]},
                                 {"promptFeedback": {"blockReason": "SAFETY"}}])
    with pytest.raises(LLMError, match="MAX_TOKENS"):
        p.complete("s", "u")
    with pytest.raises(LLMError, match="SAFETY"):
        p.complete("s", "u")


def test_calls_are_spaced_for_the_free_tier(monkeypatch):
    p, _, sleeps = make(monkeypatch, [gemini_reply(), gemini_reply()], min_interval_s=13)
    p.complete("s", "u")
    p.complete("s", "u")
    assert sleeps and 12 < sleeps[-1] <= 13


def test_retry_delay_is_read_from_googles_error_body(monkeypatch):
    def fake_urlopen(req, timeout=60):
        raise http_429("9s")

    monkeypatch.setattr(prov.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(RateLimited) as e:
        prov._post_json("http://x", {}, {})
    assert e.value.retry_after == 9.0


def test_settings_build_a_gemini_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_MODEL", "gemini-test")
    monkeypatch.setenv("LLM_MIN_INTERVAL_S", "13")
    p = make_provider(load_settings())
    assert isinstance(p, GeminiProvider) and p.min_interval_s == 13.0


def test_time_of_failed_attempts_is_not_model_latency(monkeypatch):
    import time as _t
    calls = {"n": 0}

    def fake_post(url, headers, body, timeout=60.0):
        calls["n"] += 1
        if calls["n"] == 1:
            _t.sleep(0.2)                      # a slow attempt that then fails
            raise RateLimited("timeout", 0.0)
        return gemini_reply()

    monkeypatch.setattr(prov, "_post_json", fake_post)
    r = GeminiProvider("k", model="m", sleep=lambda s: None).complete("s", "u")
    assert r.wait_ms >= 200 and r.latency_ms < 100
