"""Locale negotiation, fallback chain and placeholder rendering."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Mapping

from python_template.core.errors import BadInputError, MissingError

DEFAULT_TAG = "en"
_PLACEHOLDER = re.compile(r"\{([A-Za-z0-9_]+)\}")


def normalize(tag: str) -> str:
    """Turn a POSIX locale such as `es_MX.UTF-8` into a tag such as `es-MX`."""
    return tag.split(".")[0].replace("_", "-")


def chain(tag: str) -> list[str]:
    """Return the lookup chain: exact tag, base language, default."""
    return [tag, tag.split("-")[0], DEFAULT_TAG]


def negotiate(accepted: Iterable[str], available: Collection[str]) -> str:
    """Return the first accepted tag (or its base language) that is available."""
    for raw in accepted:
        for candidate in chain(normalize(raw))[:2]:
            if candidate in available:
                return candidate
    return DEFAULT_TAG


def render(template: str, values: Mapping[str, str]) -> str:
    """Replace every `{name}` placeholder; a missing value is bad input."""

    def substitute(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise BadInputError("error.missing_placeholder", name=name)
        return values[name]

    return _PLACEHOLDER.sub(substitute, template)


def validate_bundle(tag: str, data: object) -> dict[str, str]:
    """Return *data* when it is a flat mapping of strings to strings."""
    if not isinstance(data, dict) or not all(
        isinstance(value, str) for value in data.values()
    ):
        raise BadInputError("error.malformed_bundle", tag=tag)
    return data


def translate(
    load: Callable[[str], Mapping[str, str] | None],
    tag: str,
    key: str,
    values: Mapping[str, str],
) -> str:
    """Render *key* from the first bundle in the chain of *tag* that has it."""
    for candidate in chain(tag):
        bundle = load(candidate)
        if bundle is not None and key in bundle:
            return render(bundle[key], values)
    raise MissingError("error.missing_translation", key=key)
