"""Unit tier: every adapter branch (file adapters use pytest's tmp_path)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pytest import CaptureFixture, MonkeyPatch

from python_template.adapters.env_file_secrets import EnvFileSecrets
from python_template.adapters.file_object_store import FileObjectStore
from python_template.adapters.file_store import FileStore
from python_template.adapters.fixture_completion import FixtureCompletion
from python_template.adapters.hmac_jwt_verifier import HmacJwtVerifier
from python_template.adapters.http_completion import HttpCompletion
from python_template.adapters.json_file_locale import JsonFileLocale
from python_template.adapters.memory_locale import MemoryLocale
from python_template.adapters.memory_object_store import MemoryObjectStore
from python_template.adapters.memory_store import MemoryStore
from python_template.adapters.sqlite_sql import SqliteSql
from python_template.adapters.system_clock import SystemClock
from python_template.adapters.vault_shape_secrets import VaultShapeSecrets
from python_template.core.completion import (
    CompletionRequest,
    CompletionResponse,
    Message,
    Usage,
)
from python_template.core.errors import (
    AppError,
    BadInputError,
    DeniedError,
    MissingError,
)
from python_template.core.secret import Secret
from python_template.ports.clock_port import ClockPort
from python_template.ports.completion_port import CompletionPort
from python_template.ports.locale_port import LocalePort
from python_template.ports.object_store_port import ObjectStorePort
from python_template.ports.secrets_port import SecretsPort
from python_template.ports.sql_port import SqlPort
from python_template.ports.store_port import StorePort
from python_template.ports.token_verifier_port import TokenVerifierPort
from tests.helpers import (
    AUDIENCE,
    ISSUER,
    TOKEN_SECRET,
    VALID_RESPONSE,
    FixedClock,
    b64,
    claims,
    mint,
    segment,
)

REPLY = CompletionResponse("fixture reply", "end_turn", Usage(3, 2))


def raises(
    kind: type[AppError], key: str, call: Callable[[], object], /, **values: str
) -> None:
    with pytest.raises(kind) as caught:
        call()
    assert (caught.value.key, caught.value.values) == (key, values)


PORTS: dict[type, list[type]] = {
    LocalePort: [JsonFileLocale, MemoryLocale],
    StorePort: [FileStore, MemoryStore],
    SecretsPort: [EnvFileSecrets, VaultShapeSecrets],
    ObjectStorePort: [FileObjectStore, MemoryObjectStore],
    SqlPort: [SqliteSql],
    TokenVerifierPort: [HmacJwtVerifier],
    ClockPort: [SystemClock],
    CompletionPort: [FixtureCompletion, HttpCompletion],
}


@pytest.mark.parametrize("port", list(PORTS), ids=lambda port: port.__name__)
def test_every_adapter_implements_its_port(port: type) -> None:
    methods = {name for name in vars(port) if not name.startswith("_")}
    assert methods
    for adapter in PORTS[port]:
        assert methods <= set(vars(adapter)), adapter.__name__


# --- LocalePort ----------------------------------------------------------------


@pytest.fixture
def locale_dir(tmp_path: Path) -> Path:
    bundles: dict[str, object] = {
        "en": {"greeting": "Hello, {name}!", "k": "K"},
        "es": {"greeting": "¡Hola, {name}!"},
        "num": {"a": 1},
    }
    for tag, data in bundles.items():
        (tmp_path / f"{tag}.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "bad.json").write_text("not json", encoding="utf-8")
    (tmp_path / "fr.txt").write_text("{}", encoding="utf-8")
    return tmp_path


def test_uc_py_i18n_01_json_file_locale(locale_dir: Path) -> None:
    """UC-PY-I18N-01."""
    locale = JsonFileLocale(locale_dir)
    assert locale.negotiate(["es_MX.UTF-8"]) == "es"
    assert locale.negotiate(["fr"]) == "en"
    assert locale.translate("es", "greeting", {"name": "World"}) == "¡Hola, World!"
    assert locale.translate("es", "k", {}) == "K"


@pytest.mark.parametrize("tag", ["bad", "num"])
def test_uc_py_i18n_n1_json_file_locale_malformed(locale_dir: Path, tag: str) -> None:
    """UC-PY-I18N-N1."""
    locale = JsonFileLocale(locale_dir)
    raises(
        BadInputError,
        "error.malformed_bundle",
        lambda: locale.translate(tag, "k", {}),
        tag=tag,
    )


def test_uc_py_i18n_n1_json_file_locale_missing_dir(tmp_path: Path) -> None:
    """UC-PY-I18N-N1."""
    locale = JsonFileLocale(tmp_path / "absent")
    assert locale.negotiate(["es"]) == "en"
    raises(
        MissingError,
        "error.missing_translation",
        lambda: locale.translate("en", "k", {}),
        key="k",
    )


def test_uc_py_i18n_01_memory_locale() -> None:
    """UC-PY-I18N-01."""
    locale = MemoryLocale({"en": {"k": "K {v}"}, "es": {"k": "E {v}"}})
    assert locale.negotiate(["es-AR"]) == "es"
    assert locale.translate("es-AR", "k", {"v": "1"}) == "E 1"
    raises(
        MissingError,
        "error.missing_translation",
        lambda: locale.translate("es", "x", {}),
        key="x",
    )


# --- StorePort -----------------------------------------------------------------


def exercise_store(store: StorePort) -> None:
    store.put("b/x", b"one")
    store.put("a/b/c", b"two")
    store.put("a/b/d", b"three")
    assert store.get("a/b/c") == b"two"
    assert store.get("missing") is None
    assert store.list("") == ["a/b/c", "a/b/d", "b/x"]
    assert store.list("a/") == ["a/b/c", "a/b/d"]
    assert store.delete("a/b/c") is True
    assert store.delete("a/b/c") is False
    assert store.get("a/b/c") is None
    raises(BadInputError, "error.invalid_key", lambda: store.get("../x"), key="../x")
    raises(BadInputError, "error.invalid_key", lambda: store.put("a/", b""), key="a/")
    raises(BadInputError, "error.invalid_key", lambda: store.delete("."), key=".")


def test_uc_py_store_01_memory_store() -> None:
    """UC-PY-STORE-01."""
    exercise_store(MemoryStore())


def test_uc_py_store_01_file_store(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    """UC-PY-STORE-01: the temporary file is renamed inside the target directory."""
    renames: list[tuple[Path, Path]] = []
    real_replace = os.replace

    def spy(source: Any, target: Any) -> None:
        renames.append((Path(source).parent, Path(target).parent))
        real_replace(source, target)

    monkeypatch.setattr(os, "replace", spy)
    exercise_store(FileStore(tmp_path))
    assert renames and all(source == target for source, target in renames)
    assert sorted(path.name for path in tmp_path.rglob("*") if path.is_file()) == [
        "d",
        "x",
    ]


def test_uc_py_store_01_file_store_directory_key(tmp_path: Path) -> None:
    """UC-PY-STORE-01: a directory is not a key."""
    store = FileStore(tmp_path)
    store.put("a/b", b"v")
    assert store.get("a") is None
    assert store.delete("a") is False


def test_uc_py_store_n1_file_store_conflicts(tmp_path: Path) -> None:
    """UC-PY-STORE-N1: no temporary file survives a failed write."""
    store = FileStore(tmp_path)
    store.put("f", b"v")
    raises(
        BadInputError, "error.key_conflict", lambda: store.put("f/g", b""), key="f/g"
    )
    store.put("d/e", b"v")
    raises(BadInputError, "error.key_conflict", lambda: store.put("d", b""), key="d")
    assert store.list("") == ["d/e", "f"]
    assert len([path for path in tmp_path.rglob("*") if path.is_file()]) == 2


def test_uc_py_store_n1_file_store_root_missing(tmp_path: Path) -> None:
    """UC-PY-STORE-N1."""
    store = FileStore(tmp_path / "absent")
    raises(MissingError, "error.store_root_missing", lambda: store.get("a"))
    raises(MissingError, "error.store_root_missing", lambda: store.list(""))


# --- SecretsPort ---------------------------------------------------------------


def test_uc_py_secrets_01_env_file(tmp_path: Path) -> None:
    """UC-PY-SECRETS-01."""
    path = tmp_path / ".env"
    path.write_text("export API=example-token-not-real\n", encoding="utf-8")
    secret = EnvFileSecrets(path).get("API")
    assert secret.reveal() == "example-token-not-real"
    assert str(secret) == "exam****"


def test_uc_py_secrets_n1_env_file(tmp_path: Path) -> None:
    """UC-PY-SECRETS-N1."""
    path = tmp_path / ".env"
    raises(
        MissingError,
        "error.unreadable_file",
        lambda: EnvFileSecrets(path).get("A"),
        path=str(path),
    )
    path.write_text("A=1\n", encoding="utf-8")
    raises(
        MissingError,
        "error.missing_secret",
        lambda: EnvFileSecrets(path).get("B"),
        name="B",
    )
    path.write_bytes(b"A=\xff\n")
    raises(
        BadInputError, "error.malformed_secrets", lambda: EnvFileSecrets(path).get("A")
    )
    path.write_text("A=1\nbroken\n", encoding="utf-8")
    raises(
        BadInputError,
        "error.malformed_secrets_line",
        lambda: EnvFileSecrets(path).get("A"),
        line="2",
    )


VAULT: dict[str, Any] = {
    "kv/app": {
        "data": {
            "data": {"token": "vault-value-not-real", "a#b": "hash", "n": 5},
            "metadata": {"version": 1},
        }
    },
    "kv/list": [],
    "kv/str": {"data": {"data": "x"}},
    "kv/miss": {"data": {}},
}
ALLOWED = ["kv/app", "kv/list", "kv/str", "kv/miss", "kv/absent"]


@pytest.fixture
def vault(tmp_path: Path) -> VaultShapeSecrets:
    path = tmp_path / "vault.json"
    path.write_text(json.dumps(VAULT), encoding="utf-8")
    return VaultShapeSecrets(path, ALLOWED)


def test_uc_py_secrets_01_vault_shape(vault: VaultShapeSecrets) -> None:
    """UC-PY-SECRETS-01."""
    assert vault.get("kv/app#token").reveal() == "vault-value-not-real"
    assert vault.get("kv/app#a#b").reveal() == "hash"


@pytest.mark.parametrize("name", ["nohash", "#token", "kv/app#"])
def test_uc_py_secrets_n1_vault_invalid_name(
    vault: VaultShapeSecrets, name: str
) -> None:
    """UC-PY-SECRETS-N1."""
    raises(
        BadInputError, "error.invalid_secret_name", lambda: vault.get(name), name=name
    )


def test_uc_py_secrets_n1_vault_denied_is_audited(
    vault: VaultShapeSecrets, capsys: CaptureFixture[str]
) -> None:
    """UC-PY-SECRETS-N1: denial writes one audit line, never the value."""
    raises(
        DeniedError,
        "error.secret_denied",
        lambda: vault.get("kv/other#x"),
        path="kv/other",
    )
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == (
        "",
        "audit event=secret-denied path=kv/other\n",
    )


@pytest.mark.parametrize(
    ("name", "kind", "key"),
    [
        ("kv/absent#k", MissingError, "error.missing_secret"),
        ("kv/app#nokey", MissingError, "error.missing_secret"),
        ("kv/list#k", BadInputError, "error.malformed_secrets"),
        ("kv/miss#k", BadInputError, "error.malformed_secrets"),
        ("kv/str#k", BadInputError, "error.malformed_secrets"),
        ("kv/app#n", BadInputError, "error.malformed_secrets"),
    ],
)
def test_uc_py_secrets_n1_vault_shape_errors(
    vault: VaultShapeSecrets, name: str, kind: type[AppError], key: str
) -> None:
    """UC-PY-SECRETS-N1."""
    values = {"name": name} if kind is MissingError else {}
    raises(kind, key, lambda: vault.get(name), **values)


def test_uc_py_secrets_n1_vault_file_errors(tmp_path: Path) -> None:
    """UC-PY-SECRETS-N1."""
    path = tmp_path / "vault.json"
    secrets = VaultShapeSecrets(path, ["kv/app"])
    raises(
        MissingError,
        "error.unreadable_file",
        lambda: secrets.get("kv/app#k"),
        path=str(path),
    )
    path.write_text("{not json", encoding="utf-8")
    raises(BadInputError, "error.malformed_secrets", lambda: secrets.get("kv/app#k"))
    path.write_text('["kv/app"]', encoding="utf-8")
    raises(BadInputError, "error.malformed_secrets", lambda: secrets.get("kv/app#k"))


# --- ObjectStorePort -----------------------------------------------------------

SHA_HI = hashlib.sha256(b"hi").hexdigest()


def test_uc_py_obj_01_file_object_store(tmp_path: Path) -> None:
    """UC-PY-OBJ-01."""
    store = FileObjectStore(tmp_path)
    assert store.put_object("bucket-1", "a/b.txt", b"hi", "text/plain") == SHA_HI
    store.put_object("bucket-1", "a/c", b"", "application/json")
    assert store.get_object("bucket-1", "a/b.txt") == (b"hi", "text/plain", SHA_HI)
    meta = json.loads((tmp_path / "bucket-1" / "a" / "b.txt.meta.json").read_text())
    assert meta == {"content_type": "text/plain"}


def test_uc_py_obj_n1_file_object_store(tmp_path: Path) -> None:
    """UC-PY-OBJ-N1."""
    store = FileObjectStore(tmp_path)
    store.put_object("bucket-1", "f", b"v", "text/plain")
    raises(
        MissingError,
        "error.missing_object",
        lambda: store.get_object("bucket-1", "nope"),
        bucket="bucket-1",
        key="nope",
    )
    store.put_object("bucket-1", "d/e", b"v", "text/plain")
    raises(
        MissingError,
        "error.missing_object",
        lambda: store.get_object("bucket-1", "d"),
        bucket="bucket-1",
        key="d",
    )
    raises(
        BadInputError,
        "error.invalid_bucket",
        lambda: store.get_object("B", "f"),
        bucket="B",
    )
    raises(
        BadInputError,
        "error.invalid_key",
        lambda: store.get_object("bucket-1", ".."),
        key="..",
    )
    raises(
        BadInputError,
        "error.invalid_key",
        lambda: store.put_object("bucket-1", "x.meta.json", b"", "t"),
        key="x.meta.json",
    )
    raises(
        BadInputError,
        "error.key_conflict",
        lambda: store.put_object("bucket-1", "f/g", b"", "t"),
        key="f/g",
    )
    raises(
        MissingError,
        "error.store_root_missing",
        lambda: FileObjectStore(tmp_path / "absent").get_object("bucket-1", "f"),
    )


@pytest.mark.parametrize(
    "meta", [None, b"not json", b"[]", b"{}", b'{"content_type": 5}']
)
def test_uc_py_obj_n1_malformed_metadata(tmp_path: Path, meta: bytes | None) -> None:
    """UC-PY-OBJ-N1."""
    store = FileObjectStore(tmp_path)
    store.put_object("bucket-1", "k", b"v", "text/plain")
    meta_path = tmp_path / "bucket-1" / "k.meta.json"
    if meta is None:
        meta_path.unlink()
    else:
        meta_path.write_bytes(meta)
    raises(
        BadInputError,
        "error.malformed_object_metadata",
        lambda: store.get_object("bucket-1", "k"),
        bucket="bucket-1",
        key="k",
    )


def test_uc_py_obj_01_memory_object_store() -> None:
    """UC-PY-OBJ-01 and UC-PY-OBJ-N1."""
    store = MemoryObjectStore()
    assert store.put_object("bucket-1", "k", b"hi", "text/plain") == SHA_HI
    assert store.get_object("bucket-1", "k") == (b"hi", "text/plain", SHA_HI)
    raises(
        MissingError,
        "error.missing_object",
        lambda: store.get_object("bucket-1", "x"),
        bucket="bucket-1",
        key="x",
    )
    raises(
        BadInputError,
        "error.invalid_bucket",
        lambda: store.put_object("B", "k", b"", "t"),
        bucket="B",
    )


# --- SqlPort -------------------------------------------------------------------


def test_uc_py_sql_01_sqlite(tmp_path: Path) -> None:
    """UC-PY-SQL-01: parameters only; writes are committed."""
    sql = SqliteSql(tmp_path / "db.sqlite")
    assert sql.execute("CREATE TABLE t (a INTEGER, b TEXT)", []) == -1
    assert sql.execute("INSERT INTO t VALUES (?, ?)", [1, "x"]) == 1
    assert sql.execute("INSERT INTO t VALUES (?, ?)", [2, "y"]) == 1
    assert sql.execute("UPDATE t SET b = ?", ["z"]) == 2
    rows = SqliteSql(tmp_path / "db.sqlite").query("SELECT * FROM t WHERE a = ?", [1])
    assert rows == [{"a": 1, "b": "z"}]


def test_uc_py_sql_n1_sqlite(tmp_path: Path) -> None:
    """UC-PY-SQL-N1."""
    raises(
        BadInputError,
        "error.sql_failed",
        lambda: SqliteSql(tmp_path / "db").query("SELECT * FROM nope", []),
        detail="no such table: nope",
    )
    raises(
        MissingError,
        "error.database_unreachable",
        lambda: SqliteSql(tmp_path / "absent" / "db").execute("SELECT 1", []),
    )


# --- TokenVerifierPort ---------------------------------------------------------


def verifier(now: float = 1500) -> HmacJwtVerifier:
    return HmacJwtVerifier(Secret(TOKEN_SECRET), ISSUER, AUDIENCE, FixedClock(now))


def test_uc_py_token_01_valid_tokens() -> None:
    """UC-PY-TOKEN-01: nbf is inclusive, exp exclusive, nbf optional."""
    full = claims(sub="user-1")
    assert verifier().verify(mint(full)) == full
    assert verifier(1000).verify(mint(claims())) == claims()
    assert verifier(1999).verify(mint(claims(nbf=None))) == claims(nbf=None)


@pytest.mark.parametrize(
    ("token", "now", "reason"),
    [
        (mint(claims(), header={"alg": "none"}), 1500, "alg"),
        (mint(claims(), header={"alg": "HS512"}), 1500, "alg"),
        (mint(claims(), header={"typ": "JWT"}), 1500, "alg"),
        (mint(claims(), secret="other-secret-not-real"), 1500, "signature"),
        (mint(claims()), 2000, "time"),
        (mint(claims()), 999, "time"),
        (mint(claims(nbf=None)), 2000, "time"),
        (mint(claims(iss="other")), 1500, "claims"),
        (mint(claims(aud="other")), 1500, "claims"),
    ],
)
def test_uc_py_token_n1_rejected(token: str, now: float, reason: str) -> None:
    """UC-PY-TOKEN-N1."""
    raises(
        DeniedError,
        "error.token_rejected",
        lambda: verifier(now).verify(token),
        reason=reason,
    )


GOOD = mint(claims())


@pytest.mark.parametrize(
    "token",
    [
        "a.b",
        GOOD + ".x",
        "a." + GOOD.split(".", 1)[1],
        segment([1]) + "." + GOOD.split(".", 1)[1],
        GOOD.split(".")[0] + "." + b64(b"not json") + "." + GOOD.split(".")[2],
        GOOD.rsplit(".", 1)[0] + ".a",
        mint(claims(exp=None)),
        mint(claims(exp="2000")),
        mint(claims(nbf="1000")),
    ],
)
def test_uc_py_token_n1_malformed(token: str) -> None:
    """UC-PY-TOKEN-N1."""
    raises(BadInputError, "error.malformed_token", lambda: verifier().verify(token))


def test_system_clock_reads_time(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("time.time", lambda: 123.5)
    assert SystemClock().now() == 123.5


# --- CompletionPort ------------------------------------------------------------


def request(*contents: str) -> CompletionRequest:
    return CompletionRequest(
        "example-model", tuple(Message("user", text) for text in contents), 9
    )


def fixture_file(tmp_path: Path, *lines: object) -> Path:
    path = tmp_path / "fixture.jsonl"
    path.write_text(
        "\n".join(
            line if isinstance(line, str) else json.dumps(line) for line in lines
        ),
        encoding="utf-8",
    )
    return path


def test_uc_py_llm_01_fixture(tmp_path: Path) -> None:
    """UC-PY-LLM-01: matches the last message."""
    path = fixture_file(
        tmp_path,
        {"match": "other", "response": {}},
        {"match": "hello", "response": VALID_RESPONSE},
    )
    assert FixtureCompletion(path).complete(request("a", "b", "hello")) == REPLY


@pytest.mark.parametrize(
    ("line", "key", "values"),
    [
        ("not json", "error.malformed_fixture", {"line": "2"}),
        ("[]", "error.malformed_fixture", {"line": "2"}),
        ({"match": "x"}, "error.malformed_fixture", {"line": "2"}),
        ({"match": "hello", "response": []}, "error.malformed_completion", {}),
    ],
)
def test_uc_py_llm_n1_fixture_malformed(
    tmp_path: Path, line: object, key: str, values: dict[str, str]
) -> None:
    """UC-PY-LLM-N1."""
    path = fixture_file(tmp_path, {"match": "other", "response": {}}, line)
    completion = FixtureCompletion(path)
    raises(BadInputError, key, lambda: completion.complete(request("hello")), **values)


def test_uc_py_llm_n1_fixture_missing(tmp_path: Path) -> None:
    """UC-PY-LLM-N1."""
    path = fixture_file(tmp_path, {"match": "other", "response": {}})
    raises(
        MissingError,
        "error.no_fixture_match",
        lambda: FixtureCompletion(path).complete(request("hello")),
    )
    absent = tmp_path / "absent.jsonl"
    raises(
        MissingError,
        "error.unreadable_file",
        lambda: FixtureCompletion(absent).complete(request("hello")),
        path=str(absent),
    )


class FakeReply(io.BytesIO):
    pass


def test_uc_py_llm_01_http(monkeypatch: MonkeyPatch) -> None:
    """UC-PY-LLM-01: one JSON POST with the configured timeout."""
    seen: list[tuple[urllib.request.Request, float]] = []

    def fake(http_request: urllib.request.Request, timeout: float) -> FakeReply:
        seen.append((http_request, timeout))
        return FakeReply(json.dumps(VALID_RESPONSE).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    completion = HttpCompletion("http://localhost:9/v1", 2.5)
    assert completion.complete(request("hello")) == REPLY
    [(sent, timeout)] = seen
    assert sent.full_url == "http://localhost:9/v1"
    assert sent.get_method() == "POST"
    assert sent.get_header("Content-type") == "application/json"
    assert isinstance(sent.data, bytes)
    assert json.loads(sent.data) == {
        "model": "example-model",
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 9,
    }
    assert timeout == 2.5


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.URLError("refused"),
        TimeoutError("slow"),
        urllib.error.HTTPError("http://localhost:9", 500, "boom", None, None),  # type: ignore[arg-type]
    ],
)
def test_uc_py_llm_n1_http_unavailable(
    monkeypatch: MonkeyPatch, failure: OSError
) -> None:
    """UC-PY-LLM-N1."""

    def fake(http_request: urllib.request.Request, timeout: float) -> FakeReply:
        raise failure

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    completion = HttpCompletion("http://localhost:9/v1", 1)
    raises(
        MissingError,
        "error.endpoint_unavailable",
        lambda: completion.complete(request("hello")),
    )


def test_uc_py_llm_n1_http_malformed(monkeypatch: MonkeyPatch) -> None:
    """UC-PY-LLM-N1."""
    monkeypatch.setattr(
        urllib.request, "urlopen", lambda http_request, timeout: FakeReply(b"nope")
    )
    completion = HttpCompletion("http://localhost:9/v1", 1)
    raises(
        BadInputError,
        "error.malformed_completion",
        lambda: completion.complete(request("hello")),
    )
    raises(
        BadInputError,
        "error.invalid_url",
        lambda: HttpCompletion("not-a-url", 1).complete(request("hello")),
    )
