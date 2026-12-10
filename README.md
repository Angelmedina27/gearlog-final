# GearLog

GearLog is a Django web app for tracking vehicle maintenance and performance builds. Each user keeps a private garage of vehicles. For every vehicle they log aftermarket parts and routine maintenance, attach receipt photos or PDFs, and track spending against an optional build budget.

## Features

- **Accounts and privacy.** Users register, log in and log out with a username and password. Every vehicle, part, maintenance log and receipt is scoped to its owner. Asking for someone else's record returns **404**, on the website and in the API.
- **VIN decoding.** A vehicle is added by entering its 17-character VIN. The **Decode VIN** button fills in year, make, model and engine details from the free NHTSA vPIC service. If the lookup fails, the user types the details by hand. A VIN can appear only once in a user's garage.
- **Aftermarket parts** with category tags (Engine, Drivetrain, Suspension, Electrical, Brakes, Interior). Each part moves through a fixed set of statuses:

  | From | Allowed moves |
  | --- | --- |
  | Planned | → Ordered ("Order"), → Installed ("Install (bought in-store)") |
  | Ordered | → Installed ("Install"), → Planned ("Cancel order") |
  | Installed | → Needs Replacement ("Flag: needs replacement") |
  | Needs Replacement | → Installed ("Resolve") |

  A part that needs replacement can get a **Create replacement**. This makes a new Planned part linked to the original, with the same name, price and tags.
- **Build budget.** Each vehicle can have an optional budget, and its figures are recalculated from the parts on every view:
  - **Spent** = Installed + Needs Replacement
  - **Committed** = Ordered
  - **Planned** = Planned
  - **Available now** = Budget − Spent − Committed
  - **After plans** = Available now − Planned

  The vehicle page has a stacked bar, the formula with the current numbers filled in, and one alert: over budget, planned parts would go over, or less than 10% left. A status change that would go over budget asks for confirmation but is never blocked. Maintenance costs never count toward the budget; they are shown as a separate total.
- **Routine maintenance logs** with service, date, mileage, cost, notes and tags.
- **Receipts.** Each part and each maintenance log can have one optional receipt: JPG, PNG, GIF, WEBP or PDF, up to 5 MB. The file type is checked from both the extension and the file contents. Receipts are served only through views that check ownership, never from a public media URL. A file is removed from disk when it is replaced, cleared, or its record is deleted.
- **History page** (`/history/`) lists parts or service logs across the whole garage. It has keyword search, filters by vehicle, status and tag, five sort orders, and 10 rows per page. All filter state is kept in the URL, and HTMX updates the table without reloading the page.
- **Internal REST API** with token authentication, following the same ownership and validation rules as the website (see [API](#internal-api)).

## Tech stack

- Python 3.14+, Django 6.1, SQLite
- [uv](https://docs.astral.sh/uv/) for dependencies, [Ruff](https://docs.astral.sh/ruff/) for linting and formatting
- Server-rendered templates with Tailwind CSS + DaisyUI, compiled locally by [django-tailwind-cli](https://django-tailwind-cli.rtfd.io/) (no CDN)
- HTMX, served from the project's own static files (`assets/js/htmx.min.js`)
- Django REST Framework with token auth
- pytest + pytest-django

## Getting started

Prerequisites: [uv](https://docs.astral.sh/uv/getting-started/installation/). uv installs the right Python version if it is missing.

```bash
# 1. Install dependencies (creates .venv)
uv sync

# 2. Create the database (this also adds the default tags)
uv run python manage.py migrate

# 3. Optional: create an admin account for managing tags
uv run python manage.py createsuperuser

# 4. Run the dev server and the Tailwind watcher together
uv run python manage.py tailwind runserver
```

Open <http://127.0.0.1:8000/>, register an account and add your first vehicle.

On Windows, set `PYTHONIOENCODING=utf-8` before running any `tailwind` command, because its output contains emoji:

```powershell
$env:PYTHONIOENCODING = "utf-8"
```

The Tailwind CLI binary is downloaded on first run. `assets/css/tailwind.css` is a build output and is not committed. To build it once without the watcher, run `uv run python manage.py tailwind build`.

To try VIN decoding, use `1HGCM82693A004176`, a valid VIN that decodes to a 2003 Honda Accord. Decoding needs internet access. Without it, the form falls back to manual entry.

## Development commands

| Task | Command |
| --- | --- |
| Run app + Tailwind watcher | `uv run python manage.py tailwind runserver` |
| Build CSS once | `uv run python manage.py tailwind build` |
| Apply migrations | `uv run python manage.py migrate` |
| Run tests | `uv run pytest` |
| Lint | `uv run ruff check .` |
| Format (or check only) | `uv run ruff format .` / `uv run ruff format --check .` |
| Django system check | `uv run python manage.py check` |
| Check for missing migrations | `uv run python manage.py makemigrations --check --dry-run` |

## Internal API

The API lives under `/api/`. It accepts **token authentication only**: a request with no token or a bad one gets `401`, and being logged in on the website does not open the API.

Get a token:

```bash
curl -X POST http://127.0.0.1:8000/api/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "you", "password": "..."}'
# {"token": "abc123..."}
```

Then send `Authorization: Token <token>` with every request.

| Endpoint | Methods | Notes |
| --- | --- | --- |
| `/api/vehicles/` | GET, POST | Owner comes from the token. VINs are uppercased, validated and must be unique in your garage. |
| `/api/vehicles/<id>/` | GET, PUT, PATCH, DELETE | |
| `/api/vehicles/<id>/budget/` | GET | `budget`, `spent`, `committed`, `planned`, `available_now`, `after_plans` as 2-decimal strings. The last two are `null` when no budget is set. |
| `/api/parts/` | GET, POST | `vehicle` must be one of your vehicle IDs. `status` and `replaces` are read-only. |
| `/api/parts/<id>/` | GET, PUT, PATCH, DELETE | |
| `/api/parts/<id>/status/` | POST | `{"status": "ordered"}`. Disallowed moves return `400`. |
| `/api/maintenance-logs/` | GET, POST | |
| `/api/maintenance-logs/<id>/` | GET, PUT, PATCH, DELETE | |
| `/api/tags/` | GET | Read-only. Tags are managed in the Django admin. |

Other users' records return `404` for every method. Negative prices, costs and budgets are rejected. Receipts are not available through the API.

### API demo script

`scripts/api_demo.py` uses only the Python standard library. It gets a token, lists your vehicles, adds a part, orders it, shows that a disallowed status change is rejected, and prints the vehicle's budget. Start the dev server first, then run:

```bash
uv run python scripts/api_demo.py --username <you>
```

The script asks for your password, or reads it from `GEARLOG_PASSWORD`. Options:

- `--token <token>` (or `GEARLOG_TOKEN`) skips the password.
- `--vehicle <id>` picks a vehicle; the default is your first one.
- `--name` and `--price` set the demo part.
- `--base-url` points at another server; the default is `http://127.0.0.1:8000`.
- `--cleanup` deletes the demo part at the end. Without it, the part stays in your garage so you can see it on the website.

## Project layout

```
config/        Django settings and root URLs
accounts/      Custom user model, registration, login/logout
garage/        Vehicles, parts, maintenance, tags, receipts, history page
  budget.py    The single budget calculation (web page, HTMX fragments and API)
  history.py   History page search, filter, sort and pagination
  receipts.py  Receipt validation, storage paths and file cleanup
  vin.py       NHTSA vPIC VIN decoding service
api/           DRF serializers, viewsets and URLs
templates/     base.html, registration/, garage/ pages, partials/ (HTMX fragments)
assets/        Static files: vendored htmx.min.js; tailwind.css is generated
scripts/       api_demo.py
prd/           Product requirements document
plans/         Phased implementation plan
prototypes/    HTML UI prototypes (CDN Tailwind; for design reference only)
docs/research/ NHTSA vPIC research notes
```

Tests are in each app's `tests/` package. API test fixtures are in `api/tests/conftest.py` and `api/tests/helpers.py`.

## Design notes

- **Ownership.** Every query is filtered by the logged-in user (`owner`, or `vehicle__owner` for parts and logs). Another user's record returns 404, so its existence is never confirmed.
- **Status changes** happen only through `Part.change_status()`, which checks the move against `Part.TRANSITIONS`. Status cannot be set through the regular edit forms or API serializers.
- **Budget figures** come only from `garage.budget.budget_for()`. They are calculated from the parts on every request and never stored, so the vehicle page, the HTMX fragments and the API always show the same numbers.
- **Money** is stored as `Decimal` with 2 decimal places. It is never a float and never negative.
- **Deleting** a vehicle also deletes its parts and maintenance logs, and their receipt files. Deleting an original part keeps its replacement and removes the link. Receipt files are deleted only after the database change commits, so a rolled-back delete keeps the file.
- **VIN lookups** use only the NHTSA vPIC `DecodeVinValues` endpoint, which needs no API key. vPIC answers HTTP 200 even for bad VINs, so success is judged from the response body. Any failure falls back to manual entry.

See `prd/gearlog.md` for the full requirements and `plans/gearlog.md` for how the work was split into phases.

## Out of scope

This is a local development project. It has no production deployment settings: `DEBUG` is on and the secret key is a development key. There is no email login or password reset, no shared garages, no maintenance reminders and no exports. See the PRD for the full list.

## AI usage

`PROMPTS.md` logs the prompts and AI-assisted sessions used to build this project.
