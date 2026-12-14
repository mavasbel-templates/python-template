"""Composition root: CLI wiring only; no business logic here."""

from __future__ import annotations

import argparse
import sys

from python_template.greeter import BlankNameError, greet


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python-template")
    parser.add_argument("--name", required=True, help="Name to greet")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        print(greet(args.name))
    except BlankNameError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
