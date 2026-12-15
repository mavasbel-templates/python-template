"""Mutation gate for one test tier: `python scripts/mutation.py unit|e2e`.

mutmut reads one [tool.mutmut] table, so each tier runs in a temporary copy of
src/, tests/ and pyproject.toml whose table selects that tier's tests and
mutation scope. Passes only at a 100 % score:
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
TIERS = {
    "unit": [f"{PACKAGE}/{layer}/*" for layer in ("core", "ports", "adapters")],
    "e2e": [f"{PACKAGE}/*"],
}
FAILING = ("survived", "no_tests", "suspicious", "segfault")


def config(tier: str) -> str:
    only = ", ".join(f'"{pattern}"' for pattern in TIERS[tier])
    return (
        "[tool.mutmut]\n"
        f'source_paths = ["{PACKAGE}"]\n'
        f'pytest_add_cli_args_test_selection = ["tests/{tier}"]\n'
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
    if len(argv) != 1 or argv[0] not in TIERS:
        print("usage: mutation.py unit|e2e", file=sys.stderr)
        return 2
    tier = argv[0]
    workdir = pathlib.Path(tempfile.mkdtemp(prefix=f"mutation-{tier}-"))
    try:
        shutil.copytree(ROOT / "src", workdir / "src")
        shutil.copytree(ROOT / "tests", workdir / "tests")
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        head = pyproject.split("[tool.mutmut]")[0]
        (workdir / "pyproject.toml").write_text(head + config(tier), encoding="utf-8")
        run = mutmut(workdir, "run")
        mutmut(workdir, "export-cicd-stats")
        stats_path = workdir / "mutants" / "mutmut-cicd-stats.json"
        if not stats_path.is_file():
            print(run.stdout[-4000:], run.stderr[-4000:], file=sys.stderr)
            return 1
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        caught = stats["killed"] + stats["timeout"]
        missed = sum(stats[name] for name in FAILING)
        score = 100.0 * caught / (caught + missed) if caught + missed else 0.0
        print(f"mutation[{tier}]: {json.dumps(stats)} score={score:.2f}%")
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
