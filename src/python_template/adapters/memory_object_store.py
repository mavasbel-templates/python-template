"""MemoryObjectStore: ObjectStorePort over a dictionary."""

from __future__ import annotations

from python_template.core.errors import MissingError
from python_template.core.keys import validate_bucket, validate_key
from python_template.core.objects import etag


class MemoryObjectStore:
    def __init__(self) -> None:
        self._objects: dict[tuple[str, str], tuple[bytes, str]] = {}

    def put_object(self, bucket: str, key: str, body: bytes, content_type: str) -> str:
        self._objects[(validate_bucket(bucket), validate_key(key))] = (
            body,
            content_type,
        )
        return etag(body)

    def get_object(self, bucket: str, key: str) -> tuple[bytes, str, str]:
        found = self._objects.get((validate_bucket(bucket), validate_key(key)))
        if found is None:
            raise MissingError("error.missing_object", bucket=bucket, key=key)
        return found[0], found[1], etag(found[0])
