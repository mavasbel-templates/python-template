"""Key and bucket grammar shared by the storage ports."""

from __future__ import annotations

import re

from python_template.core.errors import BadInputError

_KEY = re.compile(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*")
_BUCKET = re.compile(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]")


def validate_key(key: str) -> str:
    """Return *key* when it matches the grammar and has no `.` or `..` segment."""
    if not _KEY.fullmatch(key) or any(part in (".", "..") for part in key.split("/")):
        raise BadInputError("error.invalid_key", key=key)
    return key


def validate_bucket(bucket: str) -> str:
    """Return *bucket* when it follows the S3 bucket-name shape."""
    if not _BUCKET.fullmatch(bucket):
        raise BadInputError("error.invalid_bucket", bucket=bucket)
    return bucket
