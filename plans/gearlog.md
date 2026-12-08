# Plan: GearLog

> Source PRD: [prd/gearlog.md](../prd/gearlog.md) — GearLog: Personal Vehicle Maintenance & Build Tracker

## Architectural decisions

Durable decisions that apply across all phases:

- **Apps**:
  - `accounts` owns the custom user and authentication.
  - `garage` owns vehicles, parts, maintenance logs, tags, receipts, budget logic, VIN decoding and the history page.
  - `api` owns the DRF serializers, viewsets and token auth.
- **URLs**: app-namespaced (`accounts:`, `garage:`, `api:`), using integer primary keys (no slugs).
  - Accounts: `/accounts/register/`, `/accounts/login/`, `/accounts/logout/` (POST).
  - Garage: `/` redirects to `/vehicles/`.
  - Vehicles: `/vehicles/`, `/vehicles/new/`, `/vehicles/decode-vin/` (HTMX POST), `/vehicles/<pk>/`, `/vehicles/<pk>/edit/`, `/vehicles/<pk>/delete/`.
  - Parts: `/vehicles/<pk>/parts/new/`, `/parts/<pk>/edit/`, `/parts/<pk>/delete/`, `/parts/<pk>/status/` (POST), `/parts/<pk>/price/` (POST), `/parts/<pk>/replacement/` (POST), `/parts/<pk>/receipt/`.
  - Maintenance: `/vehicles/<pk>/maintenance/new/`, `/maintenance/<pk>/edit/`, `/maintenance/<pk>/delete/`, `/maintenance/<pk>/receipt/`.
  - History: `/history/`, with all state in GET query parameters.
  - API: `/api/token/`, `/api/vehicles/`, `/api/vehicles/<pk>/budget/`, `/api/parts/`, `/api/parts/<pk>/status/`, `/api/maintenance-logs/`, `/api/tags/`.
- **Models**:
  - `User` is a custom `AbstractUser` and is part of the first migration.
  - `Tag` is global, has a unique name and is managed only in the admin.
  - `Vehicle` → `User` (FK, cascade). It has a unique constraint on (owner, VIN) and an optional decimal budget.
  - `Part` → `Vehicle` (FK, cascade), with M2M to `Tag` and a nullable self-FK `replaces` (set null). It has a decimal `price`, a status choice that defaults to Planned, and an optional receipt.
  - `MaintenanceLog` → `Vehicle` (FK, cascade), with M2M to `Tag`, a decimal cost, mileage and an optional receipt.
  - Money is always stored as `Decimal` with 2 decimal places and can't be negative.
- **Auth and ownership**:
  - Every web view requires login.
  - Every queryset is scoped to `request.user`; parts and logs are scoped through their vehicle's owner.
  - A record the user doesn't own returns **404** in both the web views and the API.
  - The API uses DRF token authentication.
- **Status rules**: one transition table, enforced only through `Part.change_status()`. Status is never edited through the general part forms or serializers.
- **Budget rules**: one budget calculation, shared by the vehicle page, HTMX fragments and the API.
  - Spent = Installed + Needs Replacement
  - Committed = Ordered
  - Planned = Planned
  - Available now = Budget − Spent − Committed
  - After plans = Available now − Planned
  - Warnings only, never a hard block.
- **Stack**: uv, SQLite, Tailwind + DaisyUI via django-tailwind-cli, HTMX, Ruff, pytest + pytest-django. VIN data comes from NHTSA vPIC `DecodeVinValues`.

---

## Phase 1: Project setup and accounts

**User stories**: 1, 2, 3, 4

### What to build

Set up the Django project with uv. Add the `accounts`, `garage` and `api` apps, and make the custom `User` part of the first migration. Add a base layout with Tailwind and DaisyUI (built with django-tailwind-cli) and HTMX, with a navbar whose links change depending on whether the user is logged in. Build username/password registration, login and logout. Add a placeholder garage page at `/vehicles/` that requires login, with `/` redirecting to it. Configure Ruff and pytest.

### Acceptance criteria

- [ ] `uv run` starts the dev server, and Tailwind styles build through django-tailwind-cli.
- [ ] `AUTH_USER_MODEL` points to the custom `AbstractUser`, which is in the first migration.
- [ ] A visitor can register, gets logged in, and lands on the garage page.
- [ ] Login and logout work, and logout is POST-only.
- [ ] An anonymous request to `/vehicles/` redirects to login with `next` set.
- [ ] `ruff check` and `ruff format --check` pass, and pytest runs the registration, login, logout and redirect tests.

---

## Phase 2: Vehicles with manual entry

**User stories**: 5, 6, 7, 11, 12, 13, 14, 16, 17

### What to build

Add the `Vehicle` model and owner-scoped list, create, detail, edit and delete pages. The user enters the VIN, year, make, model, optional engine details, nickname and optional budget by hand. The VIN is uppercased and checked for 17 characters with no I, O or Q. The same VIN can't be added twice to one user's garage, but different users may own the same VIN. Deleting goes through a confirmation page. The detail page is a simple header for now.

### Acceptance criteria

- [ ] A user can create, view, edit and delete their own vehicles.
- [ ] A VIN with the wrong length or illegal characters gives a form error.
- [ ] A duplicate VIN in the same garage gives a clear form error and isn't enforced only at the database level. The same VIN under another user is allowed.
- [ ] Another user's vehicle returns 404 on the detail, edit and delete pages.
- [ ] The vehicle list shows only the current user's vehicles.
- [ ] Deleting requires the confirmation page; a GET request never deletes.
- [ ] Tests cover validation, uniqueness per owner, and cross-user 404s.

---

## Phase 3: VIN decode (NHTSA vPIC)

**User stories**: 8, 9, 10

### What to build

Add a "Decode VIN" button to the vehicle form. It posts the VIN with HTMX to `/vehicles/decode-vin/`, which calls the VIN-decoding service and sends back a re-rendered form fragment. The service calls vPIC `DecodeVinValues` with `format=json` and about a 5-second timeout. A lookup succeeds only when `ErrorCode` (a comma-separated list) contains 0 and `ModelYear`, `Make` and `Model` are all non-empty. It maps `ModelYear`, `Make` and `Model`, plus the optional engine fields `DisplacementL`, `EngineCylinders` and `EngineModel`. Any failure shows a message and leaves the manual fields editable. The decode view saves nothing.

### Acceptance criteria

- [ ] Decoding a valid VIN fills year, make, model and engine fields without a page reload, and the values stay editable before saving.
- [ ] A network error, timeout, non-200 response, non-zero `ErrorCode` or empty core field shows a fallback message and the manual form.
- [ ] The decode endpoint requires login and creates no records.
- [ ] Tests mock the HTTP call. They use `1HGCM82693A004176` for the success case, and `1HGCM82633A004176` (error code 1) and a junk VIN for the failure cases.

---

## Phase 4: Parts and tags

**User stories**: 15 (partial), 18, 19, 20, 21, 22, 34, 35, 36

### What to build

Add the `Tag` model, registered in the admin and seeded with Engine, Drivetrain, Suspension, Electrical, Brakes and Interior. Add the `Part` model. On the vehicle detail page, the user can add a part with name, price, tags and notes; new parts always start as Planned. The parts table shows tag badges and a colored status badge, and is sorted by status order, then by when the part was created. Inline price editing posts to `/parts/<pk>/price/` with HTMX. Users can edit a part's details (not its status) and delete a part through a confirmation page.

### Acceptance criteria

- [ ] Tags are seeded with a data migration and can be managed only through the admin.
- [ ] A new part is always saved as Planned, and the part forms have no status field.
- [ ] Inline price edits save and re-render the row, and negative prices are rejected.
- [ ] Each status has its own consistent badge color.
- [ ] Parts on another user's vehicle return 404 for create, edit, price and delete.
- [ ] Tests cover part creation, the default status, price validation, tag assignment and ownership.

---

## Phase 5: Status changes

**User stories**: 23, 24, 25, 26, 27, 28, 29, 30

### What to build

Add the transition table and `Part.change_status()`:

- Planned → Ordered or Installed
- Ordered → Installed or Planned
- Installed → Needs Replacement
- Needs Replacement → Installed

Each part row shows only the buttons for its allowed transitions, with the agreed labels. They post to `/parts/<pk>/status/` with HTMX and re-render the row. A disallowed transition, for example from a stale page, is rejected with a clear message and nothing changes.

### Acceptance criteria

- [ ] Every allowed transition succeeds, and every disallowed pair raises a validation error.
- [ ] Each row shows exactly the allowed buttons for its current status.
- [ ] Posting a disallowed target status gives an error message and leaves the part unchanged.
- [ ] Status changes on another user's part return 404.
- [ ] Tests cover the full transition matrix.

---

## Phase 6: Build budget panel

**User stories**: 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55

### What to build

Add one shared budget calculation and a Build Budget card on the vehicle page. The card has:

- A budget field with a "No budget" option.
- Stat cards for Budget, Spent, Committed, Planned, Available now and After plans.
- A stacked bar showing Spent, Committed and Planned, with overflow in red.
- A formula line that spells out the current numbers.
- One alert, picked in this order: over budget, then "planned parts would put you over", then "less than 10% left".

With no budget set, the card shows only the three totals and never warns. Any part add, price edit, status change or delete re-renders the budget card together with the parts table. An Order or Install that would push Available now below zero first shows a "This goes over budget — Continue anyway" confirmation and then goes ahead. Planning a part never asks for confirmation.

### Acceptance criteria

- [ ] With a $1,000 budget and $700 installed, adding a $400 Planned part shows Available now $300, After plans −$100 and the planned-over warning.
- [ ] Ordering that part shows Committed $400, Available now −$100 and the over-budget alert.
- [ ] Installing it shows Spent $1,100 and Committed $0, and Available now stays at −$100.
- [ ] Editing an Installed part's price changes Spent and Available now right away.
- [ ] Needs Replacement parts count as Spent.
- [ ] With no budget, no Available figures and no alerts are shown.
- [ ] An over-budget Order or Install asks for confirmation but is never blocked; Planned never asks.
- [ ] Tests cover the budget calculation directly, including all three scenario cases, the price edit and the no-budget case.

---

## Phase 7: Create replacement

**User stories**: 31, 32, 33

### What to build

Add a "Create replacement" action to Needs Replacement parts. It posts to `/parts/<pk>/replacement/` and creates a new Planned part on the same vehicle, with the original's name, price and tags, linked through `replaces`. The original stays Needs Replacement. The action appears only while no replacement exists. Replacement rows show a "replaces #…" note. Deleting the original keeps the replacement and clears its link.

### Acceptance criteria

- [ ] Creating a replacement makes one linked Planned part and leaves the original unchanged.
- [ ] The action is hidden once a replacement exists, and a repeat POST doesn't create a second one.
- [ ] The action is rejected for parts that aren't Needs Replacement.
- [ ] The budget panel shows the replacement's price in Planned, while the original still counts as Spent.
- [ ] Deleting the original part keeps the replacement and sets its `replaces` link to null.
- [ ] Tests cover creation, the once-only rule, ownership and deleting the original.

---

## Phase 8: Routine maintenance

**User stories**: 56, 57, 58, 59, 60

### What to build

Add the `MaintenanceLog` model, with add, edit and delete (with confirmation) on the vehicle page. Each log has a service name, date, mileage, cost, notes and tags. A "Show routine maintenance" toggle reveals a section labelled "not in build budget". The section lists the logs newest first, shows the maintenance total, and shows an informational "Total vehicle spend = Build spent + Maintenance" line.

### Acceptance criteria

- [ ] A user can add, edit and delete their own maintenance logs, and another user's logs return 404.
- [ ] Adding, editing or deleting logs never changes any budget figure.
- [ ] The maintenance section is hidden by default and appears when toggled.
- [ ] The maintenance total and total vehicle spend are correct.
- [ ] Tests confirm that maintenance stays separate from the budget numbers.

---

## Phase 9: Receipts

**User stories**: 17 (cascade cleanup), 61, 62, 63, 64, 65, 66

### What to build

Add an optional receipt file to `Part` and `MaintenanceLog`. Image types and PDF are accepted, checked by extension and content, with a size limit. Receipts are served only through `/parts/<pk>/receipt/` and `/maintenance/<pk>/receipt/` after an ownership check, never from a public media URL. Users can replace or clear a receipt, and the old file is deleted. Deleting a record, including the cascade when a vehicle is deleted, removes its files through `post_delete` and `transaction.on_commit`. The vehicle delete confirmation page lists how many parts, logs and receipt files will be removed.

### Acceptance criteria

- [ ] Valid images and PDFs upload. Other file types and oversized files are rejected with a message.
- [ ] The owner can view and download a receipt, and another logged-in user gets a 404 for the same URL.
- [ ] Replacing or clearing a receipt deletes the old file from storage.
- [ ] Deleting a part, log or vehicle removes all related files after the delete is saved, and a delete that is rolled back keeps the files.
- [ ] The vehicle delete page shows the counts.
- [ ] Tests use a temporary media directory and cover validation, cross-user 404s and file cleanup.

---

## Phase 10: History page

**User stories**: 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80

### What to build

Add `/history/` as a single table (Layout 1) over all of the user's records. It has:

- A Parts/Service toggle with counts.
- Keyword search across name, notes, vehicle and tag names, with matches highlighted.
- Filters for vehicle and part status. The status filter is turned off and labelled n/a while viewing Service.
- Match-any tag pills.
- Sort options: newest, oldest, cost high to low, cost low to high, and name A to Z.
- Removable chips for active filters, and "Clear all".
- A line showing the number of matching records and their total cost.
- 10 rows per page.

Any filter, sort or toggle change goes back to page 1, and an out-of-range page jumps to the last page. The columns differ for Parts and Service, as described in the PRD, and receipt links go through the protected views. All state lives in GET query parameters. HTMX swaps the table region (keyword input waits briefly before searching) and updates the URL, and loading the same URL directly renders the full page.

### Acceptance criteria

- [ ] Only the current user's parts and logs appear.
- [ ] Each filter, the search and each sort option gives the right results. Tag pills match any selected tag.
- [ ] The status filter is ignored and turned off for Service.
- [ ] Pagination shows 10 rows per page, resets on filter changes, and clamps out-of-range pages.
- [ ] The count and total cover the whole filtered set, not just the current page. An empty result shows the empty-state message.
- [ ] Reloading or bookmarking a filtered URL reproduces the same view, and HTMX requests return only the table fragment.
- [ ] Tests cover search, each filter, sorting, pagination edge cases and ownership.

---

## Phase 11: API token auth and read access

**User stories**: 81, 82 (read), 83, 87

### What to build

Set up DRF token authentication, with tokens issued at `/api/token/`. Add read-only endpoints for vehicles, parts and maintenance logs, all limited to the token's user, plus a read-only list of the global tags. Records belonging to other users return 404. Unauthenticated requests are rejected.

### Acceptance criteria

- [ ] A valid username and password return a token, and requests without a token or with a bad one get 401.
- [ ] List and detail endpoints return only the caller's records, and other users' IDs return 404.
- [ ] Tags list the global set, and parts and logs show their tag IDs.
- [ ] Tests cover authentication, scoping and cross-user 404s.

---

## Phase 12: API writes, status action, budget endpoint and demo script

**User stories**: 82 (write), 84, 85, 86, 88

### What to build

Make the vehicle, part and maintenance log endpoints writable, with the same validation as the web forms:

- The VIN must be unique per owner.
- A part or log can only be attached to the caller's own vehicle.
- Prices and costs can't be negative.

`status` is read-only on part serializers. The only way to change status is the `/api/parts/<pk>/status/` action, which calls `change_status()` and returns 400 for disallowed transitions. Add a read-only `/api/vehicles/<pk>/budget/` action that returns the six budget figures from the shared calculation. Write a Python demo script that gets a token, lists vehicles, creates a part, moves its status forward and prints the budget.

### Acceptance criteria

- [ ] Create, update and delete work for the caller's own records, and attaching a record to another user's vehicle is rejected.
- [ ] Sending `status` in a part create or update doesn't change the status. The status action applies allowed transitions and returns 400 for disallowed ones.
- [ ] The budget endpoint matches the web panel for the $1,000 / $700 / $400 scenario, returns null Available figures when there's no budget, and returns 404 for another user's vehicle.
- [ ] The demo script runs against a local server and prints the expected output.
- [ ] Tests cover writes, the status action, the budget endpoint and ownership.
