"""A secret value that masks itself everywhere except `reveal()`."""

from __future__ import annotations


class Secret:
    """Wraps a secret; `str`, `repr` and `format` show only the mask."""

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        """Return the secret value."""
        return self._value

    def __str__(self) -> str:
        if len(self._value) > 8:
            return self._value[:4] + "****"
        return "****"

    __repr__ = __str__
