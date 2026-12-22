"""Architecture gate for the hexagonal layout.

Rules:
- core imports only the standard library and core;
- ports import only the standard library, core and ports;
- application use cases import only core and ports;
- adapters import only the standard library, core, ports and persistence;
- inbound adapters may import API framework libraries but only core, ports,
  application and adapters inside the package;
- persistence imports only the standard library, core, ports and persistence;
- ORM/framework imports stay out of core, ports and application;
- only composition.py reads the environment (os.environ, os.getenv, os.putenv);
- imports are absolute within the `python_template` package; relative imports are rejected;
- no source file holds an absolute home or temporary path literal.
"""

from __future__ import annotations

import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGE = "python_template"
SRC = ROOT / "src" / PACKAGE
ALLOWED = {
    "core": {"core"},
    "ports": {"core", "ports"},
    "application": {"core", "ports"},
    "adapters": {"core", "ports", "persistence"},
    "inbound": {"core", "ports", "application", "adapters"},
    "persistence": {"core", "ports", "persistence"},
}
EXTERNAL_OK = {"adapters", "inbound", "persistence"}
ENV_NAMES = {"environ", "getenv", "putenv", "environb", "getenvb"}
PATH_MARKERS = ("/Users/", "/private/", "/home/")


def imported_modules(tree: ast.AST) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append((node.lineno, node.module))
    return found


def check_file(path: pathlib.Path) -> list[str]:
    relative = path.relative_to(SRC)
    layer = relative.parts[0] if len(relative.parts) > 1 else None
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    failures: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level:
            failures.append(f"{relative}:{node.lineno}: relative import forbidden")
    for lineno, module in imported_modules(tree):
        top = module.split(".")[0]
        where = f"{relative}:{lineno}"
        if top == PACKAGE:
            parts = module.split(".")
            target = parts[1] if len(parts) > 1 else ""
            if layer in ALLOWED and target not in ALLOWED[layer]:
                failures.append(f"{where}: {layer} imports {module}")
            if layer == "adapters" and target == "adapters":
                failures.append(f"{where}: adapter imports adapter {module}")
        elif (
            layer in ALLOWED
            and layer not in EXTERNAL_OK
            and top not in sys.stdlib_module_names
        ):
            failures.append(f"{where}: {layer} imports non-stdlib {module}")
    if relative.name != "composition.py":
        for node in ast.walk(tree):
            name = (
                node.attr
                if isinstance(node, ast.Attribute)
                else node.id
                if isinstance(node, ast.Name)
                else None
            )
            if isinstance(node, ast.ImportFrom) and node.module == "os":
                if any(alias.name in ENV_NAMES for alias in node.names):
                    name = "environ"
            if name in ENV_NAMES:
                failures.append(
                    f"{relative}:{getattr(node, 'lineno', 0)}: reads the environment"
                )
    for lineno, line in enumerate(source.splitlines(), 1):
        if any(marker in line for marker in PATH_MARKERS):
            failures.append(f"{relative}:{lineno}: absolute path literal")
    return failures


def main() -> int:
    failures = [f for path in sorted(SRC.rglob("*.py")) for f in check_file(path)]
    for failure in failures:
        print(f"ARCH VIOLATION: {failure}", file=sys.stderr)
    if failures:
        return 1
    print("arch check: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
