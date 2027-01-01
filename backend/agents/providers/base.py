"""LLM provider adapters.

Each adapter turns a chat request into a :class:`~accounting.usage_record.UsageRecord`.
Missing data (tokens, cost, timing) is represented as ``None`` -- never fabricated.

Adapters use the official SDK when installed and a valid API key is present;
otherwise they raise :class:`ProviderNotConfiguredError` with a clear message
rather than silently returning fake usage. This keeps token accounting honest.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

from accounting.usage_record import UsageRecord


class ProviderError(Exception):
    """Base provider error."""


class ProviderNotConfiguredError(ProviderError):
    """The provider is not configured (missing SDK or API key)."""


class ProviderTimeoutError(ProviderError):
    """The provider call timed out."""


class ProviderInvalidResponseError(ProviderError):
    """The provider returned an invalid / unexpected response."""


class ProviderAdapter(ABC):
    """Abstract chat provider.

    :meth:`complete` returns ``(text, usage)`` where ``usage`` may carry
    ``None`` for any metric the provider does not expose.
    """

    def __init__(self, model: str, api_key: str | None = None, timeout_s: float = 30.0) -> None:
        self.model = model
        self.api_key = api_key
        self.timeout_s = timeout_s

    @abstractmethod
    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        run_id: str,
        agent_id: str,
        **kwargs: Any,
    ) -> tuple[str, UsageRecord]:
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    def _base_usage(
        self,
        *,
        run_id: str,
        agent_id: str,
        started_at: float,
        ended_at: float,
    ) -> UsageRecord:
        return UsageRecord(
            run_id=run_id,
            agent_id=agent_id,
            model=self.model,
            provider=self.provider_name,
            started_at=None,
            ended_at=None,
            execution_time_s=round(ended_at - started_at, 3),
        )
