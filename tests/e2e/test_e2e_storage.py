"""e2e tier: store, object and sql commands through `main(argv)`."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest
from pytest import MonkeyPatch

from tests.helpers import Cli

SHA_HI = hashlib.sha256(b"hi").hexdigest()


# --- StorePort -----------------------------------------------------------------


def test_uc_py_store_01_file_backend(
    cli: Cli, tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    """UC-PY-STORE-01: atomic rename inside the target directory."""
    renames: list[tuple[Path, Path]] = []
    real_replace = os.replace

    def spy(source: Any, target: Any) -> None:
        renames.append((Path(source).parent, Path(target).parent))
        real_replace(source, target)

    monkeypatch.setattr(os, "replace", spy)
    env = {"STORE_ROOT": str(tmp_path)}
    assert cli("store", "put", "b/x", "one", **env) == (0, "", "")
    assert cli("store", "put", "a/b/c", "two", **env) == (0, "", "")
    assert cli("store", "put", "a/b/d", "three", STORE_BACKEND="file", **env)[0] == 0
    assert cli("store", "get", "a/b/c", **env) == (0, "two\n", "")
    assert cli("store", "list", **env) == (0, "a/b/c\na/b/d\nb/x\n", "")
    assert cli("store", "list", "a/", **env) == (0, "a/b/c\na/b/d\n", "")
    assert cli("store", "delete", "a/b/c", **env) == (0, "", "")
    assert cli("store", "get", "a/b/c", **env) == (
        3,
        "",
        "error: key not found: a/b/c\n",
    )
    assert len(renames) == 3 and all(source == target for source, target in renames)
    files = sorted(path.name for path in tmp_path.rglob("*") if path.is_file())
    assert files == ["d", "x"]


def test_uc_py_store_01_undecodable_value(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-STORE-01: bytes that are not UTF-8 print as replacement characters."""
    (tmp_path / "raw").write_bytes(b"a\xffb")
    assert cli("store", "get", "raw", STORE_ROOT=str(tmp_path)) == (
        0,
        "a\ufffdb\n",
        "",
    )


def test_uc_py_store_01_memory_backend(cli: Cli) -> None:
    """UC-PY-STORE-01: the memory store lives as long as the process."""
    env = {"STORE_BACKEND": "memory"}
    assert cli("store", "put", "mem-e2e/a", "v1", **env) == (0, "", "")
    assert cli("store", "put", "mem-e2e/b", "v2", **env) == (0, "", "")
    assert cli("store", "get", "mem-e2e/a", **env) == (0, "v1\n", "")
    assert cli("store", "list", "mem-e2e/", **env) == (0, "mem-e2e/a\nmem-e2e/b\n", "")
    assert cli("store", "delete", "mem-e2e/a", **env) == (0, "", "")
    assert cli("store", "delete", "mem-e2e/a", **env) == (
        3,
        "",
        "error: key not found: mem-e2e/a\n",
    )
    assert cli("store", "get", "mem-e2e/a", **env)[0] == 3
    assert cli("store", "get", "a//b", **env) == (2, "", "error: invalid key: a//b\n")


@pytest.mark.parametrize(
    "key", ["", "/a", "a/", "a//b", "a/../b", "a/./b", ".", "..", "a b", "a\\b"]
)
def test_uc_py_store_n1_invalid_key(cli: Cli, tmp_path: Path, key: str) -> None:
    """UC-PY-STORE-N1."""
    assert cli("store", "get", key, STORE_ROOT=str(tmp_path)) == (
        2,
        "",
        f"error: invalid key: {key}\n",
    )


@pytest.mark.parametrize("key", ["a", "a/b.c_d-e", ".hidden", "a/..b", "A9"])
def test_uc_py_store_01_valid_key(cli: Cli, tmp_path: Path, key: str) -> None:
    """UC-PY-STORE-01."""
    assert cli("store", "put", key, "v", STORE_ROOT=str(tmp_path)) == (0, "", "")


def test_uc_py_store_n1_conflicts_and_directories(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-STORE-N1: conflicts leave no temporary file."""
    env = {"STORE_ROOT": str(tmp_path)}
    cli("store", "put", "f", "v", **env)
    assert cli("store", "put", "f/g", "v", **env) == (
        2,
        "",
        "error: key conflicts with an existing entry: f/g\n",
    )
    cli("store", "put", "d/e", "v", **env)
    assert cli("store", "put", "d", "v", **env) == (
        2,
        "",
        "error: key conflicts with an existing entry: d\n",
    )
    assert cli("store", "get", "d", **env)[0] == 3
    assert cli("store", "delete", "d", **env)[0] == 3
    assert len([path for path in tmp_path.rglob("*") if path.is_file()]) == 2


@pytest.mark.parametrize("argv", [["get", "a"], ["list"]])
def test_uc_py_store_n1_missing_root_and_config(
    cli: Cli, tmp_path: Path, argv: list[str]
) -> None:
    """UC-PY-STORE-N1."""
    root = str(tmp_path / "absent")
    assert cli("store", *argv, STORE_ROOT=root) == (
        3,
        "",
        "error: storage root not found\n",
    )
    assert cli("store", *argv, STORE_ROOT="") == (
        3,
        "",
        "error: missing configuration: STORE_ROOT\n",
    )
    assert cli("store", *argv, STORE_BACKEND="bogus") == (
        2,
        "",
        "error: invalid configuration: STORE_BACKEND\n",
    )


# --- ObjectStorePort -----------------------------------------------------------


def test_uc_py_obj_01_file_backend(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-OBJ-01."""
    env = {"OBJECT_ROOT": str(tmp_path)}
    put = ("object", "put", "bucket-1", "a/b.txt", "hi", "--content-type")
    assert cli(*put, "text/plain", **env) == (0, SHA_HI + "\n", "")
    assert (
        cli("object", "put", "bucket-1", "a/c", "x", OBJECT_BACKEND="file", **env)[0]
        == 0
    )
    assert cli("object", "get", "bucket-1", "a/b.txt", **env) == (
        0,
        json.dumps({"body": "hi", "content_type": "text/plain", "etag": SHA_HI}) + "\n",
        "",
    )


def test_uc_py_obj_01_memory_backend(cli: Cli) -> None:
    """UC-PY-OBJ-01."""
    env = {"OBJECT_BACKEND": "memory"}
    assert cli("object", "put", "mem-e2e", "k", "hi", **env) == (0, SHA_HI + "\n", "")
    found = {"body": "hi", "content_type": "application/octet-stream", "etag": SHA_HI}
    assert cli("object", "get", "mem-e2e", "k", **env) == (
        0,
        json.dumps(found) + "\n",
        "",
    )
    assert cli("object", "get", "mem-e2e", "x", **env) == (
        3,
        "",
        "error: object not found: mem-e2e/x\n",
    )


@pytest.mark.parametrize(
    ("argv", "code", "err"),
    [
        (["get", "bucket-1", "nope"], 3, "error: object not found: bucket-1/nope\n"),
        (["get", "bucket-1", "d"], 3, "error: object not found: bucket-1/d\n"),
        (["get", "ab", "f"], 2, "error: invalid bucket: ab\n"),
        (["get", "Abc", "f"], 2, "error: invalid bucket: Abc\n"),
        (["get", "--", "-ab", "f"], 2, "error: invalid bucket: -ab\n"),
        (["get", "ab-", "f"], 2, "error: invalid bucket: ab-\n"),
        (["get", "a_b", "f"], 2, "error: invalid bucket: a_b\n"),
        (["get", "bucket-1", ".."], 2, "error: invalid key: ..\n"),
        (
            ["put", "bucket-1", "x.meta.json", "v"],
            2,
            "error: invalid key: x.meta.json\n",
        ),
        (
            ["put", "bucket-1", "f/g", "v"],
            2,
            "error: key conflicts with an existing entry: f/g\n",
        ),
    ],
)
def test_uc_py_obj_n1_errors(
    cli: Cli, tmp_path: Path, argv: list[str], code: int, err: str
) -> None:
    """UC-PY-OBJ-N1."""
    env = {"OBJECT_ROOT": str(tmp_path)}
    cli("object", "put", "bucket-1", "f", "v", **env)
    cli("object", "put", "bucket-1", "d/e", "v", **env)
    assert cli("object", *argv, **env) == (code, "", err)


def test_uc_py_obj_01_valid_buckets(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-OBJ-01."""
    for bucket in ("abc", "my-bucket.1"):
        assert (
            cli("object", "put", bucket, "k", "hi", OBJECT_ROOT=str(tmp_path))[0] == 0
        )


def test_uc_py_obj_n1_missing_root(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-OBJ-N1."""
    root = str(tmp_path / "absent")
    assert cli("object", "get", "bucket-1", "k", OBJECT_ROOT=root) == (
        3,
        "",
        "error: storage root not found\n",
    )
    assert cli("object", "get", "bucket-1", "k") == (
        3,
        "",
        "error: missing configuration: OBJECT_ROOT\n",
    )


@pytest.mark.parametrize(
    "meta", [None, b"not json", b"[]", b"{}", b'{"content_type": 5}']
)
def test_uc_py_obj_n1_malformed_metadata(
    cli: Cli, tmp_path: Path, meta: bytes | None
) -> None:
    """UC-PY-OBJ-N1."""
    env = {"OBJECT_ROOT": str(tmp_path)}
    cli("object", "put", "bucket-1", "k", "v", **env)
    meta_path = tmp_path / "bucket-1" / "k.meta.json"
    if meta is None:
        meta_path.unlink()
    else:
        meta_path.write_bytes(meta)
    assert cli("object", "get", "bucket-1", "k", **env) == (
        2,
        "",
        "error: malformed object metadata: bucket-1/k\n",
    )


# --- SqlPort -------------------------------------------------------------------


def test_uc_py_sql_01_exec_and_query(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-SQL-01."""
    env = {"SQL_DATABASE": str(tmp_path / "app.db")}
    assert cli("sql", "exec", "CREATE TABLE t (a INTEGER, b TEXT)", **env) == (
        0,
        "-1\n",
        "",
    )
    assert cli("sql", "exec", "INSERT INTO t VALUES (?, ?)", "1", "x", **env) == (
        0,
        "1\n",
        "",
    )
    cli("sql", "exec", "INSERT INTO t VALUES (?, ?)", "2", "y", **env)
    assert cli("sql", "exec", "UPDATE t SET b = ?", "z", **env) == (0, "2\n", "")
    assert cli("sql", "query", "SELECT a, b FROM t ORDER BY a", **env) == (
        0,
        '{"a": 1, "b": "z"}\n{"a": 2, "b": "z"}\n',
        "",
    )


def test_uc_py_sql_n1_errors(cli: Cli, tmp_path: Path) -> None:
    """UC-PY-SQL-N1."""
    assert cli(
        "sql", "query", "SELECT * FROM nope", SQL_DATABASE=str(tmp_path / "d")
    ) == (
        2,
        "",
        "error: sql error: no such table: nope\n",
    )
    unreachable = str(tmp_path / "absent" / "d")
    assert cli("sql", "exec", "SELECT 1", SQL_DATABASE=unreachable) == (
        3,
        "",
        "error: database unreachable\n",
    )
    assert cli("sql", "exec", "SELECT 1") == (
        3,
        "",
        "error: missing configuration: SQL_DATABASE\n",
    )
