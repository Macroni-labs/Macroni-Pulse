"""Meko adapter factory — selects real vs mock adapter.

Selection precedence:

1. ``MEKO_ENABLED=false`` (default)           -> mock adapter (offline tests)
2. ``MEKO_ENABLED=true`` without MEKO_URL      -> raises ``MekoNotConfiguredError``
   loudly rather than silently pretending Meko works
3. ``MEKO_ENABLED=true`` with MEKO_URL         -> real MCP adapter

Every agent uses the same datapack id (default ``macroni-pulse-demo``).
"""

from __future__ import annotations

import os
from typing import Optional

from .adapter import MekoAdapter
from .errors import MekoNotConfiguredError
from .mcp_adapter import McpMekoAdapter
from .mock_adapter import MockMekoAdapter


def _env(name: str) -> Optional[str]:
    value = os.environ.get(name)
    return value.strip() if value else None


def build_adapter(datapack_id: Optional[str] = None) -> MekoAdapter:
    """Build the Meko adapter configured by environment.

    Raises :class:`MekoNotConfiguredError` if live Meko is requested but not
    configured — never silently substitutes the mock.
    """
    datapack_id = datapack_id or _env("MEKO_DATAPACK_ID") or "macroni-pulse-demo"
    raw = _env("MEKO_ENABLED")
    # Unset (None) or an explicit "false/0/no/off" means offline/mock mode.
    # Anything else (including "true") requests a live Meko connection.
    enabled = raw is not None and raw.lower() not in {"0", "false", "no", "off"}

    # Default (MEKO_ENABLED unset or false) -> mock for offline tests.
    if not enabled:
        return MockMekoAdapter(datapack_id=datapack_id)

    # Live Meko requested: require a URL (or command) and an API key.
    url = _env("MEKO_URL")
    command = _env("MEKO_COMMAND")
    api_key = _env("MEKO_API_KEY")
    if not url and not command:
        raise MekoNotConfiguredError(
            "MEKO_ENABLED=true but neither MEKO_URL nor MEKO_COMMAND is set. "
            "Configure Meko credentials or leave MEKO_ENABLED=false for offline/mock runs."
        )
    if not api_key:
        raise MekoNotConfiguredError(
            "MEKO_ENABLED=true but MEKO_API_KEY is not set. "
            "Refusing to connect to Meko without credentials."
        )
    return McpMekoAdapter(
        datapack_id=datapack_id,
        url=url,
        api_key=api_key,
        command=command,
    )


def build_mock_adapter(datapack_id: Optional[str] = None) -> MockMekoAdapter:
    """Build a mock adapter unconditionally (for tests / offline use)."""
    return MockMekoAdapter(datapack_id=datapack_id or "macroni-pulse-demo")
