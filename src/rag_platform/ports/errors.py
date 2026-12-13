"""Errors that every adapter maps its own failures onto."""

from __future__ import annotations


class PortError(Exception):
    """Base class for all port-level failures."""


class InvalidRequestError(PortError):
    """The request is malformed or violates a port invariant."""


class AuthenticationError(PortError):
    """The caller could not be authenticated. Never carries token contents."""


class AuthorizationError(PortError):
    """The caller is authenticated but not allowed to do this."""


class NotFoundError(PortError):
    """The object does not exist for this tenant. Also used instead of 'forbidden'
    across tenants so existence is never leaked."""


class ConflictError(PortError):
    """The operation conflicts with current state (illegal transition, immutable data)."""


class IntegrityError(PortError):
    """Stored data does not match its content hash."""


class EmbeddingMismatchError(PortError):
    """Vector dimension or embedding fingerprint does not match the index."""


class ModelTimeoutError(PortError):
    """The model call exceeded its timeout."""


class SecretNotFoundError(PortError):
    """The named secret is not configured."""


class ConfigurationError(PortError):
    """The service is misconfigured. Fail at startup, not at first request."""
