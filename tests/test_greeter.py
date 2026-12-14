"""UC-PY-01: positive scaffold scenarios."""

from __future__ import annotations

from pytest import CaptureFixture

from python_template.__main__ import main
from python_template.greeter import greet


def test_greet_plain_name() -> None:
    assert greet("Ada") == "Hello, Ada!"


def test_greet_strips_surrounding_whitespace() -> None:
    assert greet("  Ada  ") == "Hello, Ada!"


def test_main_prints_greeting(capsys: CaptureFixture[str]) -> None:
    assert main(["--name", "Ada"]) == 0
    assert capsys.readouterr().out == "Hello, Ada!\n"


def test_module_entry_runs_main(monkeypatch: object) -> None:
    import runpy

    monkeypatch.setattr("sys.argv", ["python-template", "--name", "Ada"])  # type: ignore[attr-defined]
    with __import__("pytest").raises(SystemExit) as exc:
        runpy.run_module("python_template.__main__", run_name="__main__")
    assert exc.value.code == 0
