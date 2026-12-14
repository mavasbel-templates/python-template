"""UC-PY-01 contract details: exact messages and parser metadata (mutation gate)."""

from __future__ import annotations

import pytest

from python_template.__main__ import build_parser
from python_template.greeter import BlankNameError, greet


def test_type_error_message_names_the_type() -> None:
    with pytest.raises(TypeError) as exc:
        greet(123)  # type: ignore[arg-type]
    assert str(exc.value) == "name must be str, got int"


def test_blank_error_message_is_exact() -> None:
    with pytest.raises(BlankNameError) as exc:
        greet("   ")
    assert str(exc.value) == "name must not be empty or blank"


def test_parser_program_name() -> None:
    assert build_parser().prog == "python-template"


def test_parser_name_flag_contract() -> None:
    parser = build_parser()
    action = next(a for a in parser._actions if a.dest == "name")  # noqa: SLF001
    assert action.required is True
    assert action.help == "Name to greet"
    assert parser.parse_args(["--name", "Ada"]).name == "Ada"
