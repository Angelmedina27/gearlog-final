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

## Project layout

- `config/` — Django settings and root URLs
- `accounts/`, `garage/`, `api/` — the three apps; tests live in each app's `tests/` package
- `templates/` — project-level templates (`base.html`, `registration/`, `garage/`, `partials/`)
- `assets/js/` — vendored static JS (`htmx.min.js`); `assets/css/tailwind.css` is a build output, not committed

## Architecture decisions (from the PRD)

- Three apps: `accounts` (custom user, auth), `garage` (domain features), `api` (DRF).
- Custom `AbstractUser` user model from the first migration.
- Every query is scoped to the requesting user; another user's record returns **404, never 403**, in both web views and the API.
- Part status changes go only through `Part.change_status()` and one transition table; status is never edited via general forms or serializers.
- Budget figures come from one shared calculation used by the web page, HTMX fragments and the API; computed live, never stored.
- Money is `Decimal` (2 places), never float, never negative.
- VIN decoding lives in an isolated service module so it can be tested with HTTP mocked.
- Receipt files are served only through ownership-checked views, never direct media URLs.

## References

- PRD: `prd/gearlog.md`
- Implementation plan: `plans/gearlog.md`
- UI prototypes: `prototypes/` (CDN Tailwind; prototype-only panels are not product features)
- vPIC research: `docs/research/vin-api.md`
