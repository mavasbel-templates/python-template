# Python Template

Gated Python starter with a hexagonal layout (`src` layout, `py.typed`, exact
dependency pins, standard library only at runtime).

## Quickstart

```sh
uv sync
uv run python-template greet --name World               # Hello, World!
uv run python-template greet --name World --lang es     # ¡Hola, World!
STORE_ROOT=/tmp/store uv run python-template store put notes/a hello
STORE_ROOT=/tmp/store uv run python-template store get notes/a
```

Commands (every command accepts `--lang TAG`):

| Command | Port |
|---|---|
| `greet --name N` | LocalePort |
| `store put KEY VALUE`, `store get KEY`, `store delete KEY`, `store list [PREFIX]` | StorePort |
| `secret check NAME` (prints the masked value only) | SecretsPort |
| `object put BUCKET KEY BODY [--content-type CT]`, `object get BUCKET KEY` | ObjectStorePort |
| `sql exec SQL [PARAM ...]`, `sql query SQL [PARAM ...]` | SqlPort |
| `token verify TOKEN` | TokenVerifierPort, ClockPort, SecretsPort |
| `complete --prompt P [--model M] [--max-tokens N]` | CompletionPort |

Exit codes: `0` success, `2` bad input, `3` missing resource or dependency,
`4` compliance refusal (denied secret path, rejected token). Error messages never
contain a secret value.

Configuration is read from the environment only by the composition root; the
variable names are listed in `.env.example`:

| Variable | Meaning |
|---|---|
| `APP_LOCALE`, then `LC_ALL`, then `LANG` | preferred language (`--lang` wins) |
| `LOCALE_BACKEND` | `file` (default) or `memory` (embedded English) |
| `LOCALE_DIR` | bundle directory (default: the shipped `locales/`) |
| `STORE_BACKEND`, `STORE_ROOT` | `file` (default) or `memory`; file-store root |
| `SECRETS_BACKEND`, `SECRETS_FILE`, `SECRETS_ALLOWED_PATHS` | `envfile` (default) or `vault-shape`; secrets file; comma list of allowed vault paths |
| `OBJECT_BACKEND`, `OBJECT_ROOT` | `file` (default) or `memory`; object-store root |
| `SQL_DATABASE` | sqlite database file |
| `TOKEN_SECRET_NAME`, `TOKEN_ISSUER`, `TOKEN_AUDIENCE` | HS256 key name in the secrets backend; expected `iss` and `aud` |
| `COMPLETION_BACKEND`, `COMPLETION_FIXTURE`, `COMPLETION_URL`, `COMPLETION_TIMEOUT` | `fixture` (default) or `http`; JSONL transcript; endpoint; timeout in seconds |

Memory backends live as long as the process.

## Architecture

All paths are under `src/python_template/`.

- **core** (pure, standard library only, no I/O, no environment, no clock):
  `core/errors.py` (typed errors with exit codes), `core/greeter.py`,
  `core/i18n.py` (normalise, chain, negotiate, render), `core/keys.py` (key and
  bucket grammar), `core/secret.py` (self-masking `Secret`), `core/envfile.py`
  (`KEY=VALUE` parser), `core/objects.py` (entity tag), `core/completion.py`
  (request and response shapes), `core/messages.py` (embedded English messages).
- **ports** (`typing.Protocol`): `ports/locale_port.py`, `ports/store_port.py`,
  `ports/secrets_port.py`, `ports/object_store_port.py`, `ports/sql_port.py`,
  `ports/token_verifier_port.py`, `ports/clock_port.py`, `ports/completion_port.py`.
- **adapters** (one module per adapter, one port each):
  `adapters/json_file_locale.py`, `adapters/memory_locale.py`,
  `adapters/file_store.py` (atomic writes), `adapters/memory_store.py`,
  `adapters/env_file_secrets.py`, `adapters/vault_shape_secrets.py` (KV-v2-shaped
  JSON file, no network, audited denials), `adapters/file_object_store.py`,
  `adapters/memory_object_store.py`, `adapters/sqlite_sql.py`,
  `adapters/hmac_jwt_verifier.py` (HS256 only), `adapters/system_clock.py`,
  `adapters/fixture_completion.py`, `adapters/http_completion.py` (`urllib`).
- **inbound adapter**: `inbound/cli.py` (argument parsing, error → exit code).
- **composition root**: `composition.py` (the only module that reads the
  environment); `__main__.py` delegates to it.
- **bundles**: `locales/en.json`, `locales/es.json`.

## Tests

One command per tier:

```sh
uv run pytest tests/unit        # unit: every core, port and adapter behaviour
uv run pytest tests/component   # component: CLI with fakes at the ports
uv run pytest tests/live        # live: real file system, sqlite, local HTTP server
uv run pytest tests/e2e         # e2e: real composition root main(argv) + subprocess smoke
```

Scenario IDs `UC-PY-01`, `UC-PY-N1` and `UC-PY-<PORT>-01` / `UC-PY-<PORT>-N1`
(`PORT` in I18N, STORE, SECRETS, OBJ, SQL, TOKEN, LLM) appear in the test names
or docstrings of every tier.

The mutation gate runs the unit and component suites together as its killing
tests (see Gates).

## Gates

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src tests scripts
uv run coverage run --source=src/python_template/core,src/python_template/ports,src/python_template/adapters -m pytest tests/unit
uv run coverage report                     # 100 % line + branch, unit tier alone
uv run coverage run -m pytest tests/e2e
uv run coverage report                     # 100 % line + branch over src, e2e tier alone
uv run pytest tests/component tests/live
uv run python scripts/mutation.py          # 100 % mutation score, unit + component tests
uv run python scripts/check_arch.py
bash scripts/check_secrets.sh
```

Mutation kills `core`, `ports` and `adapters` with the `tests/unit` and
`tests/component` suites together. E2e coverage is 100 % line + branch over the
whole package, measured by the e2e run alone; e2e mutation is not run.

`scripts/mutation.py` runs mutmut in a temporary copy and deletes it afterwards.
A plain `uv run mutmut run` uses the default table in `pyproject.toml` (unit and
component suites) and writes `mutants/` (gitignored); delete it before publishing
a repository created from this template.
