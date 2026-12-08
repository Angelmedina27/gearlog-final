# PRD: GearLog — Personal Vehicle Maintenance & Build Tracker

## Problem Statement

Car owners and DIY builders who work on their own vehicles keep track of their work in scattered places: receipts in a glovebox, part orders in email, oil-change dates on a sticker, and a build budget in their head or a spreadsheet. Because of this they:

- Lose track of which aftermarket parts are only wished for, which are ordered and on the way, which are actually installed, and which have failed and need replacing.
- Cannot tell at a glance how much of a build budget is truly gone, how much is already committed to orders, and how much their wishlist would cost if they bought it all, so they overspend without noticing.
- Mix routine maintenance costs (oil, tires, brakes) with performance-build spending, which makes both numbers meaningless.
- Retype year, make and model for every vehicle and make mistakes doing it.
- Cannot find an old service record or part ("when did I last do the brake fluid on the WRX, and where's the receipt?") without digging.
- Have no safe way for their own scripts to read or update their records.

They need a private, per-user garage where all of this lives in one place and where nobody else can see their vehicles, records or receipt files.

## Solution

GearLog is a Django web application where each user registers and manages a private garage:

- **Vehicles** are added by entering a 17-character VIN. A "Decode VIN" button looks up year, make, model and engine details from the free NHTSA vPIC service and fills the form in place. If the lookup fails for any reason, the user simply types the details in by hand. The same VIN cannot be added twice to one user's garage.
- **Aftermarket parts** belong to a vehicle and move through a fixed lifecycle — Planned, Ordered, Installed, Needs Replacement — using only the status changes the app allows. A part that needs replacement can spawn a linked replacement part with one click.
- **Maintenance logs** record routine service (date, mileage, cost, shop, notes) and are kept completely separate from the build budget.
- **Category tags** (Engine, Drivetrain, Suspension, Electrical, …) label parts and logs, many-to-many.
- **Receipts**: each part and each maintenance log can carry one optional receipt image or PDF, which only its owner can ever open.
- **Build budget**: each vehicle can have an optional budget. A Build Budget panel shows live Spent, Committed, Planned, "Available now" and "After plans" totals with a stacked progress bar and a plain-language formula line. Going over budget shows a warning; it never blocks the user.
- **History page**: one `/history/` page lists every part and service record across the garage in a single table with a Parts / Service toggle, keyword search, vehicle/status/tag filters, sorting and pagination.
- **Internal API**: a token-authenticated REST API lets the user's own scripts read and update their records under exactly the same ownership and status rules, demonstrated by a small Python script.

## User Stories

### Accounts and privacy

1. As a new visitor, I want to register with a username and password, so that I can have my own private garage.
2. As a registered user, I want to log in with my username and password, so that I can reach my garage.
3. As a logged-in user, I want to log out, so that nobody else using the computer can see my records.
4. As an anonymous visitor, I want to be sent to the login page when I try to open any garage page, so that private data is never shown to someone who isn't logged in.
5. As a user, I want to see only my own vehicles, parts, maintenance logs and receipts everywhere in the app, so that my garage stays private.
6. As a user, I want any attempt to open, edit or delete another user's record to behave as if the record does not exist, so that other people's data is not even confirmed to exist.

### Vehicles and VIN decoding

7. As a user, I want to add a vehicle by entering its 17-character VIN, so that the vehicle is identified exactly.
8. As a user, I want a "Decode VIN" button that fills in year, make, model and engine details without reloading the page, so that I don't have to type them.
9. As a user, I want to be able to edit the decoded values before saving, so that I can fix anything the lookup got wrong.
10. As a user, I want a clear message and an editable manual form when the VIN lookup fails, times out, or returns incomplete data, so that I can still add my vehicle.
11. As a user, I want the VIN to be checked for the right length and allowed characters, so that typos are caught before saving.
12. As a user, I want to be stopped with a clear error if I add a VIN that is already in my garage, so that I don't create duplicate vehicles.
13. As a user, I want to be allowed to add a VIN that another user also owns, so that a car that changed hands can be tracked by its new owner.
14. As a user, I want to see a list of all my vehicles, so that I can pick the one I'm working on.
15. As a user, I want a vehicle detail page that shows the vehicle, its build budget panel, its parts and (optionally) its maintenance, so that I have one place for everything about that car.
16. As a user, I want to edit a vehicle's details, so that I can correct mistakes.
17. As a user, I want to delete a vehicle after confirming on a page that tells me how many parts, logs and receipt files will be removed with it, so that I don't lose data by accident.

### Tags

18. As a user, I want to label parts and maintenance logs with one or more category tags, so that I can group work by system (Engine, Drivetrain, Suspension, Electrical, …).
19. As a user, I want to pick tags from a shared list, so that tags are consistent and filtering works reliably.
20. As an administrator, I want to manage the global tag list in the Django admin, so that the set of categories stays clean.

### Aftermarket parts and statuses

21. As a user, I want to add a part to a vehicle with a name, price, tags, notes and optional receipt, so that I can track my build.
22. As a user, I want new parts to start as Planned, so that I can build a wishlist without money leaving my account.
23. As a user, I want to move a Planned part to Ordered, so that GearLog knows the money is committed.
24. As a user, I want to move a Planned part straight to Installed, so that a part I bought and fitted the same day at a store doesn't need a fake Ordered step.
25. As a user, I want to move an Ordered part to Installed, so that I can record that it's on the car.
26. As a user, I want to cancel an order by moving an Ordered part back to Planned, so that a cancelled order no longer counts as committed money.
27. As a user, I want to flag an Installed part as Needs Replacement, so that I remember it has failed or worn out.
28. As a user, I want to resolve a Needs Replacement part back to Installed, so that a false alarm or a repair can be undone.
29. As a user, I want to see only the status buttons that are allowed from a part's current status, so that I cannot put a part into an impossible state.
30. As a user, I want an attempted disallowed status change (from a stale page or the API) to be rejected with a clear message, so that records stay consistent.
31. As a user, I want a "Create replacement" action on a Needs Replacement part that creates a new Planned part linked to the original (same name, price and tags as a starting point), so that I can plan and budget the replacement while keeping the history of the failed part.
32. As a user, I want the "Create replacement" action to be offered only once per failed part, so that I don't create duplicate replacements.
33. As a user, I want to see which part a replacement replaces, so that the link between them is clear.
34. As a user, I want to edit a part's price at any time, so that I can record the real cost once I know it.
35. As a user, I want to delete a part after a confirmation page, so that mistakes can be removed safely.
36. As a user, I want each status to have a consistent color badge (Planned, Ordered, Installed, Needs Replacement), so that I can scan a list quickly.

### Build budget

37. As a user, I want to set an optional build budget on a vehicle, so that I can control spending on its build.
38. As a user, I want to leave the budget empty, so that a vehicle I'm not budgeting still shows totals but never shows warnings.
39. As a user, I want to see Spent (Installed + Needs Replacement parts), so that I know what has actually been paid for and fitted.
40. As a user, I want Needs Replacement parts to keep counting as Spent, so that money already paid for a failed part doesn't silently disappear from my totals.
41. As a user, I want to see Committed (Ordered parts), so that I know what money is already promised.
42. As a user, I want to see Planned (Planned parts), so that I know what my wishlist would cost.
43. As a user, I want to see "Available now = Budget − Spent − Committed", so that I know what I can actually spend today.
44. As a user, I want to see "After plans = Available now − Planned", so that I know whether my wishlist fits the budget.
45. As a user, I want a formula line that spells out the current numbers in words, so that I can trust how the totals were calculated.
46. As a user, I want a stacked progress bar showing Spent, Committed and Planned against the budget, with any overflow shown in red, so that I can see the situation at a glance.
47. As a user, I want a warning when my planned parts would put me over budget, so that I can reconsider my wishlist.
48. As a user, I want an over-budget alert when Spent + Committed exceeds the budget, so that I know I've overspent.
49. As a user, I want a low-budget notice when less than 10% of the budget remains available, so that I can slow down before I run out.
50. As a user, I want a warning with a "Continue anyway" confirmation when ordering or installing a part would push Available now below zero — but never a hard block — so that I stay in control of my own money.
51. As a user, I want every total to be recalculated live from my parts whenever I add, edit, re-status or delete a part, so that the numbers are never stale.
52. As a user, I want editing the price of an already-Installed part to change Spent and Available now immediately, so that corrections are reflected without extra steps.
53. As a user, with a $1,000 budget and $700 already installed, I want adding a $400 Planned part to show Available now $300 and After plans −$100 with a "planned parts would put you over" warning, so that I'm warned before I buy.
54. As a user, in that same scenario, I want ordering the $400 part to show Committed $400 and Available now −$100 with an over-budget warning, so that I know the order puts me over.
55. As a user, in that same scenario, I want installing the $400 part to move it from Committed to Spent ($1,100) while Available now stays at −$100, so that installing doesn't double-count money already committed.

### Routine maintenance

56. As a user, I want to add maintenance logs to a vehicle with a service name, date, mileage, cost, shop/notes, tags and optional receipt, so that I have a full service history.
57. As a user, I want maintenance costs to stay out of the build budget entirely, so that routine upkeep doesn't distort my build numbers.
58. As a user, I want a "Show routine maintenance" toggle on the vehicle page that reveals the maintenance section and its total, so that the build view stays focused by default.
59. As a user, I want an informational "Total vehicle spend = Build spent + Maintenance" line, so that I can see what the car has cost me overall without affecting the budget.
60. As a user, I want to edit and delete maintenance logs (with a confirmation page for delete), so that I can fix mistakes.

### Receipts

61. As a user, I want to attach one optional receipt image or PDF to a part or maintenance log, so that I can keep proof of purchase.
62. As a user, I want unsupported file types and oversized files to be rejected with a clear message, so that only real receipts are stored.
63. As a user, I want to replace or remove a receipt, so that I can fix the wrong upload.
64. As a user, I want to view or download my receipts from the record and from the history table, so that I can find proof quickly.
65. As a user, I want another logged-in user who guesses or copies my receipt's link to get a "not found" response, so that my documents stay private.
66. As a user, I want receipt files to be removed from storage when the record they belong to is deleted (or the receipt is replaced), so that orphaned files don't linger.

### History page

67. As a user, I want a single `/history/` page that lists records from all my vehicles, so that I can search my whole garage in one place.
68. As a user, I want a Parts / Service toggle with a count on each side, so that I can switch between build parts and maintenance records in one table.
69. As a user, I want to search by keyword across name, notes, vehicle and tags, with matches highlighted, so that I can find a record from whatever I remember about it.
70. As a user, I want to filter by vehicle, so that I can focus on one car.
71. As a user, I want to filter parts by status, so that I can see, for example, everything that needs replacement.
72. As a user, I want the status filter to be disabled and labelled "n/a" while viewing Service records, so that I'm not confused by a filter that doesn't apply.
73. As a user, I want to filter by one or more tag pills, matching records that have any of the selected tags, so that I can view a whole category group.
74. As a user, I want active filters shown as removable chips and a "Clear all" button, so that I can see and undo what I've filtered.
75. As a user, I want to sort by newest, oldest, cost high→low, cost low→high, and name A→Z, so that I can order results the way I need.
76. As a user, I want results paginated, with the page reset to 1 whenever filters change, so that long histories stay fast and I never land on an empty page.
77. As a user, I want a summary showing the number of matching records and their total cost, so that I can answer "how much have I spent on X".
78. As a user, I want the parts table to show date, vehicle, part (with notes), tags, status, price and a receipt link, and the service table to show date, vehicle, service (with notes), tags, mileage, cost and a receipt link, so that each view shows what matters for that record type.
79. As a user, I want a friendly empty-state message when nothing matches, so that I know the filters, not the app, are the reason.
80. As a user, I want the filters to update the results without a full page reload, but still be reflected in the URL, so that the page feels fast and a filtered view can be bookmarked or refreshed.

### Internal API

81. As a script author, I want to authenticate with a personal API token, so that my scripts can access my garage without my password.
82. As a script author, I want to list, read, create, update and delete my vehicles, parts and maintenance logs over the API, so that I can automate record keeping.
83. As a script author, I want the API to return only my own records and respond "not found" for anyone else's, so that the API is exactly as private as the website.
84. As a script author, I want a dedicated status-change action on parts that enforces the same transition rules as the website, so that scripts cannot put parts into invalid states.
85. As a script author, I want a plain status field update on a part to be refused (status changes go through the status action), so that there's one safe path for status changes.
86. As a script author, I want a read-only budget endpoint per vehicle that returns Budget, Spent, Committed, Planned, Available now and After plans, so that my scripts see the same numbers as the website.
87. As a script author, I want to read the global tag list and assign tags by ID, so that scripts use the same categories.
88. As a student/developer, I want a small Python demo script that uses a token to list vehicles, add a part, change its status and print the budget, so that the API's use is demonstrated end to end.

## Implementation Decisions

### Project structure and stack
- Django project with three apps: **accounts** (custom user, registration, login/logout), **garage** (vehicles, parts, maintenance logs, tags, receipts, budget logic, history page, VIN decoding) and **api** (Django REST Framework serializers, viewsets, token auth).
- SQLite database; uv for dependency management; Ruff for linting and formatting.
- Server-rendered templates styled with Tailwind CSS + DaisyUI through django-tailwind-cli; HTMX for in-page interactions (VIN decode, status buttons, price edits, history filtering).
- Prototypes used Tailwind and DaisyUI from a CDN; the real app compiles Tailwind through django-tailwind-cli instead.

### Accounts
- A custom user model extending `AbstractUser` is created from the first migration, so the user model can be extended later without a painful migration.
- Login uses username + password (Django's built-in auth views). Registration uses a user-creation form based on the custom user.
- All garage views require login; anonymous users are redirected to login.

### Ownership enforcement
- Every query for vehicles, parts, logs and receipts is scoped to the requesting user (parts and logs through their vehicle's owner). Requests for another user's object return **404**, never 403, both in the web views and in the API.
- Forms that pick a vehicle only offer the current user's vehicles.

### Data model (as agreed in the grill-me session; fields confirmed without changes)
- **User** — custom `AbstractUser`.
- **Tag** — global, unique name, managed only in the Django admin; seeded with at least Engine, Drivetrain, Suspension, Electrical (the prototypes also used Brakes and Interior).
- **Vehicle** — owner, VIN (17 characters, stored uppercase), year, make, model, optional engine details (e.g., displacement, cylinders, engine model from vPIC), optional nickname, optional build budget (decimal, blank = no budget), timestamps. Uniqueness constraint on (owner, VIN), so a VIN is unique per owner, not globally.
- **Part** — vehicle, name, single decimal `price`, status (Planned / Ordered / Installed / Needs Replacement; default Planned), tags (many-to-many), notes (e.g., vendor), date, optional receipt, optional self-link to the part it replaces, timestamps.
- **MaintenanceLog** — vehicle, service name, date, mileage, decimal cost, notes (e.g., shop), tags (many-to-many), optional receipt, timestamps.
- Money is stored as `Decimal` with two decimal places and never as floats; prices and costs cannot be negative.

### VIN decoding (NHTSA vPIC)
- Provider: NHTSA vPIC `DecodeVinValues` endpoint only. It is free and needs no key or signup, so there is no secret to manage. Auto.dev is the documented fallback option if vPIC ever becomes unusable; CarMD/CarScan is rejected (unreachable, pricing unconfirmed).
- Always request JSON (`format=json`); otherwise vPIC returns XML. Use a short timeout (about 5 seconds).
- vPIC returns HTTP 200 even for bad VINs, so success is decided from the response body: treat `ErrorCode` as a comma-separated list and accept only when it contains code 0, and require non-empty `ModelYear`, `Make` and `Model`. All vPIC values are strings; empty string means no data.
- Mapping: `ModelYear` → year, `Make` → make, `Model` → model; `DisplacementL`, `EngineCylinders`, `EngineModel` → optional engine fields.
- Any network error, timeout, non-200 response, non-zero error code or missing core field falls back to manual entry with a message; the user can always edit decoded values before saving.
- The "Decode VIN" button posts the VIN via HTMX to a decode view that returns a re-rendered form fragment. The decode view requires login and does not save anything.
- The decoding logic lives in a small, isolated service module so it can be unit-tested with the HTTP call mocked.
- Coverage is U.S.-market vehicles; non-U.S. VINs simply fall back to manual entry.

### Part status transitions
- Allowed transitions (single source of truth, used by web views, templates and API):
  - Planned → Ordered ("Order"), Planned → Installed ("Install (bought in-store)")
  - Ordered → Installed ("Install"), Ordered → Planned ("Cancel order")
  - Installed → Needs Replacement ("Flag: needs replacement")
  - Needs Replacement → Installed ("Resolve")
- All status changes go through a single model method, `change_status()`, which validates the transition and raises a validation error for disallowed ones. Templates render only the buttons for allowed transitions.
- Status is not editable through the general part edit form or a plain API field update.
- **Create replacement** (Needs Replacement parts only): creates a new Planned part on the same vehicle with the original's name, price and tags as defaults, linked back to the original. The original stays Needs Replacement (still counting as Spent). Offered only when no replacement exists yet.

### Budget rules
- Budget groups are computed live from the vehicle's parts every time; nothing is cached or stored:
  - **Spent** = sum of prices of Installed + Needs Replacement parts
  - **Committed** = sum of Ordered parts
  - **Planned** = sum of Planned parts
  - **Available now** = Budget − Spent − Committed
  - **After plans** = Available now − Planned
- No budget set → only Spent/Committed/Planned are shown; no Available figures, no warnings.
- Alerts (highest priority first): Available now < 0 → error "Over budget by $X"; else After plans < 0 → warning "planned parts would put you $X over"; else Available now < 10% of budget → info "less than 10% left".
- An action (Order, Install) that would make Available now negative shows a confirmation ("This goes over budget — Continue anyway"); it never blocks. Planning a part never prompts.
- Price edits apply instantly to whichever group the part is in.
- Maintenance costs never touch any budget number; an informational total vehicle spend (Build spent + Maintenance) is shown separately.
- Budget calculation lives in one reusable function/method so the vehicle page, HTMX fragments and the API budget endpoint return identical numbers.

### Vehicle detail page (from the budget-and-status prototype)
- Header with vehicle name and VIN, plus a "Show routine maintenance" toggle.
- Build Budget card: budget field with "No budget" option, alert area, stacked bar (Spent green / Committed amber / Planned blue / overflow red), stat cards (Budget, Spent, Committed, Planned, Available now, After plans) and the formula line.
- Parts table sorted by status order then creation, with tag badges, inline price editing, status badge, allowed-transition buttons (styled as over-budget when they would push Available now negative), "Create replacement" where applicable, and a "replaces #…" note on replacement parts. Add-part form creates parts as Planned.
- Routine Maintenance card (hidden until toggled) labelled "not in build budget", with its own total and add form.
- Price edits and status changes use HTMX and re-render the budget panel and parts table together so the numbers always match.
- The prototype's "rules under test" panel, change log and scenario-loading buttons are prototype-only and are not part of the product.

### History page (Layout 1 from the history prototype)
- Single table with a Parts / Service segmented toggle (each with a count) and a filter bar above it.
- Filters: keyword (searches name, notes, vehicle name and tag names, case-insensitive, with match highlighting), vehicle, part status (disabled and labelled n/a for Service), tag pills (match any), sort (newest, oldest, cost high→low, cost low→high, name A→Z; default newest), "Clear all", and removable active-filter chips.
- Pagination at 10 rows per page; any filter, sort or toggle change resets to page 1; an out-of-range page clamps to the last page.
- All filter, sort, toggle and page state lives in GET query parameters. HTMX swaps the table region (with a short debounce on keyword input) and pushes the URL, so the same URL renders the full page when loaded directly.
- Summary line shows the result count and total cost of the filtered set (all pages).
- Columns: Parts — date, vehicle, part + notes, tags, status, price, receipt; Service — date, vehicle, service + notes, tags, mileage, cost, receipt.
- Only the current user's records appear. Layout 2 (split side-by-side cards) was rejected.

### Receipts
- One optional file per part and per maintenance log. Validation accepts common image types and PDF only (checking extension and content) and enforces a maximum file size.
- Files are never linked directly from the media URL. They are served only through ownership-checked views that return 404 for any record the user doesn't own.
- Replacing or clearing a receipt removes the old file.

### Deletion rules
- Vehicles, parts and maintenance logs can be deleted by their owner, each through a confirmation page (no one-click deletes).
- Deleting a vehicle cascades to all of its parts and maintenance logs; the confirmation page states what will be removed.
- Deleting an original part does not delete its replacement; the replacement just loses its link.
- Tags are global and can only be deleted by an admin; deleting a tag removes the label from records, not the records.
- Receipt files are removed from storage with a `post_delete` signal that schedules deletion with `transaction.on_commit`, so a rolled-back delete never loses a file, and cascaded deletes clean up their files too.

### Internal API (Django REST Framework)
- Token authentication (DRF auth tokens); every endpoint requires authentication and scopes querysets to the token's user, returning 404 for other users' objects.
- Read/write viewsets for vehicles, parts and maintenance logs; read-only tag list. Serializers validate VIN uniqueness per owner and that a part/log's vehicle belongs to the requester.
- Part status is read-only in the serializer; a custom `status` action on a part accepts a target status and calls `change_status()`, returning a 400 error for disallowed transitions.
- A read-only `budget` action on a vehicle returns the six budget figures using the same budget logic as the web page.
- A Python demo script exercises the API with a token (list vehicles, create a part, change its status, print the budget).

### Testing
- pytest with pytest-django.
- Required coverage (agreed in grill-me): VIN validation and per-owner uniqueness; VIN decoding with the HTTP call mocked (happy path, error codes, timeout, empty fields); every allowed and disallowed status transition; the Create replacement flow; budget math including the three $1,000 / $700 / $400 scenario cases (Planned, Ordered, Installed) plus a later price edit and maintenance staying separate; receipt validation and cross-user access returning 404; cascade deletes and receipt file cleanup; history search, filters, sorting and pagination; API token auth, ownership 404s, status action and budget endpoint.
- The happy-path VIN fixture is `1HGCM82693A004176` (valid check digit). The widely copied `1HGCM82633A004176`, used in the prototype header, fails the check digit and must not be the success fixture; it is a good "decodes but with error code 1" case.

## Out of Scope

- Per-user custom tags or user-editable tags (tags are global and admin-managed).
- Email-based login, password reset by email, social login, or email verification.
- Multiple receipts per record, or receipts on vehicles themselves.
- Hard-blocking over-budget actions, budget history, or budgets on maintenance.
- Mileage-based or date-based maintenance reminders and notifications.
- Sharing garages between users, public build pages, or transferring a vehicle between accounts.
- Paid or keyed VIN providers (Auto.dev, CarMD/CarScan), batch VIN decoding, and non-U.S. VIN decoding.
- Separate quantity, tax or shipping fields on parts (a single price per part).
- History Layout 2 (split cards), CSV/PDF exports, and charts beyond the budget bar.
- The prototype-only rule toggles, change log and scenario buttons.
- Public API access, third-party OAuth apps, or API rate limiting.
- Production deployment, cloud file storage, and commercial use of vPIC data.

## Further Notes

- **Source material:** the 14 decisions from the grill-me interview (summarised in PROMPTS.md), project-idea.md business requirements 1–9, the NHTSA vPIC research, the budget-and-status prototype, and Layout 1 of the history-layout prototype.
- **Items to confirm with the developer** (assumed defaults from the grill-me log):
  - Username login (not email) was assumed in Q1 and never explicitly answered.
  - The linked "Create replacement" flow (Q4, option a) was assumed, not explicitly answered.
  - The direct Planned → Installed ("bought in-store") transition comes from the prototype; PROMPTS.md asks that it be checked against the grill-me transition table.
  - The full grill-me decision table and the exact agreed field list were recorded only in that conversation, not in the repo; the field list above is reconstructed from the prototypes and the session summary.
  - Keeping a replacement part when its original is deleted (link cleared) is an assumption that follows from the cascade rules but wasn't discussed explicitly.
- **vPIC caveats:** there is unpublished throttling (and NHTSA's pages conflict on limits), coverage is U.S.-market only, and commercial-use terms are not addressed. That is acceptable for this project but should be revisited if GearLog ever ships publicly.
- **Prototype caveats:** the prototypes' JavaScript was never run (no Node, no browser test). Treat them as layout and behaviour references, not tested code. The prototype's "Needs Replacement counts as spent" and "warn, don't block" defaults match the grill-me decisions.
- Page visual design beyond the prototypes and the Ruff configuration were not discussed in the grill-me session and can be settled during implementation.
- Suggested next step: `/prd-to-plan` to break this PRD into tracer-bullet implementation phases.
