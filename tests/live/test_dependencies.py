"""Live tier: each adapter against its real dependency.

Real file system (tmp_path), the shipped locale bundles, real sqlite3, the real
system clock and a standard-library HTTP server on localhost.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from python_template.adapters.env_file_secrets import EnvFileSecrets
from python_template.adapters.file_object_store import FileObjectStore
from python_template.adapters.file_store import FileStore
from python_template.adapters.fixture_completion import FixtureCompletion
from python_template.adapters.hmac_jwt_verifier import HmacJwtVerifier
from python_template.adapters.http_completion import HttpCompletion
from python_template.adapters.json_file_locale import JsonFileLocale
from python_template.adapters.sqlite_sql import SqliteSql
from python_template.adapters.system_clock import SystemClock
from python_template.adapters.vault_shape_secrets import VaultShapeSecrets
from python_template.core.completion import CompletionRequest, Message
from python_template.core.errors import BadInputError, DeniedError, MissingError
from python_template.core.secret import Secret
from tests.helpers import (
    AUDIENCE,
    ISSUER,
    TOKEN_SECRET,
    VALID_RESPONSE,
    Received,
    Reply,
    echo,
    live_claims,
    mint,
    serve,
)

LOCALES = Path(__file__).parents[2] / "src" / "python_template" / "locales"
REQUEST = CompletionRequest("example-model", (Message("user", "hello"),), 16)


def test_uc_py_i18n_01_shipped_bundles() -> None:
    """UC-PY-I18N-01."""
    locale = JsonFileLocale(LOCALES)
    tag = locale.negotiate(["es_MX.UTF-8"])
    assert locale.translate(tag, "greeting", {"name": "World"}) == "¡Hola, World!"


def test_uc_py_i18n_n1_missing_key() -> None:
    """UC-PY-I18N-N1."""
    with pytest.raises(MissingError):
        JsonFileLocale(LOCALES).translate("es", "no.such.key", {})


def test_uc_py_store_01_file_store(tmp_path: Path) -> None:
    """UC-PY-STORE-01."""
    store = FileStore(tmp_path)
    store.put("docs/readme", b"text")
    assert FileStore(tmp_path).get("docs/readme") == b"text"
    assert store.list("docs") == ["docs/readme"]


def test_uc_py_store_n1_root_missing(tmp_path: Path) -> None:
    """UC-PY-STORE-N1."""
    with pytest.raises(MissingError):
        FileStore(tmp_path / "absent").put("a", b"")


def test_uc_py_secrets_01_files(tmp_path: Path) -> None:
    """UC-PY-SECRETS-01."""
    env = tmp_path / ".env"
    env.write_text('API="example-token-not-real"\n', encoding="utf-8")
    assert EnvFileSecrets(env).get("API").reveal() == "example-token-not-real"
    vault = tmp_path / "vault.json"
    document = {"kv/app": {"data": {"data": {"k": "vault-value-not-real"}}}}
    vault.write_text(json.dumps(document), encoding="utf-8")
    assert str(VaultShapeSecrets(vault, ["kv/app"]).get("kv/app#k")) == "vaul****"


def test_uc_py_secrets_n1_denied(tmp_path: Path) -> None:
    """UC-PY-SECRETS-N1."""
    with pytest.raises(DeniedError):
        VaultShapeSecrets(tmp_path / "vault.json", []).get("kv/app#k")


def test_uc_py_obj_01_file_object_store(tmp_path: Path) -> None:
    """UC-PY-OBJ-01."""
    store = FileObjectStore(tmp_path)
    etag = store.put_object("bucket-1", "img/a.bin", b"\x00\x01", "image/png")
    assert FileObjectStore(tmp_path).get_object("bucket-1", "img/a.bin") == (
        b"\x00\x01",
        "image/png",
        etag,
    )


def test_uc_py_obj_n1_missing(tmp_path: Path) -> None:
    """UC-PY-OBJ-N1."""
    with pytest.raises(MissingError):
        FileObjectStore(tmp_path).get_object("bucket-1", "absent")


def test_uc_py_sql_01_sqlite(tmp_path: Path) -> None:
    """UC-PY-SQL-01."""
    sql = SqliteSql(tmp_path / "app.db")
    sql.execute("CREATE TABLE notes (body TEXT)", [])
    sql.execute("INSERT INTO notes VALUES (?)", ["it's; DROP TABLE notes"])
    rows = sql.query("SELECT body FROM notes", [])
    assert rows == [{"body": "it's; DROP TABLE notes"}]


def test_uc_py_sql_n1_bad_sql(tmp_path: Path) -> None:
    """UC-PY-SQL-N1."""
    with pytest.raises(BadInputError):
        SqliteSql(tmp_path / "app.db").execute("NOT SQL", [])


def test_uc_py_token_01_system_clock() -> None:
    """UC-PY-TOKEN-01."""
    verifier = HmacJwtVerifier(Secret(TOKEN_SECRET), ISSUER, AUDIENCE, SystemClock())
    assert verifier.verify(mint(live_claims()))["iss"] == ISSUER


def test_uc_py_token_n1_expired() -> None:
    """UC-PY-TOKEN-N1."""
    verifier = HmacJwtVerifier(Secret(TOKEN_SECRET), ISSUER, AUDIENCE, SystemClock())
    with pytest.raises(DeniedError):
        verifier.verify(mint(live_claims(exp=1)))


def test_uc_py_llm_01_http_server() -> None:
    """UC-PY-LLM-01: a real POST to a local server."""
    with serve(echo) as (url, received):
        response = HttpCompletion(url, 5).complete(REQUEST)
    assert received.method == "POST"
    assert received.headers["Content-Type"] == "application/json"
    assert json.loads(response.text) == {
        "model": "example-model",
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 16,
    }


def test_uc_py_llm_01_fixture_file(tmp_path: Path) -> None:
    """UC-PY-LLM-01."""
    path = tmp_path / "t.jsonl"
    path.write_text(json.dumps({"match": "hello", "response": VALID_RESPONSE}))
    assert FixtureCompletion(path).complete(REQUEST).text == "fixture reply"


def status(code: int) -> Reply:
    return code, b"{}", 0.0


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (lambda received: status(500), MissingError),
        (lambda received: status(404), MissingError),
        (lambda received: (200, b"{}", 2.0), MissingError),
        (lambda received: (200, b"not json", 0.0), BadInputError),
    ],
    ids=["500", "404", "timeout", "malformed"],
)
def test_uc_py_llm_n1_http_server(
    reply: Callable[[Received], Reply], error: type[Exception]
) -> None:
    """UC-PY-LLM-N1: non-2xx and timeout are missing (3); bad JSON is bad input (2)."""
    with serve(reply) as (url, _), pytest.raises(error):
        HttpCompletion(url, 0.5).complete(REQUEST)


def test_uc_py_llm_n1_unreachable() -> None:
    """UC-PY-LLM-N1."""
    with serve(lambda received: status(200)) as (url, _):
        pass
    with pytest.raises(MissingError):
        HttpCompletion(url, 1).complete(REQUEST)
