# Python Template

Gated Python 3.15 starter with a hexagonal layout (`src` layout, `py.typed`,
exact dependency pins). Core and ports stay standard-library only; ORM and API
frameworks live in adapters, persistence and the composition root.

## Overview

What this template gives you:

- a pure core (`core/`) with typed errors, greeting rules, locale negotiation and
  rendering, key/object grammars, secret masking, env-file parsing and completion
  shapes;
- outbound ports (`ports/`, `typing.Protocol`) for persistence, locale, key-value
  store, secrets, object store, SQL, token verification, clock and completion;
- working adapters (`adapters/`, `persistence/`) for file and memory stores,
  env-file and vault-shaped secrets, SQLite SQL, HS256 tokens, fixtures, HTTP
  completion, and SQLModel persistence over SQLAlchemy;
- application use cases (`application/greetings.py`) that are framework-neutral;
- SQLModel/Alembic schema migrations (`persistence/migrations/` with
  `persistence/alembic.ini`);
- a FastAPI inbound adapter (`inbound/api.py`) and a CLI (`inbound/cli.py`);
- four test tiers with 100 % line/branch coverage and 100 % mutation score.

Boundaries:

- `core/` imports only the standard library and `core/`.
- `ports/` imports only the standard library, `core/` and `ports/`.
- `application/` imports only `core/` and `ports/`.
- `persistence/` imports SQLModel/SQLAlchemy and the package's `core/`, `ports/`
  and `persistence/`; it never imports FastAPI or adapters.
- `adapters/` import ORM/framework libraries and the package's `core/`, `ports/`
  and `persistence/`.
- `inbound/` imports API framework libraries and the package's `core/`, `ports/`,
  `application/` and `adapters/`.
- Only `composition.py` reads the process environment.

## Architecture

All source paths are under `src/python_template/`.

- **core** (pure, standard library only, no I/O, no environment, no clock):
  `core/errors.py` (typed errors with exit codes), `core/greeter.py`,
  `core/i18n.py` (normalise, chain, negotiate, render), `core/keys.py` (key and
  bucket grammar), `core/secret.py` (self-masking `Secret`), `core/envfile.py`
  (`KEY=VALUE` parser), `core/objects.py` (entity tag), `core/completion.py`
  (request and response shapes), `core/messages.py` (embedded English messages).
- **ports** (`typing.Protocol`): `ports/persistence_port.py` (`PersistencePort`
  with the frozen dataclass `GreetingRecord`), `ports/locale_port.py`,
  `ports/store_port.py`, `ports/secrets_port.py`, `ports/object_store_port.py`,
  `ports/sql_port.py`, `ports/token_verifier_port.py`, `ports/clock_port.py`,
  `ports/completion_port.py`.
- **application**: `application/greetings.py` (`GreetingService`: `create`, `get`,
  `list`) is the inbound boundary shared by FastAPI and any other framework.
- **persistence**: `persistence/models.py` (`GreetingModel` SQLModel table entity),
  `persistence/mappers.py` (`to_record`, `to_model`),
  `persistence/sqlmodel_persistence.py` (`SqlModelPersistence`, the adapter that
  implements `PersistencePort`), `persistence/alembic.ini`, and
  `persistence/migrations/` with `env.py` and `versions/0001_initial.py`.
- **adapters** (one module per adapter, one port each):
  `adapters/json_file_locale.py`, `adapters/memory_locale.py`,
  `adapters/file_store.py` (atomic writes), `adapters/memory_store.py`,
  `adapters/env_file_secrets.py`, `adapters/vault_shape_secrets.py` (KV-v2-shaped
  JSON file, no network, audited denials), `adapters/file_object_store.py`,
  `adapters/memory_object_store.py`, `adapters/sqlite_sql.py`,
  `adapters/hmac_jwt_verifier.py` (HS256 only), `adapters/system_clock.py`,
  `adapters/fixture_completion.py`, `adapters/http_completion.py` (`urllib`).
- **inbound adapters**: `inbound/cli.py` (argument parsing, error to exit code) and
  `inbound/api.py` (FastAPI `create_app`, `ApiDeps`, Pydantic request/response
  schemas and the `AppError` to HTTP status mapping).
- **composition root**: `composition.py` (the only module that reads the
  environment); `__main__.py` delegates to it and `api_main()` / `serve_api()`
  start the API.
- **bundles**: `locales/en.json`, `locales/es.json`.

![Class: python-template persistence and API adapters](docs/diagrams/architecture.drawio.svg)

`PersistencePort` is the ORM-neutral outbound contract; `GreetingRecord` is its
abstraction type. `SqlModelPersistence` maps it to and from the `GreetingModel`
SQLModel entity through `persistence/mappers.py`. Alembic owns the schema under
`persistence/migrations/`; FastAPI is an inbound adapter that calls
`GreetingService` and can be replaced by Flask or another framework without
changing core, ports, mappers or the persistence adapter.

## Request and data flow

![Sequence: POST /greetings and GET /greetings/{record_id} through PersistencePort](docs/diagrams/persistence-flow.drawio.svg)

`POST /greetings` with `{"name": "Ada", "locale": "es"}`:

1. FastAPI validates the JSON body (`GreetingRequest`) and calls
   `GreetingService.create(name, locale)`.
2. `GreetingService` cleans the name (`core.greeter.clean_name`), negotiates a
   locale through `LocalePort.negotiate` and renders the greeting through
   `LocalePort.translate`. `locale` in the request is a preference; when omitted
   the service uses `APP_LOCALE`, `LC_ALL` and `LANG` from the composition root.
3. `GreetingService` calls `PersistencePort.save(GreetingRecord(...))`.
   `SqlModelPersistence` maps the record to `GreetingModel`, inserts and commits in
   a SQLModel session, and maps the row back with its assigned id.
4. FastAPI returns `201` with `GreetingResponse`: `id`, `locale`, `name`,
   `greeting`.

Error paths:

- Blank name: `clean_name` raises `BlankNameError` (exit code 2, key
  `error.blank_name`); FastAPI maps exit code 2 to `422`
  `{"detail": "error.blank_name"}`.
- Missing fields or malformed JSON: FastAPI returns `422` with its validation
  error body.
- Unknown id: `GreetingService.get` returns `None`; FastAPI returns `404`
  `{"detail": "error.not_found"}`.
- Persistence failure (for example an unmigrated database): `SqlModelPersistence`
  wraps SQLAlchemy errors as `MissingError("error.database_unreachable")` (exit
  code 3); FastAPI maps exit code 3 to `503`
  `{"detail": "error.database_unreachable"}`. No stack trace is returned.
- Denied errors (exit code 4) map to `403` with `{"detail": "<error key>"}`.

## Quickstart

Prerequisites: Python 3.15 and `uv` (the repository pins dependencies in
`uv.lock`).

```sh
uv sync
uv run python-template greet --name World               # Hello, World!
uv run python-template greet --name World --lang es     # ¡Hola, World!
STORE_ROOT=/tmp/store uv run python-template store put notes/a hello
STORE_ROOT=/tmp/store uv run python-template store get notes/a
```

Commands (every leaf command accepts `--lang TAG`):

| Command | Port |
|---|---|
| `greet --name N` | LocalePort |
| `store put KEY VALUE`, `store get KEY`, `store delete KEY`, `store list [PREFIX]` | StorePort |
| `secret check NAME` (prints the masked value only) | SecretsPort |
| `object put BUCKET KEY BODY [--content-type CT]`, `object get BUCKET KEY` | ObjectStorePort |
| `sql exec SQL [PARAM ...]`, `sql query SQL [PARAM ...]` | SqlPort |
| `token verify TOKEN` | TokenVerifierPort, ClockPort, SecretsPort |
| `complete --prompt P [--model M] [--max-tokens N]` | CompletionPort |

CLI exit codes: `0` success, `2` bad input, `3` missing resource or dependency,
`4` compliance refusal (denied secret path, rejected token). Error messages never
contain a secret value.

### API, migrations and environment

```sh
uv sync
uv run alembic -c persistence/alembic.ini -x url=sqlite:///./app.db upgrade head
DATABASE_URL=sqlite:///./app.db uv run python-template-api
```

In another terminal:

```sh
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/greetings \
  -H 'Content-Type: application/json' \
  -d '{"name":"Ada","locale":"es"}'
# {"id":1,"locale":"es","name":"Ada","greeting":"¡Hola, Ada!"}
curl -s http://127.0.0.1:8000/greetings/1
curl -s http://127.0.0.1:8000/greetings
```

Endpoints (`inbound/api.py`):

| Method and path | Behaviour |
|---|---|
| `GET /health` | `200 {"status":"ok"}` |
| `POST /greetings` | create and persist; `201 GreetingResponse`; `422` on invalid input |
| `GET /greetings/{record_id}` | `200 GreetingResponse`; `404 {"detail":"error.not_found"}` |
| `GET /greetings` | `200` list ordered by id |

`python-template-api` exits with `3` and prints
`error: missing configuration: DATABASE_URL` when `DATABASE_URL` is unset, exits
with `2` and prints `error: invalid configuration: API_PORT` when `API_PORT` is
not an integer, and serves on `127.0.0.1` with that port.

Migrations:

```sh
uv run alembic -c persistence/alembic.ini -x url=sqlite:///./app.db upgrade head
uv run alembic -c persistence/alembic.ini -x url=sqlite:///./app.db current
uv run alembic -c persistence/alembic.ini -x url=sqlite:///./app.db downgrade base
```

`persistence/migrations/env.py` uses SQLModel metadata as `target_metadata` and
accepts `-x url=...` to override `sqlalchemy.url`. The schema is created only by
Alembic migrations; `create_all` is used only in unit/component tests of the
in-memory adapter, never by the application or API startup.

Configuration is read from the environment only by the composition root; the
variable names are listed in `.env.example`:

| Variable | Meaning |
|---|---|
| `APP_LOCALE`, then `LC_ALL`, then `LANG` | preferred language (`--lang` or the API request `locale` wins) |
| `LOCALE_BACKEND` | `file` (default) or `memory` (embedded English) |
| `LOCALE_DIR` | bundle directory (default: the shipped `locales/`) |
| `STORE_BACKEND`, `STORE_ROOT` | `file` (default) or `memory`; file-store root |
| `SECRETS_BACKEND`, `SECRETS_FILE`, `SECRETS_ALLOWED_PATHS` | `envfile` (default) or `vault-shape`; secrets file; comma list of allowed vault paths |
| `OBJECT_BACKEND`, `OBJECT_ROOT` | `file` (default) or `memory`; object-store root |
| `SQL_DATABASE` | SQLite database file for the CLI `sql` commands |
| `TOKEN_SECRET_NAME`, `TOKEN_ISSUER`, `TOKEN_AUDIENCE` | HS256 key name in the secrets backend; expected `iss` and `aud` |
| `COMPLETION_BACKEND`, `COMPLETION_FIXTURE`, `COMPLETION_URL`, `COMPLETION_TIMEOUT` | `fixture` (default) or `http`; JSONL transcript; endpoint; timeout in seconds |
| `DATABASE_URL` | SQLAlchemy URL for the API and Alembic, for example `sqlite:///./app.db` |
| `API_PORT` | API port on `127.0.0.1` (default `8000`) |

Memory backends live as long as the process.

## Tests and gates

One command per tier:

```sh
uv run pytest tests/unit        # unit: core, ports, application, persistence, adapters
uv run pytest tests/component   # component: CLI and API with fakes at the ports
uv run pytest tests/live        # live: real file system, sqlite, Alembic, local HTTP server
uv run pytest tests/e2e         # e2e: real composition root main(argv), API and subprocess smoke
```

Scenario IDs `UC-PY-01`, `UC-PY-N1`, `UC-PY-<PORT>-01` / `UC-PY-<PORT>-N1`
(`PORT` in I18N, STORE, SECRETS, OBJ, SQL, TOKEN, LLM), `UC-PY-PERSIST-*` and
`UC-PY-API-*` appear in test names or docstrings.

Gates (same commands as `.github/workflows/ci.yml` on `ubuntu-26.04` with Python
3.15):

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src tests scripts
uv run coverage run --source=src/python_template/core,src/python_template/ports,src/python_template/application,src/python_template/persistence,src/python_template/adapters -m pytest tests/unit
uv run coverage report                     # 100 % line + branch, unit tier alone
uv run coverage run -m pytest tests/e2e
uv run coverage report                     # 100 % line + branch over src, e2e tier alone
uv run pytest tests/component tests/live
uv run python scripts/mutation.py          # 100 % mutation score, unit + component tests
uv run python scripts/check_arch.py        # layer/ORM boundaries and no relative imports
bash scripts/check_secrets.sh              # secret and absolute-path findings: 0
uv run python scripts/check_readme.py      # README sections, links, diagram sources/exports
```

The mutation gate mutates `core`, `ports`, `application`, `persistence` and
`adapters` with the `tests/unit` and `tests/component` suites together as killing
tests. E2e coverage is 100 % line + branch over the whole package, measured by the
e2e run alone; e2e mutation is not run.

`scripts/mutation.py` runs mutmut in a temporary copy and deletes it afterwards.
A plain `uv run mutmut run` uses the default table in `pyproject.toml` (unit and
component suites) and writes `mutants/` (gitignored); delete it before publishing
a repository created from this template.

## Extension recipe

To add a Flask (or other framework) inbound adapter without touching core, ports,
application, mappers or persistence:

1. Add the new framework as a dependency in `pyproject.toml` only if you need it
   at runtime; Flask is not a dependency of this template.
2. Create `src/python_template/inbound/flask_api.py` with `create_app(service:
   GreetingService)` routes that call `service.create(name, locale)`,
   `service.get(record_id)` and `service.list()`. Translate `AppError.exit_code`
   (`2 -> 422`, `3 -> 503`, `4 -> 403`) to JSON `{"detail": error.key}` exactly
   like `inbound/api.py`, and return `404 {"detail": "error.not_found"}` for a
   missing record.
3. Add a runner in `composition.py` that builds `GreetingService` with
   `build_greetings(env)` and starts the new app; keep `serve_api` for FastAPI.
   The architecture gate already allows `inbound/` to import `application/` and
   `core/`; extend `ALLOWED` in `scripts/check_arch.py` only if you add a new
   layer.
4. Add component tests next to `tests/component/test_persistence_api.py` using the
   same fake `MemoryPersistence` and `MemoryLocale`, including positive requests,
   `422`, `404`, `503` and the `GET /health` contract.

To swap the database provider or persistence adapter:

1. **Same SQLModel adapter, different SQLAlchemy URL**: install the driver you
   need, export `DATABASE_URL` (for example a PostgreSQL SQLAlchemy URL), and run
   `uv run alembic -c persistence/alembic.ini -x url="$DATABASE_URL" upgrade head`.
   The migration in `persistence/migrations/versions/0001_initial.py` uses only
   portable SQLAlchemy column types. No application code changes are needed.
2. **Different persistence technology**: create
   `src/python_template/persistence/<name>_persistence.py` implementing
   `save`, `get` and `list` with `GreetingRecord` from
   `ports/persistence_port.py`, add a contract test that runs the same assertions
   as `tests/component/test_persistence_api.py` against it (positive and
   negative), and replace `SqlModelPersistence(engine)` in
   `composition.build_greetings`. Keep `PersistencePort` unchanged.

To add a use case, entity, route or migration:

1. Put framework-free rules in `core/` and orchestrate them in
   `application/` through ports only.
2. Add an outbound port under `ports/` if you need a new capability, then an
   adapter under `adapters/` or `persistence/`, and wire it in `composition.py`.
3. Add the SQLModel table entity in `persistence/models.py`, mappings in
   `persistence/mappers.py`, and a migration:
   `uv run alembic -c persistence/alembic.ini -x url=sqlite:///./app.db revision -m "describe change"`
   then edit the generated file under `persistence/migrations/versions/` and
   test `upgrade head` followed by `downgrade -1` in `tests/live/`.
4. Add the route and Pydantic schemas in `inbound/api.py`, map domain errors
   through the existing `AppError` handler, and add positive and negative tests in
   component, live and e2e tiers.

## Use recommendations

- Use this template for small-to-medium Python services or CLIs that need a clean
  hexagonal boundary, strict typing, migrations and measurable quality gates.
- Do not use it as a drop-in production deployment: the API binds to
  `127.0.0.1`, has no authentication middleware, and uses SQLite by default. Put
  it behind your ingress/auth layer and a production database configuration when
  you deploy it.
- Keep domain rules in `core/` and application orchestration in `application/`;
  never import SQLModel, SQLAlchemy or FastAPI from `core/`, `ports/` or
  `application/`.
- Define a port before adding an external dependency; add one adapter module per
  port and wire it only in `composition.py`.
- Use Alembic migrations for every schema change; do not call `SQLModel.metadata
  .create_all` in application or API startup.
- Keep secrets in `SecretsPort`; never put credentials in committed
  `DATABASE_URL` examples or commit `.env` files. Use `.env.example` for names.
- Workflow order: add/change tests and migration, run the tier commands, then the
  full gate list before committing.

## Troubleshooting

- `error: missing configuration: DATABASE_URL` on API start: export `DATABASE_URL`
  before running `uv run python-template-api`.
- `error: invalid configuration: API_PORT`: set `API_PORT` to an integer.
- API returns `503 {"detail":"error.database_unreachable"}`: the database is not
  migrated or unreachable; run
  `uv run alembic -c persistence/alembic.ini -x url=sqlite:///./app.db upgrade head`.
  Run Alembic from the repository root (or pass `-c persistence/alembic.ini`) so
  the configuration path is found.
- `FAILED: Path doesn't exist: migrations`: use the shipped configuration file
  with `-c persistence/alembic.ini`; its `script_location` resolves relative to
  the ini file.
- `422` on `POST /greetings`: the name is blank (`{"detail":"error.blank_name"}`)
  or required fields are missing (FastAPI validation body).
- `404` on `GET /greetings/{id}`: no persisted record has that id
  (`{"detail":"error.not_found"}`).
- `error: secret not found` or `error: secret path denied`: check
  `SECRETS_FILE`, `SECRETS_BACKEND` and `SECRETS_ALLOWED_PATHS`; CLI secret
  denials exit `4`.
- Architecture gate reports a violation: move ORM/framework imports out of
  `core/`, `ports/` or `application/` into `adapters/`, `persistence/`,
  `inbound/` or `composition.py`.
- `mypy --strict` or `ruff` fails after adding a dependency: run `uv sync` and fix
  imports/types in the adapter layer, not by weakening `pyproject.toml`.
- `check_readme.py` reports `stale export`: re-export the diagram with
  `drawio -x -f svg -e --normalize -o docs/diagrams/<name>.drawio.svg docs/diagrams/<name>.drawio`.

## License

Apache License 2.0. See [LICENSE](LICENSE).
