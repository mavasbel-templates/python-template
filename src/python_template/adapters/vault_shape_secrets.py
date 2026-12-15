"""VaultShapeSecrets: SecretsPort over a KV-v2-shaped JSON file (no network)."""

from __future__ import annotations

import json
import sys
from collections.abc import Collection
from pathlib import Path

from python_template.core.errors import BadInputError, DeniedError, MissingError
from python_template.core.secret import Secret


class VaultShapeSecrets:
    def __init__(self, path: Path, allowed_paths: Collection[str]) -> None:
        self._path = path
        self._allowed = allowed_paths

    def get(self, name: str) -> Secret:
        path, separator, key = name.partition("#")
        if not (separator and path and key):
            raise BadInputError("error.invalid_secret_name", name=name)
        if path not in self._allowed:
            print(f"audit event=secret-denied path={path}", file=sys.stderr)
            raise DeniedError("error.secret_denied", path=path)
        try:
            document = json.loads(self._path.read_bytes())
        except OSError:
            raise MissingError("error.unreadable_file", path=str(self._path)) from None
        except ValueError:
            raise BadInputError("error.malformed_secrets") from None
        if not isinstance(document, dict):
            raise BadInputError("error.malformed_secrets")
        if path not in document:
            raise MissingError("error.missing_secret", name=name)
        try:
            values = document[path]["data"]["data"]
        except (TypeError, KeyError):
            raise BadInputError("error.malformed_secrets") from None
        if not isinstance(values, dict):
            raise BadInputError("error.malformed_secrets")
        if key not in values:
            raise MissingError("error.missing_secret", name=name)
        if not isinstance(values[key], str):
            raise BadInputError("error.malformed_secrets")
        return Secret(values[key])
