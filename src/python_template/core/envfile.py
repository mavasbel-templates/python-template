"""Parser for `KEY=VALUE` secrets files (no interpolation)."""

from __future__ import annotations

import re

from python_template.core.errors import BadInputError

_LINE = re.compile(r"(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)")


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_env(text: str) -> dict[str, str]:
    """Return the variables of *text*; a malformed line reports its number only."""
    values: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _LINE.fullmatch(line)
        if match is None:
            raise BadInputError("error.malformed_secrets_line", line=str(number))
        values[match.group(1)] = _unquote(match.group(2))
    return values
