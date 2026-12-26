"""Lightweight domain errors with machine-readable codes (see docs/12)."""
from __future__ import annotations


class ServiceError(Exception):
    """An error that maps to an HTTP status + error code."""

    def __init__(self, code: str, message: str, status: int = 422, retry_after: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.retry_after = retry_after
