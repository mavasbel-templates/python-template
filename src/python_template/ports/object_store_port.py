"""ObjectStorePort: S3-shaped object storage."""

from __future__ import annotations

from typing import Protocol


class ObjectStorePort(Protocol):
    def put_object(self, bucket: str, key: str, body: bytes, content_type: str) -> str:
        """Store *body*; return its entity tag."""

    def get_object(self, bucket: str, key: str) -> tuple[bytes, str, str]:
        """Return the body, content type and entity tag of an object."""
