"""Provider adapter tests (no network)."""
import json

import pytest

from fakes import FakeProvider
from veriquery.llm.provider import CostCapExceeded, LLMError, RecordedProvider, request_key


def test_cost_tracking_and_cap():
    p = FakeProvider(["a", "b", "c"], cost_cap_usd=0.0002)
    r = p.complete("s", "u")
    assert r.input_tokens == 100 and r.cost_usd == pytest.approx(0.00012)
    p.complete("s", "u")
    with pytest.raises(CostCapExceeded):
        p.complete("s", "u")


def test_empty_reply_is_an_error():
    with pytest.raises(LLMError):
        FakeProvider(["   "]).complete("s", "u")


def test_recorded_provider_replays(tmp_path):
    key = request_key("m", "sys", "user", 0.0)
    (tmp_path / f"{key}.json").write_text(json.dumps({"text": "hello", "input_tokens": 5}))
    p = RecordedProvider(tmp_path, model="m")
    assert p.complete("sys", "user").text == "hello"
    with pytest.raises(LLMError):
        p.complete("sys", "a prompt that was never recorded")


