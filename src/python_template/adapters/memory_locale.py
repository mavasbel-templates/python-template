"""MemoryLocale: LocalePort over bundles given as data."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from python_template.core.i18n import negotiate, translate


class MemoryLocale:
    def __init__(self, bundles: Mapping[str, Mapping[str, str]]) -> None:
        self._bundles = bundles

    def negotiate(self, accepted: Sequence[str]) -> str:
        return negotiate(accepted, self._bundles)

    def translate(self, tag: str, key: str, values: Mapping[str, str]) -> str:
        return translate(self._bundles.get, tag, key, values)
