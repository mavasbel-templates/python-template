"""CompletionPort: text completion (LLM-shaped)."""

from __future__ import annotations

from typing import Protocol

from python_template.core.completion import CompletionRequest, CompletionResponse


class CompletionPort(Protocol):
    def complete(self, request: CompletionRequest) -> CompletionResponse:
        """Return the completion for *request*."""
