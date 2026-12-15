"""HttpCompletion: CompletionPort as a generic JSON POST over `urllib`."""

from __future__ import annotations

import json
import urllib.request

from python_template.core.completion import (
    CompletionRequest,
    CompletionResponse,
    parse_response,
    request_payload,
)
from python_template.core.errors import BadInputError, MissingError

_HEADERS = {"Content-Type": "application/json"}


class HttpCompletion:
    def __init__(self, url: str, timeout: float) -> None:
        self._url = url
        self._timeout = timeout

    def complete(self, request: CompletionRequest) -> CompletionResponse:
        body = json.dumps(request_payload(request)).encode()
        try:
            http_request = urllib.request.Request(self._url, body, _HEADERS)
        except ValueError:
            raise BadInputError("error.invalid_url") from None
        try:
            with urllib.request.urlopen(http_request, timeout=self._timeout) as reply:
                raw = reply.read()
        except OSError:
            raise MissingError("error.endpoint_unavailable") from None
        try:
            data = json.loads(raw)
        except ValueError:
            raise BadInputError("error.malformed_completion") from None
        return parse_response(data)
