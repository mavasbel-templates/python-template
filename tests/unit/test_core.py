"""Unit tier: the pure core, one test per behaviour."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from python_template.core.completion import (
    CompletionRequest,
    CompletionResponse,
    Message,
    Usage,
    parse_response,
    request_payload,
)
from python_template.core.envfile import parse_env
from python_template.core.errors import (
    AppError,
    BadInputError,
    DeniedError,
    MissingError,
)
from python_template.core.greeter import BlankNameError, clean_name
from python_template.core.i18n import (
    chain,
    negotiate,
    normalize,
    render,
    translate,
    validate_bundle,
)
from python_template.core.keys import validate_bucket, validate_key
from python_template.core.messages import EN
from python_template.core.objects import etag
from python_template.core.secret import Secret
from tests.helpers import VALID_RESPONSE

LOCALES = Path(__file__).parents[2] / "src" / "python_template" / "locales"


def test_errors_carry_key_values_and_exit_codes() -> None:
    error = BadInputError("error.invalid_key", key="k")
    assert (error.key, error.values, error.exit_code) == (
        "error.invalid_key",
        {"key": "k"},
        2,
    )
    assert isinstance(error, AppError)
    assert MissingError("m").exit_code == 3
    assert DeniedError("d").exit_code == 4


def test_uc_py_01_clean_name_strips_whitespace() -> None:
    """UC-PY-01."""
    assert clean_name("  World  ") == "World"


@pytest.mark.parametrize("name", ["", "   "])
def test_uc_py_n1_blank_name_is_bad_input(name: str) -> None:
    """UC-PY-N1."""
    with pytest.raises(BlankNameError) as caught:
        clean_name(name)
    assert caught.value.key == "error.blank_name"
    assert isinstance(caught.value, ValueError)
    assert caught.value.exit_code == 2


def test_uc_py_i18n_01_normalize_chain_negotiate() -> None:
    """UC-PY-I18N-01: POSIX locales normalise and fall back."""
    assert normalize("es_MX.UTF-8") == "es-MX"
    assert normalize("es_MX") == "es-MX"
    assert normalize("fr") == "fr"
    assert chain("es-MX") == ["es-MX", "es", "en"]
    assert chain("es") == ["es", "es", "en"]
    assert negotiate(["fr", "es_ES.UTF-8"], {"en", "es"}) == "es"
    assert negotiate(["es-MX"], {"es-MX", "es"}) == "es-MX"
    assert negotiate(["fr"], {"en", "es"}) == "en"
    assert negotiate([], {"es"}) == "en"


def test_uc_py_i18n_01_render_and_translate_chain() -> None:
    """UC-PY-I18N-01: exact tag, then base language, then default."""
    assert render("Hi {name}, {name}!", {"name": "World"}) == "Hi World, World!"
    bundles = {"es": {"k": "v {x}"}, "en": {"k": "e", "only": "o"}}
    assert translate(bundles.get, "es-MX", "k", {"x": "1"}) == "v 1"
    assert translate(bundles.get, "es-MX", "only", {}) == "o"


def test_uc_py_i18n_n1_missing_placeholder_and_translation() -> None:
    """UC-PY-I18N-N1."""
    with pytest.raises(BadInputError) as bad:
        render("Hi {name}", {"other": "x"})
    assert (bad.value.key, bad.value.values) == (
        "error.missing_placeholder",
        {"name": "name"},
    )
    with pytest.raises(MissingError) as missing:
        translate({"en": {}}.get, "es", "nope", {})
    assert (missing.value.key, missing.value.values) == (
        "error.missing_translation",
        {"key": "nope"},
    )


@pytest.mark.parametrize("data", [["a"], {"a": 1}, "text"])
def test_uc_py_i18n_n1_malformed_bundle(data: object) -> None:
    """UC-PY-I18N-N1."""
    with pytest.raises(BadInputError) as caught:
        validate_bundle("xx", data)
    assert (caught.value.key, caught.value.values) == (
        "error.malformed_bundle",
        {"tag": "xx"},
    )


def test_validate_bundle_returns_the_mapping() -> None:
    assert validate_bundle("en", {"a": "b"}) == {"a": "b"}


def test_shipped_bundles_cover_every_message() -> None:
    english = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
    spanish = json.loads((LOCALES / "es.json").read_text(encoding="utf-8"))
    assert english == EN
    assert spanish.keys() == EN.keys()


@pytest.mark.parametrize("key", ["a", "a/b.c_d-e", ".hidden", "a/..b", "A9"])
def test_uc_py_store_01_valid_keys(key: str) -> None:
    """UC-PY-STORE-01."""
    assert validate_key(key) == key


@pytest.mark.parametrize(
    "key",
    ["", "/a", "a/", "a//b", "a/../b", "a/./b", ".", "..", "a b", "a\\b"],
)
def test_uc_py_store_n1_invalid_keys(key: str) -> None:
    """UC-PY-STORE-N1."""
    with pytest.raises(BadInputError) as caught:
        validate_key(key)
    assert (caught.value.key, caught.value.values) == (
        "error.invalid_key",
        {"key": key},
    )


def test_uc_py_obj_01_valid_bucket() -> None:
    """UC-PY-OBJ-01."""
    assert validate_bucket("my-bucket.1") == "my-bucket.1"
    assert validate_bucket("abc") == "abc"


@pytest.mark.parametrize("bucket", ["ab", "Abc", "-ab", "ab-", "a_b"])
def test_uc_py_obj_n1_invalid_bucket(bucket: str) -> None:
    """UC-PY-OBJ-N1."""
    with pytest.raises(BadInputError) as caught:
        validate_bucket(bucket)
    assert (caught.value.key, caught.value.values) == (
        "error.invalid_bucket",
        {"bucket": bucket},
    )


def test_uc_py_obj_01_etag_is_sha256() -> None:
    """UC-PY-OBJ-01."""
    assert etag(b"abc") == hashlib.sha256(b"abc").hexdigest()


def test_uc_py_secrets_01_secret_masks_itself() -> None:
    """UC-PY-SECRETS-01."""
    long = Secret("abcdefghi")
    assert (str(long), repr(long), f"{long}") == ("abcd****",) * 3
    assert str(Secret("abcdefgh")) == "****"
    assert long.reveal() == "abcdefghi"


def test_uc_py_secrets_01_parse_env() -> None:
    """UC-PY-SECRETS-01: quoting, comments, export and blank lines."""
    text = "\n".join(
        [
            "# comment",
            "",
            "  export A=1  ",
            "B='x y'",
            'C="q"',
            "D=",
            'E=""',
            "F='",
            'G="x',
            "H=XyX",
            "I=a=b",
            "J='a\"",
        ]
    )
    assert parse_env(text) == {
        "A": "1",
        "B": "x y",
        "C": "q",
        "D": "",
        "E": "",
        "F": "'",
        "G": '"x',
        "H": "XyX",
        "I": "a=b",
        "J": "'a\"",
    }


@pytest.mark.parametrize("bad", ["not a pair", "1A=x", "A B=c", "#ok\n9X=1"])
def test_uc_py_secrets_n1_malformed_line_reports_number(bad: str) -> None:
    """UC-PY-SECRETS-N1: the message carries the line number only."""
    with pytest.raises(BadInputError) as caught:
        parse_env("OK=1\n" + bad)
    expected = "3" if bad.startswith("#ok") else "2"
    assert (caught.value.key, caught.value.values) == (
        "error.malformed_secrets_line",
        {"line": expected},
    )


def request(*contents: str) -> CompletionRequest:
    return CompletionRequest(
        "example-model", tuple(Message("user", text) for text in contents), 7
    )


def test_uc_py_llm_01_payload_and_response() -> None:
    """UC-PY-LLM-01."""
    assert request_payload(request("a", "b")) == {
        "model": "example-model",
        "messages": [
            {"role": "user", "content": "a"},
            {"role": "user", "content": "b"},
        ],
        "max_tokens": 7,
    }
    assert parse_response(VALID_RESPONSE) == CompletionResponse(
        "fixture reply", "end_turn", Usage(3, 2)
    )


def broken(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(json.dumps(VALID_RESPONSE))
    usage = changes.pop("usage", {})
    data.update(changes)
    data["usage"].update(usage)
    return data


@pytest.mark.parametrize(
    "data",
    [
        ["text"],
        {},
        {"text": "a", "stop_reason": "b"},
        broken(text=1),
        broken(stop_reason=1),
        broken(usage={"input_tokens": "3"}),
        broken(usage={"output_tokens": "2"}),
    ],
)
def test_uc_py_llm_n1_malformed_response(data: object) -> None:
    """UC-PY-LLM-N1."""
    with pytest.raises(BadInputError) as caught:
        parse_response(data)
    assert caught.value.key == "error.malformed_completion"
