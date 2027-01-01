"""Tests for provider adapters.

Offline: no network, no API keys. Tests cover missing keys, timeouts, invalid
responses, and usage extraction (None for missing metrics).
"""

from __future__ import annotations

from unittest import mock

import pytest

from accounting.usage_record import UsageRecord
from agents.providers import (
    AnthropicProvider,
    OpenAIProvider,
    ProviderNotConfiguredError,
    ProviderTimeoutError,
)


class FakeAnthropicResponse:
    def __init__(self, text_content, input_tokens, output_tokens, cached=None):
        class B:
            pass
        b = B()
        b.type = "text"
        b.text = text_content
        self.content = [b]

        class U:
            pass
        u = U()
        u.input_tokens = input_tokens
        u.output_tokens = output_tokens
        u.cache_read_input_tokens = cached
        self.usage = u


def _patch_anthropic_client(monkeypatch, response):
    from agents.providers import anthropic as mod

    client = mock.MagicMock()
    client.messages.create.return_value = response
    monkeypatch.setattr(mod, "Anthropic", lambda *a, **k: client)
    mod.anthropic = mock.MagicMock()
    mod._AnthropicAPIError = Exception
    return client


def test_anthropic_usage_extraction(monkeypatch):
    client = _patch_anthropic_client(monkeypatch, FakeAnthropicResponse(text_content="hi", input_tokens=100, output_tokens=50, cached=20))
    p = AnthropicProvider(model="claude-sonnet-5-6", api_key="sk-test")
    assert p._configure_error is None
    import asyncio
    text, usage = asyncio.run(p.complete([{"role": "user", "content": "hi"}], run_id="r1", agent_id="a1"))
    assert text == "hi"
    assert usage.input_tokens == 100
    assert usage.output_tokens == 50
    assert usage.cached_input_tokens == 20
    assert usage.total_tokens == 150
    assert usage.provider == "anthropic"
    assert usage.api_cost_usd is None  # cost not computed by provider


def test_anthropic_missing_key_raises(monkeypatch):
    p = AnthropicProvider(model="claude-sonnet-5-6", api_key=None)
    with pytest.raises(ProviderNotConfiguredError):
        # complete() will raise before calling client
        import asyncio
        asyncio.run(p.complete([{"role": "user", "content": "hi"}], run_id="r1", agent_id="a1"))


def test_anthropic_timeout_mapped(monkeypatch):
    from agents.providers import anthropic as mod
    client = mock.MagicMock()
    client.messages.create.side_effect = TimeoutError("timed out")
    monkeypatch.setattr(mod, "Anthropic", lambda *a, **k: client)
    mod.anthropic = mock.MagicMock()
    mod._AnthropicAPIError = Exception
    p = AnthropicProvider(model="claude-sonnet-5-6", api_key="sk-test")
    with pytest.raises(ProviderTimeoutError):
        import asyncio
        asyncio.run(p.complete([{"role": "user", "content": "hi"}], run_id="r1", agent_id="a1"))


class FakeOpenAIResponse:
    def __init__(self, text_content, prompt, completion, cached=None):
        self.choices = [mock.MagicMock(message=mock.MagicMock(content=text_content))]

        class U:
            pass
        u = U()
        u.prompt_tokens = prompt
        u.completion_tokens = completion
        self.usage = u


def test_openai_usage_extraction(monkeypatch):
    from agents.providers import openai as mod
    client = mock.MagicMock()
    client.chat.completions.create.return_value = FakeOpenAIResponse("hi", 100, 50)
    monkeypatch.setattr(mod, "OpenAI", lambda *a, **k: client)
    mod.openai = mock.MagicMock()
    mod._OpenAIAPIError = Exception
    p = OpenAIProvider(model="gpt-4o-mini", api_key="sk-test")
    import asyncio
    text, usage = asyncio.run(p.complete([{"role": "user", "content": "hi"}], run_id="r1", agent_id="a1"))
    assert text == "hi"
    assert usage.input_tokens == 100
    assert usage.output_tokens == 50
    assert usage.total_tokens == 150
    assert usage.provider == "openai"


def test_openai_missing_key_raises(monkeypatch):
    p = OpenAIProvider(model="gpt-4o-mini", api_key=None)
    with pytest.raises(ProviderNotConfiguredError):
        import asyncio
        asyncio.run(p.complete([{"role": "user", "content": "hi"}], run_id="r1", agent_id="a1"))
