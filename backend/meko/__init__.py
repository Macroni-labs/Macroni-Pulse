"""Meko integration package.

Provides a pluggable Meko port with a real MCP-backed adapter and a fully
programmable mock adapter for offline tests.

Adapters:
- :class:`McpMekoAdapter` — real Meko MCP server (requires MEKO_URL + MEKO_API_KEY,
  MEKO_ENABLED=true). Tool names are placeholders pending verification against
  https://docs.mekodata.ai.
- :class:`MockMekoAdapter` — in-memory stand-in (default when MEKO_ENABLED=false).

Factory:
- :func:`build_adapter` — select adapter from environment (never silently
  substitutes mock when live Meko is requested but misconfigured).

Errors:
- :class:`MekoError` and subclasses (see ``meko.errors``).

Types:
- :class:`MekoMemory`, :class:`MekoDocument`, :class:`MekoSearchResult`,
  :class:`MekoTokenUsage`, :class:`MekoHealth` (see ``meko.types``).

Important: any run executed through the mock adapter (or any fallback) is
``meko_available=False`` and is **never** reported as a successful
Meko-enabled experiment.
"""

from .adapter import MekoAdapter, map_meko_error
from .errors import (
    MekoAuthenticationError,
    MekoConnectionError,
    MekoError,
    MekoNotConfiguredError,
    MekoOperationError,
    MekoTimeoutError,
    MekoUnavailableError,
)
from .factory import build_adapter, build_mock_adapter
from .mcp_adapter import McpMekoAdapter
from .mock_adapter import MockMekoAdapter
from .types import (
    MekoDocument,
    MekoHealth,
    MekoMemory,
    MekoSearchResult,
    MekoTokenUsage,
)

__all__ = [
    "MekoAdapter",
    "McpMekoAdapter",
    "MockMekoAdapter",
    "build_adapter",
    "build_mock_adapter",
    "map_meko_error",
    "MekoAuthenticationError",
    "MekoConnectionError",
    "MekoError",
    "MekoNotConfiguredError",
    "MekoOperationError",
    "MekoTimeoutError",
    "MekoUnavailableError",
    "MekoDocument",
    "MekoHealth",
    "MekoMemory",
    "MekoSearchResult",
    "MekoTokenUsage",
]
