"""Anthropic Claude provider adapter."""

from __future__ import annotations

import time
from typing import Any

from .base import (
    ProviderAdapter,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderTimeoutError,
)
from accounting.usage_record import UsageRecord

try:  # pragma: no cover - optional dependency
    import anthropic
    from anthropic import Anthropic
    from anthropic._exceptions import APIError as _AnthropicAPIError
except Exception:  # pragma: no cover - SDK not installed
    anthropic = None  # type: ignore
    Anthropic = None  # type: ignore
    _AnthropicAPIError = Exception  # type: ignore


class AnthropicProvider(ProviderAdapter):
    provider_name = "anthropic"

    def __init__(self, model: str, api_key: str | None = None, timeout_s: float = 30.0) -> None:
        super().__init__(model, api_key, timeout_s)
        self._client = None
        if Anthropic is None:
            self._configure_error = "anthropic SDK is not installed (pip install anthropic)"
        elif not api_key:
            self._configure_error = "ANTHROPIC_API_KEY is not set"
        else:
            self._configure_error = None
            try:
                self._client = Anthropic(api_key=api_key, timeout=timeout_s)
            except TypeError:
                # Older SDK without timeout kwarg.
                self._client = Anthropic(api_key=api_key)

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        run_id: str,
        agent_id: str,
        **kwargs: Any,
    ) -> tuple[str, UsageRecord]:
        if self._configure_error is not None:
            raise ProviderNotConfiguredError(self._configure_error)
        if self._client is None:
            raise ProviderNotConfiguredError("Anthropic client could not be created")

        system = ""
        user_messages = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "system":
                system = content
            else:
                user_messages.append(m)

        started = time.monotonic()
        try:
            resp = self._client.messages.create(
                model=self.model,
                system=system or None,
                messages=user_messages,
                max_tokens=kwargs.get("max_tokens", 1024),
                temperature=kwargs.get("temperature"),
            )
        except _AnthropicAPIError as exc:
            msg = str(exc)
            if any(k in msg.lower() for k in ("timeout", "timed out", "deadline")):
                raise ProviderTimeoutError(msg) from exc
            raise ProviderError(msg) from exc
        except Exception as exc:  # pragma: no cover - transport errors
            msg = str(exc).lower()
            if any(k in msg for k in ("timeout", "timed out")):
                raise ProviderTimeoutError(str(exc)) from exc
            raise ProviderError(str(exc)) from exc
        ended = time.monotonic()

        text = ""
        for block in getattr(resp, "content", []) or []:
            if getattr(block, "type", "") == "text":
                text += block.text

        usage = getattr(resp, "usage", None)
        input_tokens = output_tokens = cached = None
        if usage is not None:
            input_tokens = getattr(usage, "input_tokens", None)
            output_tokens = getattr(usage, "output_tokens", None)
            cached = getattr(usage, "cache_read_input_tokens", None)

        total = None
        if input_tokens is not None and output_tokens is not None:
            total = input_tokens + output_tokens

        record = UsageRecord(
            run_id=run_id,
            agent_id=agent_id,
            model=self.model,
            provider=self.provider_name,
            started_at=None,
            ended_at=None,
            execution_time_s=round(ended - started, 3),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cached_input_tokens=cached,
            total_tokens=total,
            tool_calls=int(kwargs.get("tool_calls", 0)),
        )
        return text, record
