"""Meko integration: custom exceptions.

Every Meko failure is represented explicitly. Nothing is silently swallowed
as success.
"""


class MekoError(Exception):
    """Base Meko integration error."""


class MekoNotConfiguredError(MekoError):
    """Meko is not enabled / no credentials provided."""


class MekoConnectionError(MekoError):
    """Cannot reach the Meko service."""


class MekoAuthenticationError(MekoError):
    """Meko credentials are invalid or missing."""


class MekoTimeoutError(MekoError):
    """A Meko operation timed out."""


class MekoOperationError(MekoError):
    """A Meko operation returned an error (not a connection/timeout/auth issue)."""


class MekoUnavailableError(MekoError):
    """Meko is unavailable and the caller requires a live Meko result."""


class MekoAdapterError(MekoError):
    """Internal adapter error (e.g. unsupported operation)."""
