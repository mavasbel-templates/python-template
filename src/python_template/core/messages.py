"""Embedded English messages: the memory bundle and the error fallback."""

from __future__ import annotations

EN: dict[str, str] = {
    "greeting": "Hello, {name}!",
    "error.blank_name": "error: name must not be empty or blank",
    "error.missing_placeholder": "error: missing placeholder value: {name}",
    "error.missing_translation": "error: missing translation: {key}",
    "error.malformed_bundle": "error: malformed locale bundle: {tag}",
    "error.invalid_key": "error: invalid key: {key}",
    "error.invalid_bucket": "error: invalid bucket: {bucket}",
    "error.store_root_missing": "error: storage root not found",
    "error.key_conflict": "error: key conflicts with an existing entry: {key}",
    "error.missing_key": "error: key not found: {key}",
    "error.unreadable_file": "error: cannot read file: {path}",
    "error.malformed_secrets_line": "error: malformed secrets file at line {line}",
    "error.invalid_secret_name": "error: invalid secret name: {name}",
    "error.secret_denied": "error: secret path denied: {path}",
    "error.malformed_secrets": "error: malformed secrets document",
    "error.missing_secret": "error: secret not found: {name}",
    "error.missing_object": "error: object not found: {bucket}/{key}",
    "error.malformed_object_metadata": (
        "error: malformed object metadata: {bucket}/{key}"
    ),
    "error.database_unreachable": "error: database unreachable",
    "error.sql_failed": "error: sql error: {detail}",
    "error.malformed_token": "error: malformed token",
    "error.token_rejected": "error: token rejected: {reason}",
    "error.invalid_url": "error: invalid completion endpoint URL",
    "error.endpoint_unavailable": "error: completion endpoint unavailable",
    "error.malformed_completion": "error: malformed completion response",
    "error.malformed_fixture": "error: malformed fixture at line {line}",
    "error.no_fixture_match": "error: no fixture matches the prompt",
    "error.missing_config": "error: missing configuration: {name}",
    "error.invalid_config": "error: invalid configuration: {name}",
    "error.not_found": "error: record not found",
}
