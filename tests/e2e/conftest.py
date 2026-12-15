"""e2e fixture: run the real composition root `main(argv)` with a clean environment."""

from __future__ import annotations

import pytest
from pytest import CaptureFixture, MonkeyPatch

from python_template.composition import main, memory_objects, memory_store
from tests.helpers import Cli

VARIABLES = (
    "APP_LOCALE",
    "LC_ALL",
    "LANG",
    "LOCALE_BACKEND",
    "LOCALE_DIR",
    "STORE_BACKEND",
    "STORE_ROOT",
    "SECRETS_BACKEND",
    "SECRETS_FILE",
    "SECRETS_ALLOWED_PATHS",
    "OBJECT_BACKEND",
    "OBJECT_ROOT",
    "SQL_DATABASE",
    "TOKEN_SECRET_NAME",
    "TOKEN_ISSUER",
    "TOKEN_AUDIENCE",
    "COMPLETION_BACKEND",
    "COMPLETION_FIXTURE",
    "COMPLETION_URL",
    "COMPLETION_TIMEOUT",
)


@pytest.fixture
def cli(monkeypatch: MonkeyPatch, capsys: CaptureFixture[str]) -> Cli:
    """Return `cli(*argv, **env) -> (exit code, stdout, stderr)`.

    Each test starts with fresh process-wide memory backends.
    """
    memory_store.cache_clear()
    memory_objects.cache_clear()

    def invoke(*argv: str, **env: str) -> tuple[int, str, str]:
        for name in VARIABLES:
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        try:
            code = main(list(argv))
        except SystemExit as exit_:
            code = exit_.code if isinstance(exit_.code, int) else -1
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return invoke
