"""HmacJwtVerifier: TokenVerifierPort for HS256 JSON Web Tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import Any

from python_template.core.errors import BadInputError, DeniedError
from python_template.core.secret import Secret
from python_template.ports.clock_port import ClockPort


class HmacJwtVerifier:
    def __init__(
        self, secret: Secret, issuer: str, audience: str, clock: ClockPort
    ) -> None:
        self._secret = secret
        self._issuer = issuer
        self._audience = audience
        self._clock = clock

    def verify(self, token: str) -> dict[str, Any]:
        segments = token.split(".")
        if len(segments) != 3:
            raise BadInputError("error.malformed_token")
        header, claims = _json_object(segments[0]), _json_object(segments[1])
        signature = _decode(segments[2])
        if header.get("alg") != "HS256":
            raise DeniedError("error.token_rejected", reason="alg")
        signed = f"{segments[0]}.{segments[1]}".encode()
        expected = hmac.digest(self._secret.reveal().encode(), signed, hashlib.sha256)
        if not hmac.compare_digest(expected, signature):
            raise DeniedError("error.token_rejected", reason="signature")
        now = self._clock.now()
        expires, not_before = claims.get("exp"), claims.get("nbf", now)
        if not isinstance(expires, int | float) or not isinstance(
            not_before, int | float
        ):
            raise BadInputError("error.malformed_token")
        if not not_before <= now < expires:
            raise DeniedError("error.token_rejected", reason="time")
        if claims.get("iss") != self._issuer or claims.get("aud") != self._audience:
            raise DeniedError("error.token_rejected", reason="claims")
        return claims


def _decode(segment: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(segment + "==")
    except ValueError:
        raise BadInputError("error.malformed_token") from None


def _json_object(segment: str) -> dict[str, Any]:
    try:
        value = json.loads(_decode(segment))
    except ValueError:
        raise BadInputError("error.malformed_token") from None
    if not isinstance(value, dict):
        raise BadInputError("error.malformed_token")
    return value
