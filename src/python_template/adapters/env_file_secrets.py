"""EnvFileSecrets: SecretsPort over a `KEY=VALUE` file."""

from __future__ import annotations

from pathlib import Path

from python_template.core.envfile import parse_env
from python_template.core.errors import BadInputError, MissingError
from python_template.core.secret import Secret


class EnvFileSecrets:
    def __init__(self, path: Path) -> None:
        self._path = path

    def get(self, name: str) -> Secret:
        try:
            text = self._path.read_bytes().decode()
        except OSError:
            raise MissingError("error.unreadable_file", path=str(self._path)) from None
        except UnicodeDecodeError:
            raise BadInputError("error.malformed_secrets") from None
        values = parse_env(text)
        if name not in values:
            raise MissingError("error.missing_secret", name=name)
        return Secret(values[name])
