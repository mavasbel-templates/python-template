"""SqlPort: parameterised SQL (Postgres-shaped)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol


class SqlPort(Protocol):
    def execute(self, sql: str, params: Sequence[object]) -> int:
        """Run a statement; return the number of affected rows."""

    def query(self, sql: str, params: Sequence[object]) -> list[dict[str, Any]]:
        """Run a query; return one mapping per row."""
