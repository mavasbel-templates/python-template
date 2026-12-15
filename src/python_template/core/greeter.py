"""Greeting rule: the name must not be blank."""

from __future__ import annotations

from python_template.core.errors import BadInputError


class BlankNameError(BadInputError, ValueError):
    """Raised when the supplied name is empty or blank."""


def clean_name(name: str) -> str:
    """Return *name* without surrounding whitespace; reject a blank name."""
    stripped = name.strip()
    if not stripped:
        raise BlankNameError("error.blank_name")
    return stripped
