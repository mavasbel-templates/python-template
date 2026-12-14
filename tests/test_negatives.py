"""UC-PY-N1: negative scenarios (typed error, non-zero exit, no artifact)."""

from __future__ import annotations

import pytest
from pytest import CaptureFixture

from python_template.__main__ import main
from python_template.greeter import BlankNameError, greet


def test_greet_rejects_non_string() -> None:
    with pytest.raises(TypeError):
        greet(123)  # type: ignore[arg-type]


def test_greet_rejects_empty_string() -> None:
    with pytest.raises(BlankNameError):
        greet("")


def test_greet_rejects_blank_string() -> None:
    with pytest.raises(BlankNameError):
        greet("   ")


def test_main_blank_name_exits_one(capsys: CaptureFixture[str]) -> None:
    assert main(["--name", "   "]) == 1
    assert capsys.readouterr().err.startswith("error: ")


def test_main_missing_flag_exits_two() -> None:
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2
