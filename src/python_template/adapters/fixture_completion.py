"""FixtureCompletion: CompletionPort over a JSONL transcript.

Each line is `{"match": <prompt>, "response": <response>}`; the prompt is the
content of the last message of the request (the user turn).
"""

from __future__ import annotations

import json
from pathlib import Path

from python_template.core.completion import (
    CompletionRequest,
    CompletionResponse,
    parse_response,
)
from python_template.core.errors import BadInputError, MissingError


class FixtureCompletion:
    def __init__(self, path: Path) -> None:
        self._path = path

    def complete(self, request: CompletionRequest) -> CompletionResponse:
        try:
            lines = self._path.read_bytes().splitlines()
        except OSError:
            raise MissingError("error.unreadable_file", path=str(self._path)) from None
        prompt = request.messages[-1].content
        for number, line in enumerate(lines, start=1):
            try:
                entry = json.loads(line)
                matched, response = entry["match"] == prompt, entry["response"]
            except (ValueError, TypeError, KeyError):
                raise BadInputError(
                    "error.malformed_fixture", line=str(number)
                ) from None
            if matched:
                return parse_response(response)
        raise MissingError("error.no_fixture_match")
