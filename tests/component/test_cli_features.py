"""Component tier: the CLI with fakes at every port, one scenario per use case."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from pytest import CaptureFixture

from python_template.adapters.memory_locale import MemoryLocale
from python_template.adapters.memory_object_store import MemoryObjectStore
from python_template.adapters.memory_store import MemoryStore
from python_template.core.completion import (
    CompletionRequest,
    CompletionResponse,
    Usage,
)
from python_template.core.errors import BadInputError, DeniedError, MissingError
from python_template.core.messages import EN
from python_template.core.secret import Secret
from python_template.inbound.cli import Deps, run

Run = Callable[..., tuple[int, str, str]]


class FakeSecrets:
    def get(self, name: str) -> Secret:
        if name == "denied":
            raise DeniedError("error.secret_denied", path=name)
        return Secret("example-token-not-real")


class FakeSql:
    def execute(self, sql: str, params: Any) -> int:
        if sql == "bad":
            raise BadInputError("error.sql_failed", detail="syntax")
        return len(params)

    def query(self, sql: str, params: Any) -> list[dict[str, Any]]:
        return [{"sql": sql, "params": list(params)}]


class FakeTokens:
    def verify(self, token: str) -> dict[str, Any]:
        if token != "good":
            raise DeniedError("error.token_rejected", reason="signature")
        return {"sub": "user-1"}


class FakeCompletion:
    def complete(self, request: CompletionRequest) -> CompletionResponse:
        if request.messages[-1].content == "unknown":
            raise MissingError("error.no_fixture_match")
        return CompletionResponse(request.messages[-1].content, "end_turn", Usage(1, 1))


@pytest.fixture
def cli(capsys: CaptureFixture[str]) -> Run:
    store, objects = MemoryStore(), MemoryObjectStore()
    deps = Deps(
        locale=MemoryLocale({"en": EN, "es": {"greeting": "¡Hola, {name}!"}}),
        accepted=[],
        store=lambda: store,
        secrets=FakeSecrets,
        objects=lambda: objects,
        sql=FakeSql,
        tokens=FakeTokens,
        completion=FakeCompletion,
    )

    def invoke(*argv: str) -> tuple[int, str, str]:
        code = run(list(argv), deps)
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return invoke


def test_uc_py_01_greet(cli: Run) -> None:
    """UC-PY-01."""
    assert cli("greet", "--name", "World") == (0, "Hello, World!\n", "")


def test_uc_py_n1_blank_name(cli: Run) -> None:
    """UC-PY-N1."""
    assert cli("greet", "--name", " ") == (
        2,
        "",
        "error: name must not be empty or blank\n",
    )


def test_uc_py_i18n_01_spanish(cli: Run) -> None:
    """UC-PY-I18N-01."""
    assert cli("greet", "--name", "World", "--lang", "es_ES.UTF-8")[1] == (
        "¡Hola, World!\n"
    )


def test_uc_py_i18n_n1_untranslated_error_falls_back(cli: Run) -> None:
    """UC-PY-I18N-N1: an error missing from the bundle uses embedded English."""
    assert cli("greet", "--name", " ", "--lang", "es") == (
        2,
        "",
        "error: name must not be empty or blank\n",
    )


def test_uc_py_store_01_round_trip(cli: Run) -> None:
    """UC-PY-STORE-01."""
    assert cli("store", "put", "a/b", "v") == (0, "", "")
    assert cli("store", "get", "a/b") == (0, "v\n", "")
    assert cli("store", "list") == (0, "a/b\n", "")
    assert cli("store", "delete", "a/b") == (0, "", "")


def test_uc_py_store_n1_missing_and_invalid(cli: Run) -> None:
    """UC-PY-STORE-N1."""
    assert cli("store", "get", "nope") == (3, "", "error: key not found: nope\n")
    assert cli("store", "delete", "nope") == (3, "", "error: key not found: nope\n")
    assert cli("store", "get", "../x") == (2, "", "error: invalid key: ../x\n")


def test_uc_py_secrets_01_masked(cli: Run) -> None:
    """UC-PY-SECRETS-01."""
    assert cli("secret", "check", "API") == (0, "exam****\n", "")


def test_uc_py_secrets_n1_denied(cli: Run) -> None:
    """UC-PY-SECRETS-N1."""
    assert cli("secret", "check", "denied")[0] == 4


def test_uc_py_obj_01_round_trip(cli: Run) -> None:
    """UC-PY-OBJ-01."""
    code, etag, _ = cli("object", "put", "bucket-1", "k", "hi")
    assert code == 0
    found = json.loads(cli("object", "get", "bucket-1", "k")[1])
    assert found == {
        "body": "hi",
        "content_type": "application/octet-stream",
        "etag": etag.strip(),
    }


def test_uc_py_obj_n1_missing(cli: Run) -> None:
    """UC-PY-OBJ-N1."""
    assert cli("object", "get", "bucket-1", "nope")[0] == 3


def test_uc_py_sql_01_exec_and_query(cli: Run) -> None:
    """UC-PY-SQL-01."""
    assert cli("sql", "exec", "INSERT", "1", "2") == (0, "2\n", "")
    assert json.loads(cli("sql", "query", "SELECT", "x")[1]) == {
        "sql": "SELECT",
        "params": ["x"],
    }


def test_uc_py_sql_n1_error(cli: Run) -> None:
    """UC-PY-SQL-N1."""
    assert cli("sql", "exec", "bad") == (2, "", "error: sql error: syntax\n")


def test_uc_py_token_01_verified(cli: Run) -> None:
    """UC-PY-TOKEN-01."""
    assert cli("token", "verify", "good") == (0, '{"sub": "user-1"}\n', "")


def test_uc_py_token_n1_rejected(cli: Run) -> None:
    """UC-PY-TOKEN-N1."""
    assert cli("token", "verify", "bad") == (
        4,
        "",
        "error: token rejected: signature\n",
    )


def test_uc_py_llm_01_complete(cli: Run) -> None:
    """UC-PY-LLM-01."""
    code, out, _ = cli("complete", "--prompt", "hello")
    assert (code, json.loads(out)["text"]) == (0, "hello")


def test_uc_py_llm_n1_no_match(cli: Run) -> None:
    """UC-PY-LLM-N1."""
    assert cli("complete", "--prompt", "unknown") == (
        3,
        "",
        "error: no fixture matches the prompt\n",
    )
