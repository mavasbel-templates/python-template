"""e2e tier: greet, i18n, CLI grammar and entry points through `main(argv)`."""

from __future__ import annotations

import importlib
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest
from pytest import MonkeyPatch

from tests.helpers import Cli

HELLO = "Hello, World!\n"
HOLA = "¡Hola, World!\n"
BLANK_EN = "error: name must not be empty or blank\n"
BLANK_ES = "error: el nombre no debe estar vacío\n"


def test_uc_py_01_greet(cli: Cli) -> None:
    """UC-PY-01."""
    assert cli("greet", "--name", "  World ") == (0, HELLO, "")


def test_uc_py_n1_blank_name(cli: Cli) -> None:
    """UC-PY-N1: typed error, exit 2, nothing on stdout."""
    assert cli("greet", "--name", "   ") == (2, "", BLANK_EN)


def test_uc_py_n1_missing_flag(cli: Cli) -> None:
    """UC-PY-N1."""
    code, out, err = cli("greet")
    assert (code, out) == (2, "")
    assert "the following arguments are required: --name" in err


@pytest.mark.parametrize(
    ("argv", "env", "out"),
    [
        (["--lang", "es"], {}, HOLA),
        (["--lang", "es-MX"], {}, HOLA),
        (["--lang", "en"], {"APP_LOCALE": "es"}, HELLO),
        ([], {"LANG": "es_MX.UTF-8"}, HOLA),
        ([], {"LANG": "es.UTF-8"}, HOLA),
        ([], {"LC_ALL": "es"}, HOLA),
        ([], {"APP_LOCALE": "es"}, HOLA),
        ([], {"APP_LOCALE": "fr", "LANG": "es_ES.UTF-8"}, HOLA),
        ([], {"APP_LOCALE": "fr"}, HELLO),
        (["--lang", "es"], {"LOCALE_BACKEND": "memory"}, HELLO),
        ([], {"LOCALE_BACKEND": "file"}, HELLO),
    ],
)
def test_uc_py_i18n_01_language_selection(
    cli: Cli, argv: list[str], env: dict[str, str], out: str
) -> None:
    """UC-PY-I18N-01: --lang wins over APP_LOCALE, LC_ALL and LANG."""
    assert cli("greet", "--name", "World", *argv, **env) == (0, out, "")


def test_uc_py_i18n_01_translated_error(cli: Cli) -> None:
    """UC-PY-I18N-01."""
    assert cli("greet", "--name", " ", "--lang", "es") == (2, "", BLANK_ES)


@pytest.mark.parametrize(
    ("bundle", "code", "err"),
    [
        ("not json", 2, "error: malformed locale bundle: en\n"),
        ('{"greeting": 1}', 2, "error: malformed locale bundle: en\n"),
        ('{"greeting": "Hi {nom}"}', 2, "error: missing placeholder value: nom\n"),
        ("{}", 3, "error: missing translation: greeting\n"),
    ],
)
def test_uc_py_i18n_n1_broken_bundle(
    cli: Cli, tmp_path: Path, bundle: str, code: int, err: str
) -> None:
    """UC-PY-I18N-N1: errors fall back to embedded English."""
    (tmp_path / "en.json").write_text(bundle, encoding="utf-8")
    result = cli("greet", "--name", "World", LOCALE_DIR=str(tmp_path))
    assert result == (code, "", err)


def test_uc_py_i18n_n1_chain_without_default_bundle(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-I18N-N1: a key absent from the whole chain uses embedded English."""
    (tmp_path / "es.json").write_text(
        '{"greeting": "¡Hola, {name}!"}', encoding="utf-8"
    )
    env = {"LOCALE_DIR": str(tmp_path)}
    assert cli("greet", "--name", "World", "--lang", "es", **env) == (0, HOLA, "")
    assert cli("greet", "--name", " ", "--lang", "es", **env) == (2, "", BLANK_EN)


def test_main_module_imports_without_running() -> None:
    module = importlib.import_module("python_template.__main__")
    assert module.main.__module__ == "python_template.composition"


def test_uc_py_i18n_n1_invalid_backend(cli: Cli) -> None:
    """UC-PY-I18N-N1."""
    assert cli("greet", "--name", "World", LOCALE_BACKEND="bogus") == (
        2,
        "",
        "error: invalid configuration: LOCALE_BACKEND\n",
    )


@pytest.mark.parametrize(
    ("argv", "missing"),
    [
        ([], "command"),
        (["store"], "action"),
        (["complete"], "--prompt"),
    ],
)
def test_cli_grammar_errors(cli: Cli, argv: list[str], missing: str) -> None:
    code, out, err = cli(*argv)
    assert (code, out) == (2, "")
    assert err.startswith("usage: python-template")
    assert f"the following arguments are required: {missing}" in err


def test_module_entry_runs_main(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["python-template", "greet", "--name", "World"])
    monkeypatch.delitem(sys.modules, "python_template.__main__", raising=False)
    with pytest.raises(SystemExit) as caught:
        runpy.run_module("python_template", run_name="__main__")
    assert caught.value.code == 0


def test_subprocess_smoke(tmp_path: Path) -> None:
    """UC-PY-01 and UC-PY-STORE-01 in a real child process."""
    env = {"PATH": os.environ["PATH"], "STORE_ROOT": str(tmp_path)}
    command = [sys.executable, "-m", "python_template"]
    greet = subprocess.run(
        [*command, "greet", "--name", "World", "--lang", "es"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert (greet.returncode, greet.stdout) == (0, HOLA)
    subprocess.run([*command, "store", "put", "k", "v"], env=env, check=True)
    got = subprocess.run(
        [*command, "store", "get", "k"], capture_output=True, text=True, env=env
    )
    assert (got.returncode, got.stdout) == (0, "v\n")
    missing = subprocess.run(
        [*command, "store", "get", "absent"], capture_output=True, text=True, env=env
    )
    assert (missing.returncode, missing.stderr) == (3, "error: key not found: absent\n")


def test_uc_py_obj_01_json_output_shape(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-OBJ-01: `object get` prints one JSON document."""
    env = {"OBJECT_ROOT": str(tmp_path)}
    code, etag, _ = cli("object", "put", "bucket-1", "k", "hi", **env)
    assert code == 0
    assert json.loads(cli("object", "get", "bucket-1", "k", **env)[1]) == {
        "body": "hi",
        "content_type": "application/octet-stream",
        "etag": etag.strip(),
    }
