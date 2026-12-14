# Python Template

Minimal, gated Python starter (`src` layout, `py.typed`, exact dependency pins).

## Quickstart

```sh
uv sync
uv run python-template --name Ada
```

## Gates

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src tests scripts
uv run coverage run -m pytest && uv run coverage report   # 100% line + branch
uv run mutmut run                                         # 100% unit mutation
python3 scripts/check_arch.py
bash scripts/check_secrets.sh
```

`mutmut` writes `mutants/` (gitignored) and must be deleted before publishing a
repository created from this template.

## Layout

- `src/python_template/` — `greeter.py` (pure core), `__main__.py` (composition root)
- `tests/` — unit, contract and negative (`UC-PY-01`, `UC-PY-N1`) scenarios
- `scripts/` — architecture + secret-scan gates
