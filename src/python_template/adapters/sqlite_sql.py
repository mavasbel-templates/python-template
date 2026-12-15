"""SqliteSql: SqlPort over the standard-library `sqlite3` module."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from python_template.core.errors import BadInputError, MissingError


class SqliteSql:
    def __init__(self, path: Path) -> None:
        self._path = path

    def execute(self, sql: str, params: Sequence[object]) -> int:
        return self._run(sql, params)[0]

    def query(self, sql: str, params: Sequence[object]) -> list[dict[str, Any]]:
        return self._run(sql, params)[1]

    def _run(
        self, sql: str, params: Sequence[object]
    ) -> tuple[int, list[dict[str, Any]]]:
        try:
            connection = sqlite3.connect(self._path)
        except sqlite3.Error:
            raise MissingError("error.database_unreachable") from None
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                cursor = connection.execute(sql, params)
                rows = [dict(row) for row in cursor.fetchall()]
            return cursor.rowcount, rows
        except sqlite3.Error as error:
            raise BadInputError("error.sql_failed", detail=str(error)) from None
        finally:
            connection.close()
