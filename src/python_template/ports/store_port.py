"""StorePort: key-value persistence."""

from __future__ import annotations

from typing import Protocol


class StorePort(Protocol):
    def get(self, key: str) -> bytes | None:
        """Return the value of *key*, or None when it is absent."""

    def put(self, key: str, value: bytes) -> None:
        """Store *value* under *key*."""

    def delete(self, key: str) -> bool:
        """Remove *key*; return whether it existed."""

    def list(self, prefix: str) -> list[str]:
        """Return the sorted keys that start with *prefix*."""
