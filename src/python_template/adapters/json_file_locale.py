"""JsonFileLocale: LocalePort over `<directory>/<tag>.json` bundles."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from python_template.core.errors import BadInputError
from python_template.core.i18n import negotiate, translate, validate_bundle


class JsonFileLocale:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def negotiate(self, accepted: Sequence[str]) -> str:
        return negotiate(
            accepted, {path.stem for path in self._directory.glob("*.json")}
        )

    def translate(self, tag: str, key: str, values: Mapping[str, str]) -> str:
        return translate(self._load, tag, key, values)

    def _load(self, tag: str) -> dict[str, str] | None:
        path = self._directory / f"{tag}.json"
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_bytes())
        except ValueError:
            raise BadInputError("error.malformed_bundle", tag=tag) from None
        return validate_bundle(tag, data)
