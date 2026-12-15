"""Typed errors; each carries a message key, its values and an exit code."""

from __future__ import annotations


class AppError(Exception):
    """Base error: `key` names a message in the locale bundles."""

    exit_code: int

    def __init__(self, key: str, /, **values: str) -> None:
        self.key = key
        self.values = values


class BadInputError(AppError):
    """Invalid input or malformed data."""

    exit_code = 2


class MissingError(AppError):
    """A resource or dependency is missing or unreachable."""

    exit_code = 3


class DeniedError(AppError):
    """A compliance rule refused the request."""

    exit_code = 4
