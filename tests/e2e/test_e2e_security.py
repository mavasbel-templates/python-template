"""e2e tier: secret, token and complete commands through `main(argv)`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pytest import MonkeyPatch

from tests.helpers import (
    AUDIENCE,
    ISSUER,
    TOKEN_SECRET,
    VALID_RESPONSE,
    Cli,
    b64,
    claims,
    echo,
    live_claims,
    mint,
    segment,
    serve,
)

# --- SecretsPort (envfile) -----------------------------------------------------


def env_file(tmp_path: Path, text: str) -> dict[str, str]:
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    return {"SECRETS_FILE": str(path)}


def token_env(tmp_path: Path, line: str) -> dict[str, str]:
    """Secrets file holding TOKEN_KEY plus the token verifier settings."""
    return {
        **env_file(tmp_path, f"# secrets\n\n{line}\n"),
        "TOKEN_SECRET_NAME": "TOKEN_KEY",
        "TOKEN_ISSUER": ISSUER,
        "TOKEN_AUDIENCE": AUDIENCE,
    }


@pytest.mark.parametrize(
    ("value", "masked"), [("abcdefghi", "abcd****"), ("abcdefgh", "****")]
)
def test_uc_py_secrets_01_masked(
    cli: Cli, tmp_path: Path, value: str, masked: str
) -> None:
    """UC-PY-SECRETS-01: prints the masked value only."""
    env = env_file(tmp_path, f"A={value}\n")
    assert cli("secret", "check", "A", **env) == (0, masked + "\n", "")
    assert cli("secret", "check", "A", SECRETS_BACKEND="envfile", **env)[0] == 0


@pytest.mark.parametrize(
    ("line", "value"),
    [
        ("  export TOKEN_KEY=example-token-not-real  ", "example-token-not-real"),
        ("TOKEN_KEY='quoted value'", "quoted value"),
        ('TOKEN_KEY="dq"', "dq"),
        ("TOKEN_KEY=", ""),
        ('TOKEN_KEY=""', ""),
        ("TOKEN_KEY='", "'"),
        ('TOKEN_KEY="x', '"x'),
        ("TOKEN_KEY=XyX", "XyX"),
        ("TOKEN_KEY=a=b", "a=b"),
        ("TOKEN_KEY='a\"", "'a\""),
    ],
)
def test_uc_py_secrets_01_env_file_values(
    cli: Cli, tmp_path: Path, line: str, value: str
) -> None:
    """UC-PY-SECRETS-01: the parsed value signs a token that verifies."""
    token = mint(live_claims(), secret=value)
    code, out, err = cli("token", "verify", token, **token_env(tmp_path, line))
    assert (code, err) == (0, "")
    assert json.loads(out)["iss"] == ISSUER


@pytest.mark.parametrize(
    ("text", "code", "err"),
    [
        ("A=1\nbroken\n", 2, "error: malformed secrets file at line 2\n"),
        ("B=1\n", 3, "error: secret not found: A\n"),
    ],
)
def test_uc_py_secrets_n1_env_file(
    cli: Cli, tmp_path: Path, text: str, code: int, err: str
) -> None:
    """UC-PY-SECRETS-N1: messages name lines and keys, never values."""
    assert cli("secret", "check", "A", **env_file(tmp_path, text)) == (code, "", err)


def test_uc_py_secrets_n1_env_file_unreadable(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-SECRETS-N1."""
    path = tmp_path / ".env"
    assert cli("secret", "check", "A", SECRETS_FILE=str(path)) == (
        3,
        "",
        f"error: cannot read file: {path}\n",
    )
    path.write_bytes(b"A=\xff\n")
    assert cli("secret", "check", "A", SECRETS_FILE=str(path)) == (
        2,
        "",
        "error: malformed secrets document\n",
    )
    assert cli("secret", "check", "A") == (
        3,
        "",
        "error: missing configuration: SECRETS_FILE\n",
    )
    assert cli("secret", "check", "A", SECRETS_BACKEND="bogus") == (
        2,
        "",
        "error: invalid configuration: SECRETS_BACKEND\n",
    )


# --- SecretsPort (vault-shape) -------------------------------------------------

VAULT: dict[str, Any] = {
    "kv/app": {
        "data": {
            "data": {"token": "vault-value-not-real", "a#b": "hash-value-x", "n": 5},
            "metadata": {"version": 1},
        }
    },
    "kv/list": [],
    "kv/str": {"data": {"data": "x"}},
    "kv/miss": {"data": {}},
}


def vault_env(tmp_path: Path, document: object = VAULT) -> dict[str, str]:
    path = tmp_path / "vault.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return {
        "SECRETS_BACKEND": "vault-shape",
        "SECRETS_FILE": str(path),
        "SECRETS_ALLOWED_PATHS": ",".join(
            ["kv/other-allowed", "kv/app", "kv/list", "kv/str", "kv/miss", "kv/absent"]
        ),
    }


@pytest.mark.parametrize(
    ("name", "out"), [("kv/app#token", "vaul****\n"), ("kv/app#a#b", "hash****\n")]
)
def test_uc_py_secrets_01_vault_shape(
    cli: Cli, tmp_path: Path, name: str, out: str
) -> None:
    """UC-PY-SECRETS-01."""
    assert cli("secret", "check", name, **vault_env(tmp_path)) == (0, out, "")


def test_uc_py_secrets_01_vault_value_signs_token(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-SECRETS-01: the full value reaches the token verifier."""
    env = {
        **vault_env(tmp_path),
        "TOKEN_SECRET_NAME": "kv/app#token",
        "TOKEN_ISSUER": ISSUER,
        "TOKEN_AUDIENCE": AUDIENCE,
    }
    token = mint(live_claims(), secret="vault-value-not-real")
    assert cli("token", "verify", token, **env)[0] == 0


@pytest.mark.parametrize(
    ("name", "code", "err"),
    [
        ("nohash", 2, "error: invalid secret name: nohash\n"),
        ("#token", 2, "error: invalid secret name: #token\n"),
        ("kv/app#", 2, "error: invalid secret name: kv/app#\n"),
        ("kv/absent#k", 3, "error: secret not found: kv/absent#k\n"),
        ("kv/app#nokey", 3, "error: secret not found: kv/app#nokey\n"),
        ("kv/list#k", 2, "error: malformed secrets document\n"),
        ("kv/miss#k", 2, "error: malformed secrets document\n"),
        ("kv/str#k", 2, "error: malformed secrets document\n"),
        ("kv/app#n", 2, "error: malformed secrets document\n"),
    ],
)
def test_uc_py_secrets_n1_vault_shape(
    cli: Cli, tmp_path: Path, name: str, code: int, err: str
) -> None:
    """UC-PY-SECRETS-N1."""
    assert cli("secret", "check", name, **vault_env(tmp_path)) == (code, "", err)


def test_uc_py_secrets_n1_vault_denied_is_audited(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-SECRETS-N1: exit 4 and one audit line, never the value."""
    assert cli("secret", "check", "kv/denied#token", **vault_env(tmp_path)) == (
        4,
        "",
        "audit event=secret-denied path=kv/denied\n"
        "error: secret path denied: kv/denied\n",
    )


@pytest.mark.parametrize(
    ("content", "code", "err"),
    [
        (None, 3, "error: cannot read file: {path}\n"),
        ("{not json", 2, "error: malformed secrets document\n"),
        ('["kv/app"]', 2, "error: malformed secrets document\n"),
    ],
)
def test_uc_py_secrets_n1_vault_file(
    cli: Cli, tmp_path: Path, content: str | None, code: int, err: str
) -> None:
    """UC-PY-SECRETS-N1."""
    env = vault_env(tmp_path)
    path = Path(env["SECRETS_FILE"])
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    expected = err.replace("{path}", str(path))
    assert cli("secret", "check", "kv/app#token", **env) == (code, "", expected)
    del env["SECRETS_ALLOWED_PATHS"]
    assert cli("secret", "check", "kv/app#token", **env) == (
        3,
        "",
        "error: missing configuration: SECRETS_ALLOWED_PATHS\n",
    )


# --- TokenVerifierPort ---------------------------------------------------------


@pytest.fixture
def token_cli(cli: Cli, tmp_path: Path) -> Cli:
    env = token_env(tmp_path, f"TOKEN_KEY={TOKEN_SECRET}")

    def invoke(*argv: str, **overrides: str) -> tuple[int, str, str]:
        return cli(*argv, **{**env, **overrides})

    return invoke


def test_uc_py_token_01_verified(token_cli: Cli) -> None:
    """UC-PY-TOKEN-01: claims are printed as JSON."""
    issued = live_claims(sub="user-1")
    assert token_cli("token", "verify", mint(issued)) == (
        0,
        json.dumps(issued) + "\n",
        "",
    )


@pytest.mark.parametrize(
    ("issued", "now", "code"),
    [
        (claims(), 1000.0, 0),
        (claims(), 999.0, 4),
        (claims(), 1999.0, 0),
        (claims(), 2000.0, 4),
        (claims(nbf=None), 1999.0, 0),
        (claims(nbf=None), 2000.0, 4),
    ],
)
def test_uc_py_token_n1_time_window(
    token_cli: Cli,
    monkeypatch: MonkeyPatch,
    issued: dict[str, Any],
    now: float,
    code: int,
) -> None:
    """UC-PY-TOKEN-N1: nbf inclusive, exp exclusive (system clock pinned)."""
    monkeypatch.setattr("time.time", lambda: now)
    expected = (
        (0, json.dumps(issued) + "\n", "")
        if code == 0
        else (
            4,
            "",
            "error: token rejected: time\n",
        )
    )
    assert token_cli("token", "verify", mint(issued)) == expected


@pytest.mark.parametrize(
    ("token", "reason"),
    [
        (mint(live_claims(), header={"alg": "none"}), "alg"),
        (mint(live_claims(), header={"alg": "HS512"}), "alg"),
        (mint(live_claims(), header={"typ": "JWT"}), "alg"),
        (mint(live_claims(), secret="other-secret-not-real"), "signature"),
        (mint(live_claims(iss="other")), "claims"),
        (mint(live_claims(aud="other")), "claims"),
    ],
)
def test_uc_py_token_n1_rejected(token_cli: Cli, token: str, reason: str) -> None:
    """UC-PY-TOKEN-N1."""
    assert token_cli("token", "verify", token) == (
        4,
        "",
        f"error: token rejected: {reason}\n",
    )


GOOD = mint(live_claims())


@pytest.mark.parametrize(
    "token",
    [
        "a.b",
        GOOD + ".x",
        "a." + GOOD.split(".", 1)[1],
        segment([1]) + "." + GOOD.split(".", 1)[1],
        GOOD.split(".")[0] + "." + b64(b"not json") + "." + GOOD.split(".")[2],
        GOOD.rsplit(".", 1)[0] + ".a",
        mint(live_claims(exp=None)),
        mint(live_claims(exp="2000")),
        mint(live_claims(nbf="1000")),
    ],
)
def test_uc_py_token_n1_malformed(token_cli: Cli, token: str) -> None:
    """UC-PY-TOKEN-N1."""
    assert token_cli("token", "verify", token) == (2, "", "error: malformed token\n")


@pytest.mark.parametrize(
    "missing", ["TOKEN_SECRET_NAME", "TOKEN_ISSUER", "TOKEN_AUDIENCE"]
)
def test_uc_py_token_n1_missing_config(token_cli: Cli, missing: str) -> None:
    """UC-PY-TOKEN-N1."""
    assert token_cli("token", "verify", GOOD, **{missing: ""}) == (
        3,
        "",
        f"error: missing configuration: {missing}\n",
    )


# --- CompletionPort ------------------------------------------------------------


def fixture_env(tmp_path: Path, *lines: object) -> dict[str, str]:
    path = tmp_path / "fixture.jsonl"
    path.write_text(
        "\n".join(
            line if isinstance(line, str) else json.dumps(line) for line in lines
        ),
        encoding="utf-8",
    )
    return {"COMPLETION_FIXTURE": str(path)}


OTHER = {"match": "other", "response": {}}
MALFORMED = "error: malformed completion response\n"
USAGE = VALID_RESPONSE["usage"]
BROKEN_RESPONSES: list[object] = [
    {"text": "a", "stop_reason": "b"},
    {**VALID_RESPONSE, "text": 1},
    {**VALID_RESPONSE, "stop_reason": 1},
    {**VALID_RESPONSE, "usage": {**USAGE, "input_tokens": "3"}},
    {**VALID_RESPONSE, "usage": {**USAGE, "output_tokens": "2"}},
]


def test_uc_py_llm_01_fixture(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-LLM-01: the default backend replays the transcript."""
    env = fixture_env(tmp_path, OTHER, {"match": "hello", "response": VALID_RESPONSE})
    assert cli("complete", "--prompt", "hello", **env) == (
        0,
        json.dumps(VALID_RESPONSE) + "\n",
        "",
    )
    assert (
        cli("complete", "--prompt", "hello", COMPLETION_BACKEND="fixture", **env)[0]
        == 0
    )


@pytest.mark.parametrize(
    ("line", "code", "err"),
    [
        ("not json", 2, "error: malformed fixture at line 2\n"),
        ("[]", 2, "error: malformed fixture at line 2\n"),
        ({"match": "x"}, 2, "error: malformed fixture at line 2\n"),
        (
            {"match": "hello", "response": []},
            2,
            "error: malformed completion response\n",
        ),
        (OTHER, 3, "error: no fixture matches the prompt\n"),
        *(
            ({"match": "hello", "response": response}, 2, MALFORMED)
            for response in BROKEN_RESPONSES
        ),
    ],
)
def test_uc_py_llm_n1_fixture(
    cli: Cli, tmp_path: Path, line: object, code: int, err: str
) -> None:
    """UC-PY-LLM-N1."""
    env = fixture_env(tmp_path, OTHER, line)
    assert cli("complete", "--prompt", "hello", **env) == (code, "", err)


def test_uc_py_llm_n1_fixture_unreadable(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-LLM-N1."""
    path = tmp_path / "absent.jsonl"
    assert cli("complete", "--prompt", "hello", COMPLETION_FIXTURE=str(path)) == (
        3,
        "",
        f"error: cannot read file: {path}\n",
    )
    assert cli("complete", "--prompt", "hello", COMPLETION_BACKEND="bogus") == (
        2,
        "",
        "error: invalid configuration: COMPLETION_BACKEND\n",
    )


def http_env(url: str, timeout: str = "0.5") -> dict[str, str]:
    return {
        "COMPLETION_BACKEND": "http",
        "COMPLETION_URL": url,
        "COMPLETION_TIMEOUT": timeout,
    }


@pytest.mark.parametrize(
    ("argv", "model", "max_tokens"),
    [([], "example-model", 256), (["--model", "m2", "--max-tokens", "9"], "m2", 9)],
)
def test_uc_py_llm_01_http(
    cli: Cli, argv: list[str], model: str, max_tokens: int
) -> None:
    """UC-PY-LLM-01: one JSON POST to the configured endpoint."""
    with serve(echo) as (url, received):
        code, out, err = cli("complete", "--prompt", "hello", *argv, **http_env(url))
    assert (code, err) == (0, "")
    assert received.method == "POST"
    assert received.headers["Content-Type"] == "application/json"
    assert json.loads(json.loads(out)["text"]) == {
        "model": model,
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": max_tokens,
    }


@pytest.mark.parametrize(
    ("status", "body", "delay", "code", "err"),
    [
        (500, b"{}", 0.0, 3, "error: completion endpoint unavailable\n"),
        (200, b"{}", 2.0, 3, "error: completion endpoint unavailable\n"),
        (200, b"not json", 0.0, 2, "error: malformed completion response\n"),
    ],
    ids=["non-2xx", "timeout", "malformed"],
)
def test_uc_py_llm_n1_http(
    cli: Cli, status: int, body: bytes, delay: float, code: int, err: str
) -> None:
    """UC-PY-LLM-N1."""
    with serve(lambda received: (status, body, delay)) as (url, _):
        assert cli("complete", "--prompt", "hello", **http_env(url)) == (code, "", err)


@pytest.mark.parametrize(
    ("env", "code", "err"),
    [
        (http_env("not-a-url"), 2, "error: invalid completion endpoint URL\n"),
        (
            http_env("http://localhost:1/x", "abc"),
            2,
            "error: invalid configuration: COMPLETION_TIMEOUT\n",
        ),
        (
            http_env("http://localhost:1/x", "0"),
            2,
            "error: invalid configuration: COMPLETION_TIMEOUT\n",
        ),
        (
            http_env("http://localhost:1/x", "-1"),
            2,
            "error: invalid configuration: COMPLETION_TIMEOUT\n",
        ),
        (
            http_env("http://localhost:1/x", ""),
            3,
            "error: missing configuration: COMPLETION_TIMEOUT\n",
        ),
        (http_env(""), 3, "error: missing configuration: COMPLETION_URL\n"),
    ],
)
def test_uc_py_llm_n1_http_config(
    cli: Cli, env: dict[str, str], code: int, err: str
) -> None:
    """UC-PY-LLM-N1."""
    assert cli("complete", "--prompt", "hello", **env) == (code, "", err)
