"""Mutation gate: `python scripts/mutation.py`.

mutmut reads one [tool.mutmut] table, so the gate runs in a temporary copy of
src/, tests/ and pyproject.toml whose table mutates core, ports, application,
persistence and adapters and selects the unit and component suites together as
the killing tests. Passes only at a 100 % score:
(killed + timeout) / (killed + timeout + survived + no tests + suspicious + segfault).
"""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGE = "src/python_template"
TEST_SELECTION = ["tests/unit", "tests/component"]
ONLY_MUTATE = [
    f"{PACKAGE}/{layer}/*"
    for layer in ("core", "ports", "application", "persistence", "adapters")
]
FAILING = ("survived", "no_tests", "suspicious", "segfault")


def config() -> str:
    only = ", ".join(f'"{pattern}"' for pattern in ONLY_MUTATE)
    selection = ", ".join(f'"{suite}"' for suite in TEST_SELECTION)
    return (
        "[tool.mutmut]\n"
        f'source_paths = ["{PACKAGE}"]\n'
        f"pytest_add_cli_args_test_selection = [{selection}]\n"
        f"only_mutate = [{only}]\n"
    )


def mutmut(workdir: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "mutmut", *args],
        cwd=workdir,
        text=True,
        capture_output=True,
        check=False,
    )


def main(argv: list[str]) -> int:
    if argv:
        print("usage: mutation.py", file=sys.stderr)
        return 2
    workdir = pathlib.Path(tempfile.mkdtemp(prefix="mutation-"))
    try:
        shutil.copytree(ROOT / "src", workdir / "src")
        shutil.copytree(ROOT / "tests", workdir / "tests")
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        head = pyproject.split("[tool.mutmut]")[0]
        (workdir / "pyproject.toml").write_text(head + config(), encoding="utf-8")
        run = mutmut(workdir, "run")
        mutmut(workdir, "export-cicd-stats")
        stats_path = workdir / "mutants" / "mutmut-cicd-stats.json"
        if not stats_path.is_file():
            print(run.stdout[-4000:], run.stderr[-4000:], file=sys.stderr)
            return 1
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        caught = stats["killed"] + stats["timeout"]
        missed = sum(stats[name] for name in FAILING)
        total = caught + missed
        print(f"mutation: {json.dumps(stats)} score {caught}/{total}")
        if missed or not caught:
            results = mutmut(workdir, "results").stdout
            print(results)
            for line in results.splitlines():
                name = line.split(":")[0].strip()
                if name:
                    print(mutmut(workdir, "show", name).stdout)
            return 1
        return 0
    finally:
        shutil.rmtree(workdir)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
