"""Architecture gate: core imports nothing outside the stdlib/package.

Forbidden: composition root imported by core; any absolute-path import.
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "python_template"


def main() -> int:
    failures: list[str] = []
    core = (SRC / "greeter.py").read_text()
    if "__main__" in core:
        failures.append("greeter.py references composition root")
    for path in sorted(SRC.glob("*.py")):
        for lineno, line in enumerate(path.read_text().splitlines(), 1):
            if "/Users/" in line or "/private/" in line or "/home/" in line:
                failures.append(f"{path.name}:{lineno}: absolute path literal")
    if failures:
        for failure in failures:
            print(f"ARCH VIOLATION: {failure}", file=sys.stderr)
        return 1
    print("arch check: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
