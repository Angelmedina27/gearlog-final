# GearLog

A Django web app where each user keeps a private garage of vehicles, aftermarket parts, maintenance logs, receipts and build budgets.

## Stack

- Python / Django, SQLite
- Package manager: **uv**; linting and formatting: Ruff
- Server-rendered templates, Tailwind CSS + DaisyUI compiled via django-tailwind-cli (not a CDN), HTMX for in-page interactions
- Django REST Framework with token auth for the internal API
- Tests: pytest + pytest-django
- VIN data: NHTSA vPIC `DecodeVinValues` (free, no API key)

## Commands (verified in Phase 1)

- Run app + Tailwind watcher: `uv run python manage.py tailwind runserver`
- One-off CSS build: `uv run python manage.py tailwind build`
- Migrate: `uv run python manage.py migrate`
- Tests: `uv run pytest`
- Lint / format: `uv run ruff check .` and `uv run ruff format .` (CI-style: `ruff format --check .`)
- Sanity: `uv run python manage.py check` and `uv run python manage.py makemigrations --check --dry-run`
- Windows: set `PYTHONIOENCODING=utf-8` before `tailwind` commands (its output has emoji).
- API demo (dev server running): `uv run python scripts/api_demo.py --username <you>` (`--token`, `--vehicle <id>`, `--cleanup` optional)

## Project layout

- `config/` — Django settings and root URLs
- `accounts/`, `garage/`, `api/` — the three apps; tests live in each app's `tests/` package
- `templates/` — project-level templates (`base.html`, `registration/`, `garage/`, `partials/`)
- `assets/js/` — vendored static JS (`htmx.min.js`); `assets/css/tailwind.css` is a build output, not committed
- `scripts/api_demo.py` — stdlib-only API demo script (tested against `live_server` in `api/tests/test_demo_script.py`)

## Architecture decisions (from the PRD)

- Three apps: `accounts` (custom user, auth), `garage` (domain features), `api` (DRF).
- Custom `AbstractUser` user model from the first migration.
- Every query is scoped to the requesting user; another user's record returns **404, never 403**, in both web views and the API.
- Part status changes go only through `Part.change_status()` and one transition table; status is never edited via general forms or serializers.
- Budget figures come from one shared calculation used by the web page, HTMX fragments and the API; computed live, never stored.
- Money is `Decimal` (2 places), never float, never negative.
- VIN decoding lives in an isolated service module so it can be tested with HTTP mocked.
- Receipt files are served only through ownership-checked views, never direct media URLs.

## Internal API rules (`api/`)

- Token auth only (`TokenAuthentication` + `IsAuthenticated`): no or bad token → 401; a session login does not open the API. Tokens come from `POST /api/token/`.
- Vehicles, parts and maintenance logs are full read/write viewsets; tags are read-only (admin-managed). Querysets are filtered by `owner` / `vehicle__owner`, so other users' records are 404 for read, update, delete and actions.
- Writes use the same rules as the web forms:
  - A vehicle's owner is set from the token in `perform_create`, never from the request body; `owner` is never serialized.
  - VINs are uppercased, checked with `garage.forms.VIN_PATTERN` and must be unique in the caller's garage (the vehicle itself excluded on update).
  - `vehicle` on parts and logs is `OwnVehicleField`: only the caller's vehicle IDs are valid; anyone else's gets the same 400 as a nonexistent ID.
  - Negative prices, costs and budgets are rejected via the model validators.
- Part `status` and `replaces` are read-only in `PartSerializer`; values sent in create/update are ignored. Status changes only via `POST /api/parts/<pk>/status/` (`{"status": "<target>"}`), which calls `change_status()` and maps its `ValidationError` to a 400 under `status`. `replaces` is set only by the website's "Create replacement".
- `GET /api/vehicles/<pk>/budget/` returns budget, spent, committed, planned, available_now and after_plans from `garage.budget.budget_for()` as 2-decimal strings; the three budget-dependent figures are `null` when no budget is set. Don't add budget math to the API.
- Receipts are never exposed in API responses (no file paths, no upload).
- Shared API test fixtures live in `api/tests/conftest.py` (`api_client`, `owner`, `other_user`) and `api/tests/helpers.py` (`make_garage`, `as_user`).

## References

- PRD: `prd/gearlog.md`
- Implementation plan: `plans/gearlog.md`
- UI prototypes: `prototypes/` (CDN Tailwind; prototype-only panels are not product features)
- vPIC research: `docs/research/vin-api.md`
