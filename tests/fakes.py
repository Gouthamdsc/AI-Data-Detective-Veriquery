"""Test doubles shared by the LLM tests."""
from veriquery.llm.provider import BaseProvider


class FakeProvider(BaseProvider):
    """Returns scripted replies in order."""

    def __init__(self, replies, **kw):
        super().__init__(model="fake", price_in=1.0, price_out=2.0, **kw)
        self.replies = list(replies)

    def _call(self, system, user, temperature, max_tokens):
        return self.replies.pop(0), 100, 10
