"""Completion request and response shapes (LLM-shape)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from python_template.core.errors import BadInputError


@dataclass(frozen=True)
class Message:
    role: str
    content: str


@dataclass(frozen=True)
class CompletionRequest:
    model: str
    messages: tuple[Message, ...]
    max_tokens: int


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class CompletionResponse:
    text: str
    stop_reason: str
    usage: Usage


def request_payload(request: CompletionRequest) -> dict[str, Any]:
    """Return the JSON body for *request*."""
    return {
        "model": request.model,
        "messages": [
            {"role": message.role, "content": message.content}
            for message in request.messages
        ],
        "max_tokens": request.max_tokens,
    }


def parse_response(data: Any) -> CompletionResponse:
    """Return the response in *data*; any other shape is bad input."""
    try:
        text, stop_reason = data["text"], data["stop_reason"]
        tokens_in = data["usage"]["input_tokens"]
        tokens_out = data["usage"]["output_tokens"]
    except (TypeError, KeyError):
        raise BadInputError("error.malformed_completion") from None
    if not (
        isinstance(text, str)
        and isinstance(stop_reason, str)
        and isinstance(tokens_in, int)
        and isinstance(tokens_out, int)
    ):
        raise BadInputError("error.malformed_completion")
    return CompletionResponse(text, stop_reason, Usage(tokens_in, tokens_out))
