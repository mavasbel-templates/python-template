"""FileObjectStore: ObjectStorePort over `<root>/<bucket>/<key>` files."""

from __future__ import annotations

import json
from pathlib import Path

from python_template.core.errors import BadInputError, MissingError
from python_template.core.keys import validate_bucket, validate_key
from python_template.core.objects import etag

META_SUFFIX = ".meta.json"


class FileObjectStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def put_object(self, bucket: str, key: str, body: bytes, content_type: str) -> str:
        path = self._path(bucket, key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            _meta(path).write_bytes(json.dumps({"content_type": content_type}).encode())
        except OSError:
            raise BadInputError("error.key_conflict", key=key) from None
        return etag(body)

    def get_object(self, bucket: str, key: str) -> tuple[bytes, str, str]:
        path = self._path(bucket, key)
        if not path.is_file():
            raise MissingError("error.missing_object", bucket=bucket, key=key)
        body = path.read_bytes()
        try:
            content_type = json.loads(_meta(path).read_bytes())["content_type"]
        except (OSError, ValueError, TypeError, KeyError):
            content_type = None
        if not isinstance(content_type, str):
            raise BadInputError(
                "error.malformed_object_metadata", bucket=bucket, key=key
            )
        return body, content_type, etag(body)

    def _path(self, bucket: str, key: str) -> Path:
        validate_bucket(bucket)
        if META_SUFFIX in validate_key(key):
            raise BadInputError("error.invalid_key", key=key)
        if not self._root.is_dir():
            raise MissingError("error.store_root_missing")
        return self._root / bucket / key


def _meta(path: Path) -> Path:
    return path.with_name(path.name + META_SUFFIX)
