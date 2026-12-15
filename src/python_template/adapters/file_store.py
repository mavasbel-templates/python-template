"""FileStore: StorePort over a directory tree with atomic writes."""

from __future__ import annotations

import builtins
import os
import tempfile
from pathlib import Path

from python_template.core.errors import BadInputError, MissingError
from python_template.core.keys import validate_key


class FileStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        return path.read_bytes() if path.is_file() else None

    def put(self, key: str, value: bytes) -> None:
        path = self._path(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise BadInputError("error.key_conflict", key=key) from None
        handle, temporary = tempfile.mkstemp(dir=path.parent)
        with os.fdopen(handle, "wb") as stream:
            stream.write(value)
        try:
            os.replace(temporary, path)
        except OSError:
            os.unlink(temporary)
            raise BadInputError("error.key_conflict", key=key) from None

    def delete(self, key: str) -> bool:
        path = self._path(key)
        if not path.is_file():
            return False
        path.unlink()
        return True

    def list(self, prefix: str) -> builtins.list[str]:
        self._require_root()
        keys = (
            path.relative_to(self._root).as_posix()
            for path in self._root.rglob("*")
            if path.is_file()
        )
        return sorted(key for key in keys if key.startswith(prefix))

    def _path(self, key: str) -> Path:
        validate_key(key)
        self._require_root()
        return self._root / key

    def _require_root(self) -> None:
        if not self._root.is_dir():
            raise MissingError("error.store_root_missing")
