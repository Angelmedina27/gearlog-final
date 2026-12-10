# PROMPTS.md — AI Usage Log

This file is the record of AI use on this codebase. At the end of every
agent session, direct the agent to write the session log with this prompt:

> Append a session log to PROMPTS.md at the repo root, under today's date,
> newest entry at the top. Record every prompt I gave you this session, in
> order, including any corrections. End the entry with a short summary:
> the outcome, any places where I deviated from a recommended answer or
> asked follow-up questions, and anything that went sideways.

Two rules:

- Entries are added only by that prompt, never unprompted.
- New entries go at the top. Never rewrite or delete an old entry — the
  log is part of your work, and an honest log of a session that went
  sideways is worth more than a tidy one.

Each entry has this shape:

    ## YYYY-MM-DD — <one-line summary>

    ### Prompts
    1. ...

    ### Summary
    - **Outcome:** what was built and what was kept
    - **Deviations:** recommendations overridden, follow-up questions asked
    - **Sideways:** failures, wrong turns, and how they were caught

## 2026-12-10 — Write the project README

### Prompts
1. Please write a complete README.md for gearlog-final
2. Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Replaced the one-line `README.md` placeholder with a full
  README, written from the code (`urls.py`, models, `garage/budget.py`,
  `api/serializers.py`, `scripts/api_demo.py`) and the PRD. It covers:
  - Features: privacy, VIN decoding, the part status table, the budget
    formulas and alerts, maintenance, receipts and the history page.
  - Tech stack, setup, Windows notes and a test VIN.
  - A table of development commands.
  - The API endpoints and the demo script's options.
  - Project layout, design notes, what's out of scope, and a pointer to
    this log.
  The full test suite ran during exploration: 159 passed. Nothing was
  committed.
- **Deviations:** None. No follow-up questions were asked.
- **Sideways:**
  - `README.md` is listed in `.gitignore` even though git already tracks
    it, so the edit still shows as modified. I flagged this to the user
    but left `.gitignore` unchanged.
  - One exploration command exited with code 1 because `.python-version`
    doesn't exist. The tests in that same command had passed, so nothing
    was affected.

## 2026-12-10 — Phase 12 (API writes, status action, budget endpoint and demo script)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 12`
2. Yes go ahead
3. Yes make it pass
4. Yes move onto behavior 2
5. Yes make it pass
6. Yes go onto behavior 3
7. Yes make it pass
8. Yes go ahead and finish the rest of the phase
9. Okay it passed, now please update CLAUDE.md with the new writable API rules. Then, write this session log to PROMPTS.md according to its instruction.

### Summary
- **Outcome:** Made the internal API writable, added the part status
  action and the vehicle budget endpoint, and wrote a demo script.
  - **Writes** (`api/views.py`, `api/serializers.py`):
    - The vehicle, part and maintenance-log viewsets are now full
      `ModelViewSet`s; tags stay read-only.
    - A new vehicle's owner comes from the token (`perform_create`).
    - VINs are uppercased, checked with the web form's `VIN_PATTERN`,
      and must be unique in the caller's garage.
    - `OwnVehicleField` limits `vehicle` on parts and logs to the
      caller's vehicles, so creating or moving a record onto another
      user's vehicle gets a 400 that looks like a nonexistent ID.
    - Negative prices, costs and budgets are rejected through the
      existing model validators.
  - **Status:** `status` and `replaces` are read-only on parts.
    `POST /api/parts/<pk>/status/` calls `Part.change_status()` and
    turns a rejected transition into a 400 under `status`.
  - **Budget:** `GET /api/vehicles/<pk>/budget/` serializes
    `garage.budget.budget_for()` (no budget math in the API), with
    null Available figures when there's no budget.
  - **Demo script:** `scripts/api_demo.py` uses only the standard
    library. It gets a token, lists vehicles, adds a part, orders it,
    shows a disallowed change being rejected with 400, prints the
    budget, and can delete the part with `--cleanup`.
  - **Tests:** 159 in total.
    - Shared API fixtures moved to `api/tests/conftest.py` and
      `helpers.py`.
    - `test_write_api.py` has the three TDD behaviors (owner-safe
      writes and per-owner VINs; status only through the status
      action; the $1,000 / $700 / $400 budget scenario plus no budget
      and a cross-user 404) and tests for negative money, bad VINs,
      update and delete, cascade delete, tags by ID and read-only
      `replaces`.
    - `test_demo_script.py` runs the demo against pytest-django's
      `live_server`.
    - The Phase 11 "endpoints are read-only" test was removed because
      this phase replaces that behavior.
  - **Checks:** Ruff check and format, `manage.py check` and
    `makemigrations --check` are clean. The user verified the phase by
    hand and it passed.
  - CLAUDE.md now has an "Internal API rules" section, the demo
    command, and `scripts/` in the project layout.
- **Deviations:** None. All three proposed TDD behaviors were approved
  unchanged, and every RED test was approved as written.
- **Sideways:**
  - To get each RED on an assertion instead of a missing route, the
    viewsets were made writable first and a stub `budget` action
    returning `{}` was added before the budget test; both were
    disclosed at the RED step.
  - Making `replaces` read-only was not in the plan: while making
    behavior 1 pass, the agent noticed a script could link a part to
    another user's part through it, and closed the gap in the
    finishing step.
  - An inline Python edit used `open()` without an encoding and failed
    on a `−` character under Windows cp1252. The failed write left
    `api/tests/test_demo_script.py` empty; this was caught by checking
    the file and it was rewritten in full. The demo script's output
    was then switched to plain ASCII (`-$100.00`, `n/a`) so it can't
    crash in a non-UTF-8 console.
  - The full test suite took about 2 minutes 40 seconds on this
    OneDrive folder.

## 2026-12-10 — Phase 11 (API token auth and read access)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 11`
2. Yes go ahead with those three
3. Yes make it pass
4. Yes go onto behavior 2
5. Yes make it pass
6. Yes go ahead
7. Yes make it pass
8. Yes go ahead and finish
9. It passed, Write this session log to PROMPTS.md according to its instruction.

### Summary
- **Outcome:** Added a read-only internal API built on Django REST
  Framework (`djangorestframework` 3.18.3, added with `uv add`).
  - **Settings.**
    - `rest_framework` and `rest_framework.authtoken` are installed, and
      `/api/` is routed to `api.urls` (namespace `api`).
    - `REST_FRAMEWORK` sets `TokenAuthentication` as the only
      authentication class and `IsAuthenticated` as the default
      permission. Because of this, a missing or bad token gets 401 (not
      403), and a session login does not open the API.
    - `migrate` was run on the dev database to add the token table.
  - **Endpoints** (`api/urls.py`, `api/views.py`, `api/serializers.py`):
    - `POST /api/token/` uses DRF's `obtain_auth_token`.
    - A `DefaultRouter` registers read-only viewsets for `vehicles`
      (filtered on `owner`), `parts` and `maintenance-logs` (both
      filtered on `vehicle__owner`, with tags prefetched) and `tags`
      (the whole global list).
    - Another user's record is not in the filtered queryset, so its
      detail URL returns 404.
    - Serializers show related records as IDs (`vehicle`, `replaces`,
      `tags`). They never include `owner` or the receipt file path.
  - **Tests.** `api/tests/test_read_api.py` has 13 tests, 155 in total:
    - the three TDD behaviors (token issue and 401s; ownership
      scoping and cross-user 404s for all three record types; the
      global tag list and tag IDs on parts and logs);
    - 401 without a token on every endpoint, including tags;
    - 405 for POST and DELETE while the API is read-only;
    - no `owner` or `receipt` field in responses.
  - **Checks.** Ruff check and format, `manage.py check` and
    `makemigrations --check` are clean. The user verified the API by
    hand with PowerShell `Invoke-RestMethod` (token, scoping, 404, bad
    token).
- **Deviations:** None. All three proposed TDD behaviors were approved
  unchanged, and every RED test was approved as written.
- **Sideways:**
  - Slow commands on this OneDrive folder:
    - `uv add` and the first pytest run went past the 2-minute command
      timeout and finished in the background.
    - A Monitor call failed because its tool schema had not been
      loaded. The agent waited for the background-task notification
      instead.
    - That first run piped pytest through `tail`, so it reported exit
      code 0 even though the test failed. The real result (`1 failed`,
      `assert 404 == 200`) was read from the output.
  - Behavior 2's vehicles case was already green before its step,
    because behavior 1's vehicle endpoint already filtered by owner.
    Only the parts and logs cases were truly RED, and the agent said so.
  - Tags were left out of the serializers in behavior 2 on purpose, so
    that behavior 3 would really start RED.
  - Ruff flagged `zip()` without `strict=` (B905) in the behavior 2
    test and a too-long docstring (E501). Both were fixed
    mechanically, and the test's assertions were unchanged.
  - The 405 read-only test is meant for this phase only. Phase 12 will
    replace it when the endpoints become writable.

## 2026-12-09 — Phase 10 (History page)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 10`
2. Yes I approve those three
3. Yes make it pass
4. Yes, go on to behavior 2
5. Yes make it pass
6. Yes, go on to behavior 3
7. Approved make it pass
8. Yes, go ahead and finish the rest of the phase
9. It passed, Write this session log to PROMPTS.md according to its instruction.

### Summary
- **Outcome:** Added `/history/` (Layout 1 from the prototype): one
  table over every part or service record in the user's garage.
  - **Query.** `garage/history.py` holds all the logic:
    - `HistoryFilters` reads and cleans the GET parameters (`kind`,
      `q`, `vehicle`, `status`, repeated `tag`, `sort`, `page`). Unknown
      values fall back to the defaults. A vehicle ID the user doesn't
      own is ignored, so it reveals nothing.
    - `HistoryFilters` also builds every link: toggle, chips, Clear all
      and pager. Every link except the pager's drops `page`, so a change
      always goes back to page 1.
    - `build_history()` searches case-insensitively across name, notes,
      the vehicle's year/make/model/nickname and tag names. It applies
      the vehicle filter, applies the status filter to parts only, and
      matches any selected tag (a subquery keeps each record to one
      row). It sorts by newest, oldest, cost high→low, cost low→high or
      name A→Z.
    - The count and total cover the whole filtered set. Pages hold 10
      rows through `Paginator.get_page()`, which turns junk into page 1
      and an out-of-range page into the last page. The Parts and
      Service counts both follow the shared filters.
  - **View and templates.**
    - `history` (GET, login required) renders the full page, or only
      `partials/history_results.html` for HTMX requests. A back-button
      history restore still gets the full page, and the response sets
      `Vary: HX-Request`.
    - The partial holds the filter form (keyword with a 300 ms delay,
      vehicle, status, sort, tag pills), the active-filter chips,
      Clear all, the Parts/Service toggle with counts, the summary, the
      separate Parts and Service columns, receipt links through the
      protected views, the empty state and a shortened pager. HTMX
      swaps the whole region and pushes the URL.
    - On Service the status select is disabled and labelled "n/a for
      service".
    - A new `history_tags` module has `highlight` (escapes the text and
      wraps matches in `<mark>`), `thousands`, `page_url` and
      `kind_url`. A History link was added to the navbar.
  - **Tests.** 19 new tests in `garage/tests/test_history.py`, 142 in
    total. Ruff, `manage.py check` and `makemigrations --check` are
    clean, and no migration was needed. The user verified the page in
    the browser.
- **Deviations:** None. All three TDD behaviors were approved as
  proposed: keyword search with ownership; pagination, clamping and
  whole-set totals; and status ignored on Service with tags matching
  any. One choice was raised but not overridden: `page=0` goes to the
  last page (Django's `get_page` behaviour) rather than page 1.
- **Sideways:**
  - The first try at writing `history.py` was rejected because the file
    had changed on disk since it was read. It was read again, then
    rewritten.
  - A new test failed because the highlight markup splits "Downpipe"
    into `<mark>Down</mark>pipe`. The assertion was wrong, not the code,
    and it was fixed.
  - A Python edit script crashed on Windows' default cp1252 encoding (a
    curly quote in the test file). It was re-run with UTF-8, and
    `git diff` confirmed that the earlier scripted edit to `base.html`
    hadn't damaged its UTF-8.
  - Ruff reformatted one long line in the tests.
  - The rebuilt Tailwind CSS was checked to contain the new classes
    (`bg-warning/50`, `has-[:focus-visible]:outline-2`, `line-clamp-2`).

## 2026-12-09 — Phase 9 (Receipts)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 9`
2. Yes I approve
3. Go ahead and make it pass
4. ❯ Yes, go on to behavior 2
5. Yes make it pass
6. Yes, go on to behavior 3
7.  Yes make it pass
8. Yes, go ahead and finish the rest of the phase
9. It passed, Write this session log to PROMPTS.md according to its instruction.

### Summary
- **Outcome:** Added one optional receipt file per part and per
  maintenance log:
  - **Model.** A `receipt` `FileField` (blank allowed) was added to
    `Part` and `MaintenanceLog` in migration `0006_receipts`. Files are
    stored at `receipts/<model>/<random hex>/<original name>` under
    `MEDIA_ROOT` (`media/`, already gitignored). There is deliberately
    no `MEDIA_URL` route. A `ReceiptMixin` gives each model a
    `receipt_url` (the protected view) and a `receipt_filename`.
  - **Validation.** `garage/receipts.py` has `validate_receipt`. It
    accepts .jpg/.jpeg/.png/.gif/.webp/.pdf, checks each file's opening
    bytes against its extension, and caps the size at 5 MB. It skips
    files that are already stored. No new dependency was needed (no
    Pillow).
  - **Serving.** `/parts/<pk>/receipt/` and `/maintenance/<pk>/receipt/`
    are GET-only, login-required views. They look the record up through
    the owner-scoped `_get_part`/`_get_log` and stream the file with
    `FileResponse` and `X-Content-Type-Options: nosniff`. The file
    opens in the browser by default, and `?download=1` downloads it. A
    record with no receipt, a missing file, or another user's record
    returns 404.
  - **Cleanup.** `garage/signals.py` (connected in
    `GarageConfig.ready()`) has a `post_delete` handler that removes the
    file through `transaction.on_commit`. That covers cascaded vehicle
    deletes, and a rolled-back delete keeps the file. A
    `pre_save`/`post_save` pair deletes a replaced or cleared file after
    a successful save. It ignores saves with `update_fields` that don't
    include `receipt`, such as status changes. Empty random folders are
    removed too.
  - **UI.**
    - The part and maintenance forms (the edit pages and the inline add
      forms) are now multipart and have a DaisyUI file input. An
      existing receipt shows as "Current: <name>" with a "Remove
      receipt" checkbox. This is rendered by hand, because Django's
      widget would link the file through a media URL.
    - Part and maintenance rows show "📎 Receipt · Download"
      (`partials/receipt_link.html`).
    - The vehicle delete page lists the number of parts, logs and
      receipt files. The part and log delete pages name the receipt
      file.

  TDD covered three behaviors:
  - validation by extension, content and size (6 parametrized cases)
  - owner-only serving: anonymous → login, owner → exact bytes as PDF,
    no receipt → 404, stranger → 404 (for parts and logs)
  - files removed only after a committed delete, including the vehicle
    cascade, and kept on rollback

  Normal tests followed for upload on create (linked only through the
  protected URL), a rejected upload saving nothing, replace and clear
  removing the old file (for parts and logs), a status change keeping
  the receipt, deleting a single part or log, and the vehicle delete
  counts. The suite has 123 passing tests. Ruff, the format check,
  `manage.py check`, `makemigrations --check` and the Tailwind build
  are clean. The agent created sample files (a valid PDF and PNG, a
  fake PDF, a .txt and a 6 MB PDF) in the session scratchpad for the
  manual check. The user checked the phase manually in the browser and
  it passed.
- **Deviations:** None. All three TDD behaviors and all three RED tests
  were approved without changes. The agent made these choices itself
  and said so:
  - a 5 MB limit
  - the allowed list JPG/PNG/GIF/WEBP/PDF
  - a byte-signature check instead of adding Pillow
  - inline viewing, with `?download=1` to download
- **Sideways:**
  - **Lost escapes.** The first attempt to write the validator through a
    shell heredoc and Python lost the `\x..` byte escapes, which caused
    a `SyntaxError`. The file was rewritten with the Write tool.
  - **Wrong first RED (behavior 2).** The first RED run failed with an
    `AttributeError`, because the stub returned an `HttpResponse`, which
    has no `streaming_content`. The stub was changed to return an empty
    `FileResponse`, so the test failed on an assertion.
  - **Test repair (behavior 3).** The first run failed because
    `delete()` sets the in-memory `pk` to `None`, even when the delete
    is rolled back. As a mechanical repair, the test now saves
    `vehicle_pk` up front. What it asserts didn't change.
  - **Unused import.** Ruff flagged an unused import in a first draft of
    `signals.py` that had a custom connect helper. It was replaced with
    stacked `@receiver` decorators.
  - **Real bug found by a new test.** After a rejected upload, the form
    re-render crashed with `NoReverseMatch`. The unsaved instance held
    the rejected file, so the template tried to link a "current"
    receipt with no pk. Fixed: "Current receipt" now comes from the
    form's stored initial value (`ReceiptFormMixin.current_receipt_name`),
    and `receipt_url` depends only on the pk.
  - **Admin link.** The Django admin's default file widget still shows a
    link built from the storage path, and that link won't resolve
    because there's no media route. This was left as is, since the
    admin isn't part of the user-facing privacy rules.

## 2026-12-09 — Phase 8 (Routine maintenance)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 8`
2. Yes I approve
3. Approved make it pass
4. Yes move onto behavior 2
5. Yes I approve
6. Yes go ahead
7. It passed, Write this session log to PROMPTS.md according to its instruction.

### Summary
- **Outcome:** Added routine maintenance logs, kept separate from the
  build budget:
  - **Model.** `MaintenanceLog` has a vehicle FK (cascade,
    `related_name="maintenance_logs"`), service, date (defaults to
    today), required mileage, a non-negative Decimal cost, tags (M2M),
    notes and timestamps. It's ordered newest first. It was added in
    migration `0005_maintenancelog` and registered in the admin.
  - **Views.** Create, edit and delete views at
    `/vehicles/<pk>/maintenance/new/`, `/maintenance/<pk>/edit/` and
    `/maintenance/<pk>/delete/` are owner-scoped through `_get_log()`,
    so anyone else's log or vehicle is a 404. Delete needs a
    confirmation page. Each view redirects back to the vehicle page
    with `?maintenance=1#maintenance`, so the section stays open. The
    form reuses `partials/part_form_fields.html`.
  - **Totals.** `maintenance_total(vehicle)` in `garage/budget.py`
    sums the costs. "Total vehicle spend" = the shared Spent figure +
    maintenance. Neither touches `budget_for()`.
  - **Vehicle page.** A "Show routine maintenance" header toggle shows
    a dashed card labelled "not in build budget". It has the
    maintenance total, a newest-first table (date, service + notes,
    tags, mileage, cost, Edit/Delete), the "Total vehicle spend" line
    and a collapsible "Log maintenance" form. The toggle uses a CSS
    `:has()` rule, so it works without JS. `?maintenance=1` opens it
    on load, and the toggle updates the URL.
  - **Live total.** The maintenance card sits outside
    `#build-section`, so part actions don't wipe a half-typed log
    form. Every HTMX build-section response now goes through
    `_render_build_section()`, which adds the "Total vehicle spend"
    line as an out-of-band swap so it follows Spent.

  TDD covered two behaviors:
  - adding, editing and deleting logs never changes any of the six
    budget figures
  - the vehicle page shows the right maintenance total and total
    vehicle spend

  Six normal tests followed: cross-user 404s, delete confirmation,
  negative cost and mileage rejected, the toggle default, newest-first
  order, and the out-of-band update after a status change. The suite
  has 107 passing tests. Ruff, `manage.py check`,
  `makemigrations --check` and the Tailwind build are clean; the
  compiled CSS was checked to contain the `:has()` toggle rule. The
  user checked the phase manually in the browser and it passed.
- **Deviations:** None. The agent proposed two TDD behaviors, not
  three. It said cross-user 404s and the confirmation delete reuse the
  tested parts pattern, and the toggle is UI. Both behaviors and both
  RED tests were approved without changes. The agent made these
  choices itself and said so:
  - mileage is required
  - the maintenance card is outside the build section, with an
    out-of-band swap for the total line
  - the toggle is CSS-only, with a `?maintenance=1` URL parameter
- **Sideways:**
  - **Wrong first RED.** Behavior 1's first RED run failed with
    `DoesNotExist` instead of an assertion. A count assertion ("the log
    was saved") was added before the `.get()`, without changing what
    the test checks. Before that, the edit and delete stubs had been
    changed from `raise NotImplementedError` to plain redirects, so the
    test could fail on an assertion.
  - **Card position.** The maintenance card was first placed between
    the build section and "Add a part". It was moved below "Add a part"
    to match the prototype's order.
  - **Test rename.** A test named for "missing fields" only checked
    negative values, so it was renamed
    `test_negative_cost_and_mileage_are_rejected`.
  - **Ruff reformat.** Ruff reformatted two files during the final
    check.

## 2026-12-09 — Phase 7 (Create replacement)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 7`
2. Yes I approve
3. Approved, make it pass
4. Yes move onto it
5. Approved
6. Yes move onto behavior 3
7. Approved
8. Yes go ahead
9. It passed, Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Added the "Create replacement" flow:
  - **Link field.** `Part.replaces` is a nullable self-FK with
    `on_delete=SET_NULL` and `related_name="replacements"`, added in
    migration `0004_part_replaces`.
  - **Model method.** `Part.create_replacement()` creates a new
    Planned part on the same vehicle, copying the name, price and tags
    (not the notes, which describe the failure) and linking it through
    `replaces`. The original stays Needs Replacement, so it still
    counts as Spent. The method raises a `ValidationError` for a part
    that isn't Needs Replacement, or one that already has a
    replacement. That check queries the database directly instead of
    the prefetch cache.
  - **Template properties.** `Part.replacement` and
    `Part.can_create_replacement` drive the template.
  - **View.** The POST-only, owner-scoped view at
    `/parts/<pk>/replacement/` returns the `#build-section` fragment
    over HTMX, so the budget panel updates with the parts table, and
    shows a refused request's message on that part's row. It redirects
    with a flash message when HTMX isn't used.
  - **Part row.** It shows "Create replacement" only when allowed, a
    "Replacement: #N" link on an original that has one, and
    "↪ replaces #N name" on the replacement.

  TDD covered three behaviors:
  - one linked Planned part with the original left unchanged
  - the once-only rule and the status check
  - deleting the original keeps the replacement and clears its link

  Seven normal tests followed: button visibility, the replaces and
  replacement notes, the HTMX re-render with the budget showing Spent
  $450 and Planned $450, a refused request's error on the row, GET 405,
  a cross-user 404 and the anonymous login redirect. The suite has 99
  passing tests. Ruff, `manage.py check`, `makemigrations --check` and
  the Tailwind build are clean. The user checked the phase manually in
  the browser and it passed.
- **Deviations:** None. The three TDD behaviors and each RED test were
  approved without changes. The agent made these choices itself and
  said so:
  - It didn't copy notes to the replacement.
  - It added a "Replacement: #N" link on the original, which isn't in
    the plan.
  - It didn't add a database lock against two requests arriving at
    exactly the same moment. The user wasn't asked and didn't ask for
    one.
- **Sideways:**
  - **Placeholder `on_delete`.** The agent started the field with
    `on_delete=CASCADE` on purpose so behavior 3 could fail first. It
    then switched to `SET_NULL`. To keep a single clean migration, it
    rolled the local database back to `0003`, deleted the first `0004`
    and generated it again.
  - **Wrong first RED.** The first RED run for behavior 1 failed with
    `DoesNotExist` instead of an assertion. A count assertion was added
    before the `.get()`, without changing what the test checks.
  - **File-change notice.** A notice reported the test file as changed
    on disk. The only change was the agent's own appended test.
  - **Ruff reformat.** Ruff reformatted one test file during the final
    check.

## 2026-12-09 — Phase 6 (Build budget panel)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 6`
2. Yes I approve those three
3. Yes make it pass
4. Yes move onto behavior 2
5. Yes make it pass
6. Yes move onto behavior 3
7. Yes make it pass
8. Yes go ahead
9. It passed, Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Added `garage/budget.py`, the one shared budget
  calculation. `budget_for(vehicle)` sums part prices by status in one
  query and returns a `BudgetSummary`:
  - Spent = Installed + Needs Replacement
  - Committed = Ordered
  - Planned = Planned
  - Available now = Budget − Spent − Committed
  - After plans = Available now − Planned

  Both Available figures are `None` when the vehicle has no budget.
  Nothing is stored. The summary also provides:
  - one `alert`, picked in priority order: error "Over budget by $X",
    then warning "planned parts would put you $X over", then info
    "less than 10% left" (strictly less), and never when there's no
    budget
  - `over_budget_after(part, target)` for status buttons
  - `bar_segments`, which fill up to the budget and then add one red
    overflow piece
  - a plain-language `formula` line and a `money()` formatter
    ($1,234.50 / −$100.00)

  The vehicle page has a new Build Budget card (budget field plus "No
  budget" checkbox, alert, stacked bar, six stat cards and the formula
  line). The card and the parts table are one `#build-section`
  fragment. Price edits, status changes and the new HTMX budget POST at
  `/vehicles/<pk>/budget/` all return that fragment, so the numbers
  always match. Row errors are tied to the part they belong to. Each
  status button now posts by itself, so an Order or Install that would
  push Available now below zero shows in red and carries
  `hx-confirm` ("This goes over budget … Continue anyway?"). The server
  never blocks it. Ordered → Installed, Resolve and Cancel order never
  ask, because they use no new money. TDD covered three behaviors: the
  $1,000 / $700 / $400 scenario through Planned, Ordered and Installed,
  plus a price edit and Needs Replacement still counting as Spent;
  alert priority and the no-budget case; and over-budget buttons
  asking but never being blocked. Thirteen normal tests were added
  afterwards (page figures and formula, no-budget page, HTMX re-render
  on status and price changes, errors on the right row, setting and
  clearing the budget, unticking "No budget", negative budget,
  redirect without HTMX, owner/POST/login rules on the budget URL, bar
  segments and no-budget buttons). The suite has 87 passing tests.
  Ruff, `manage.py check`, `makemigrations --check` (no migration
  needed) and the Tailwind build are clean. The user checked the phase
  manually in the browser and it passed.
- **Deviations:** None. All three proposed TDD behaviors and each RED
  test were approved without changes. The agent made these choices
  itself and said so when it made them:
  - It added the `/vehicles/<pk>/budget/` URL, which isn't in the
    plan's URL list, because the plan asks for a budget field with a
    "No budget" option on the card.
  - It used the browser's `confirm()` dialog (HTMX `hx-confirm`)
    instead of the prototype's modal.
  - It followed the prototype's rule that only moves using new money
    ask for confirmation.
  - It removed the "Build budget" item from the vehicle header, because
    it sat outside the re-rendered area and would go stale.
- **Sideways:**
  - **Corrupted git files.** At the start of the session, git reported
    "your current branch appears to be broken". `.git/refs/heads/main`,
    `.git/refs/remotes/origin/main` and `.git/index` were zero-filled,
    most likely by OneDrive sync, and the last line of the reflog was
    blank. The agent didn't touch `.git`. It found that the "Complete
    Phase 5" commit (`a972cdc`) is intact, and left the repair to the
    user before committing.
  - **Slow first test run.** The first test run took over two minutes
    to start, so it was moved to the background. The test itself ran
    in under eight seconds.
  - **Wrong first RED.** The first RED run for behavior 3 failed with a
    `NameError` (a missing `reverse` import) instead of an assertion.
    The import was added without changing what the test checks.
  - **Two tests already passing.** In behavior 2, the two "no alert"
    cases and the no-budget test already passed against the stub. The
    agent said so when asking for approval and kept them as guards.
  - **"No budget" checkbox.** While building the budget form, the agent
    found that re-rendering the checkbox from the saved budget would
    tick "No budget" again as soon as the user unticked it. Typing a
    budget would then clear it. Now unticking with an empty field
    leaves the box unticked, and typing in the field unticks it.
  - **Alert class.** The class was first built at runtime
    (`alert-{{ level }}`), which Tailwind's scanner can miss. It was
    changed to literal class names.

## 2026-12-08 — Phase 5 (Status changes)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 5`
2. Yes I approve
3. Yes make it pass
4. Yes move onto behavior 2
5. Yes make it pass
6. Yes move onto behavior 3
7. Yes make it pass
8. It passed, Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Added `Part.TRANSITIONS`, a single table that maps each
  current status to its allowed targets and their button labels:
  Planned → Ordered ("Order") or Installed ("Install (bought
  in-store)"), Ordered → Installed ("Install") or Planned ("Cancel
  order"), Installed → Needs Replacement ("Flag: needs replacement"),
  and Needs Replacement → Installed ("Resolve"). `Part.change_status()`
  is the only way to change a status. It raises `ValidationError` ("A
  part can't go from X to Y.") for any move not in the table, including
  unknown statuses, and saves nothing in that case. An
  `allowed_transitions` property feeds the template. The new
  POST-only, owner-scoped view at `/parts/<pk>/status/` returns the
  re-rendered row over HTMX. On a disallowed move, the row shows the
  error under the badge and keeps the real status. Without HTMX, the
  view redirects to the vehicle page with a flash message. The parts
  table gained a "Change status" column that shows only the allowed
  buttons. TDD covered three behaviors: the full 12-pair transition
  matrix plus an unknown status; a disallowed POST from a stale page
  showing the error and leaving the part unchanged; and each row
  showing exactly the allowed buttons with the agreed labels. Five
  normal tests were added afterwards: an allowed POST updates the badge
  and buttons, the redirect without HTMX, GET gives 405, another user's
  part gives 404, and login is required. The suite has 65 passing
  tests. Ruff, `manage.py check`, `makemigrations --check` (no
  migration needed) and the Tailwind build are clean. The user checked
  the phase manually in the browser and it passed.
- **Deviations:** None. All three proposed TDD behaviors and each RED
  test were approved without changes. The agent chose to return the
  disallowed-transition error as a 200 response containing the row,
  not a 400, because HTMX doesn't swap 4xx responses by default. It
  said so when asking for approval; the API in Phase 12 will still
  return 400.
- **Sideways:** Nothing failed. To get RED runs that failed on
  assertions, the agent first added a `change_status()` that did
  nothing and a view stub that returned an empty 200. The manual check
  steps note that typing the status URL into the browser sends a GET,
  so it gives 405, not 404; the cross-user 404 for a POST is covered by
  a test.

## 2026-12-08 — Phase 4 (Parts and tags)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 4`
2. Yes I approve those three
3. Yes make it pass
4. Yes go ahead
5. Yes make it pass
6. Yes move onto behavior 3
7. Yes make it pass
8. Yes go ahead
9. It passed, Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Added the global `Tag` model (unique name) and a data
  migration that seeds Engine, Drivetrain, Suspension, Electrical,
  Brakes and Interior. Tags can be managed only in the Django admin.
  Added the `Part` model: vehicle, name, a decimal `price` whose
  validator says "Price cannot be negative.", status choices defaulting
  to Planned, tags, notes, date and timestamps. Its badge colors are
  info, warning, success and error. An `in_status_order()` queryset
  sorts Planned → Ordered → Installed → Needs Replacement, then by
  creation. `PartForm` and `PartPriceForm` have no status field. New
  owner-scoped views: add part (always saved as Planned), edit,
  delete with a confirmation page, and an HTMX inline price edit at
  `/parts/<pk>/price/` that returns the re-rendered row
  (`partials/part_row.html`). An invalid price returns the row with
  the error and the saved price; a request without HTMX is redirected.
  The vehicle page now shows the parts table and an add-part form.
  Parts and tags are registered in the admin. The receipt field and
  the `replaces` link were left for Phases 9 and 7. TDD covered three
  behaviors: new parts are always saved as Planned (even when `status`
  is posted), inline price edits save valid prices and reject negative
  ones, and another user's parts are 404 on all seven add, edit, price
  and delete requests. Seven normal tests were added afterwards (seed
  tags, no status field on either form, editing never changes status,
  invalid add saves nothing, delete needs a POST, table order, badge
  colors and only that vehicle's parts, and distinct badge classes).
  The suite has 45 passing tests. Ruff, `manage.py check`,
  `makemigrations --check` and the Tailwind build are clean, and the
  dev database was migrated. The user checked the phase manually in
  the browser and it passed.
- **Deviations:** None. All three proposed TDD behaviors and each RED
  test were approved without changes. The agent chose the error
  message "Price cannot be negative." instead of Django's default
  message and said so when asking for approval.
- **Sideways:** The first RED run for behavior 1 raised `DoesNotExist`
  instead of failing an assertion. The agent rewrote the lookup as an
  explicit count assertion, without changing what the test checks.
  For behaviors 2 and 3, the view stubs raised `NotImplementedError`,
  so they were replaced with empty 200 responses so that the RED runs
  failed on assertions. Adding the custom validator message changed
  the model, so the uncommitted `0002_tag_part` migration was
  regenerated before the dev database was migrated. While fixing the
  price view, the agent found that a failed validation had already
  written the rejected value onto the in-memory part, so the view
  reloads the part before rendering the row. In the browser, the price
  input's `min="0"` usually stops a negative price before the server
  sees it, so the server-side message is covered by the test.

## 2026-12-08 — Phase 3 (VIN decode via NHTSA vPIC)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 3`
2. Approved. Go ahead with those three TDD behaviors for Phase 3
3. Yes I approve
4. Yes go ahead
5. Yes
6. Yes, approve
7. YEs go ahead
8. Yes go ahead
9. It passed, Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Added `garage/vin.py`, an isolated service whose
  `decode_vin()` calls vPIC `DecodeVinValues` with `format=json` and a
  5-second timeout using the standard library's `urllib` (no new
  dependency). A result counts as a success only when the comma-separated
  `ErrorCode` contains `0` and `ModelYear`, `Make` and `Model` are
  non-blank (and the year is numeric). It maps those plus `DisplacementL`
  (rounded to one decimal, e.g. `3.0`), `EngineCylinders` and
  `EngineModel` to the `VehicleForm` field names. Every failure (timeout,
  network or HTTP error, non-200, bad JSON, empty `Results`, non-zero
  error code, missing core field) is returned with a message ending
  "You can enter the details by hand." and never raised. Added the
  login-required, POST-only `/vehicles/decode-vin/` view. It skips the
  lookup for a malformed VIN, keeps what the user already typed, lays the
  decoded values over it in an unbound form, and saves nothing. Added
  `templates/partials/vehicle_form_fields.html` with the HTMX "Decode
  VIN" button, a spinner and a success or warning alert; the add and edit
  pages include it so both render the same fields. TDD covered three
  behaviors (clean decode mapping, the failure cases as one parametrized
  test, and the decode view); two normal tests were added afterwards
  (malformed VIN makes no network call, GET returns 405). The suite has
  35 passing tests. Ruff, `manage.py check`, `makemigrations --check` and
  the Tailwind build are clean. A live run against vPIC matched the
  mocks: `1HGCM82693A004176` decoded to 2003 HONDA Accord 3.0 L 6-cyl
  J30A4, and `1HGCM82633A004176` and a made-up VIN fell back. The user
  checked the phase manually in the browser and it passed.
- **Deviations:** None. All three proposed TDD behaviors and each RED
  test were approved without changes. The agent asked the user to
  confirm one choice built into test 1, rounding displacement to one
  decimal place instead of storing vPIC's raw `2.998832712`, and the user
  approved it.
- **Sideways:** In the RED run for behavior 2, three cases failed on an
  assertion and six raised exceptions (`ValueError`, `HTTPError`,
  `TimeoutError`, `URLError`, `IndexError`). The agent kept those as RED
  because "never raises" is the behavior under test, and said so when
  asking for approval. `ruff format` on Python 3.14 rewrote
  `except (OSError, ValueError, ...)` to the PEP 758 form
  `except OSError, ValueError, ...`, which behaves the same. The browser
  side (HTMX swap without a page reload) is covered only by the user's
  manual check, not by an automated test.

## 2026-12-08 — Phase 2 (vehicles with manual entry)

### Prompts
1. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 2`
2. Yes, go ahead
3. Yes approved make it pass
4. Yes, go ahead to Test 2.
5. Approved. Make Test 2 pass and proceed to Test 3.
6. Approved. Make it  pass and finish building the rest of Phase 2.
7. It passed. Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Added the `Vehicle` model and migration `garage/0001_vehicle`:
  VIN, year, make, model, optional engine fields (displacement, cylinders,
  engine model), nickname, an optional non-negative `Decimal` budget,
  timestamps, and a unique (owner, VIN) constraint. Added `VehicleForm`
  (`garage/forms.py`), which uppercases the VIN, checks it against a
  17-character pattern with no I/O/Q, and rejects a VIN already in the
  same owner's garage with a form error (the database constraint stays as
  a backstop). Added owner-scoped list, create, detail, edit and delete
  views at the planned URLs, with DaisyUI templates. Delete needs a POST
  from the confirmation page. Every single-vehicle lookup goes through
  `_get_vehicle()`, which returns 404 for another user's vehicle. Vehicles
  are registered in the admin. Three behaviors were built with TDD (VIN
  format and uppercasing, duplicate VIN per owner, cross-user 404s), and
  10 normal tests were added afterwards; the suite has 22 passing tests.
  Ruff, `manage.py check` and `makemigrations --check` are clean. The user
  checked the phase manually in the browser and it passed.
- **Deviations:** None. All three proposed TDD behaviors and each RED test
  were approved without changes.
- **Sideways:** While styling the form, the agent first added `input-error`
  classes by reading `self.errors` inside `VehicleForm.__init__`, which
  would have run validation while the form was still being built. The
  agent noticed this on review, before running anything, and removed it;
  errors are shown as text under each field instead. For test 3, the
  views were first written without the owner filter on purpose, so the
  RED test could show an intruder getting a 200 response. The VIN check
  digit is not validated (the plan only asks for length and characters).

## 2026-12-08 — CLAUDE.md and Phase 1 (project setup and accounts)

### Prompts
1. Create the initial CLAUDE.md for this project. Keep it to about 20-30 lines. Include only: (1) a one-line project description, (2) the approved technology stack and package manager, (3) durable, project-wide architecture decisions already established in the PRD, (4) short pointers to the PRD, plan, and prototypes instead of repeating their details. Do not add commands yet because the project tooling has not been installed or verified. Do not predict project structure, paths, template conventions, URL conventions, or testing commands that do not exist yet. Do not copy business requirements, user stories, implementation phases, rejected alternatives, or detailed feature rules into CLAUDE.md. Do not invent new architectural conventions.
2. `/implement @prd/gearlog.md @plans/gearlog.md implement Phase 1`
3. Yes I approve
4. Approved. Make Test 1 pass and proceed to Test 2.
5. Approved. Make Test 2 pass and proceed to Test 3.
6. Option 1. Keep it as a regression test and finish the rest of Phase 1.
7. It passed, please update CLAUDE.md, and log this session to PROMPTS.md.
wwwwwwwwwwwwwwwwwwwww
### Summary
- **Outcome:** `CLAUDE.md` was created (stack, PRD architecture
  decisions, pointers), then extended after browser verification with
  the Phase 1 commands and the real project layout. Phase 1 was built
  with uv on Python 3.14 and Django 6.1: the `config` project, the
  `accounts`, `garage` and `api` apps, a custom `User` in the first
  migration, username/password registration (logs in and redirects to
  `/vehicles/`), login with `next`, POST-only logout, a login-required
  placeholder garage page with `/` redirecting to it, a base layout
  whose navbar changes with login state, Tailwind + DaisyUI built by
  django-tailwind-cli, HTMX 2.0.4 vendored in `assets/js/`, and Ruff and
  pytest settings in `pyproject.toml`. TDD covered registration and the
  anonymous redirect; 9 tests pass, Ruff is clean, `manage.py check`
  and `makemigrations --check` pass, and the user confirmed the
  browser checks. Nothing has been committed yet.
- **Deviations:** The user approved all three proposed TDD behaviors.
  Test 3 (logout only on POST) passed on its first run because Django's
  built-in `LogoutView` already rejects GET; the agent declined to fake
  a RED and the user chose to keep it as a regression test (option 1).
- **Sideways:** During scaffolding the agent added `@login_required` to
  the garage view before Test 2 existed, which would have made Test 2
  pass without a RED; it removed the decorator to get a real failure
  and then restored it. Test 1's first run failed on a missing
  `success_url` rather than an assertion, so that was fixed first.
  `django-tailwind-cli` warned that daisyUI via tailwind-cli-extra is
  deprecated, so plugin mode is used instead. `manage.py tailwind
  config` crashed on the Windows console's cp1252 encoding (emoji in
  its output); setting `PYTHONIOENCODING=utf-8` works around it. The
  first `ruff format` + `ruff check --fix` pass left two files needing
  another format run. The Tailwind CSS was first built before the
  templates existed and had to be rebuilt.

## 2026-12-08 — PRD and 12-phase implementation plan for GearLog

### Prompts
1. `/to-prd Read our completed /grill-me interview decisions in PROMPTS.md, along with project-idea.md, docs/research/vin-api.md (NHTSA vPIC), and both prototypes (prototypes/budget-and-status.html and Layout 1 from prototypes/history-layout.html), and turn them into the PRD.`
2. `/prd-to-plan Create the phased implementation plan from prd/gearlog.md.`
3. Merge 10 and 11 and merge 13 and 14 so it is 12 phases total, keep Phase 6 together as-is, and keep the current phase order.
4. Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Two new files were written; neither has been committed
  and no code was written.
  `prd/gearlog.md` has 88 user stories and
  covers implementation decisions, out-of-scope items and further
  notes. It includes the vPIC decode rules, the transition table, the
  budget formulas with the $1,000 / $700 / $400 scenario, the History
  page as Layout 1, receipt privacy, the deletion rules, the DRF API and
  the test list. `plans/gearlog.md` lists the durable decisions (apps,
  namespaced pk-based URLs, models and relationships, 404 ownership
  rule, shared status and budget logic). It then has 12 tracer-bullet
  phases, each with user stories and acceptance criteria: setup and
  accounts → vehicles → VIN decode → parts and tags → status changes →
  budget panel → create replacement → maintenance → receipts → history
  page → API read → API writes, status action, budget endpoint and demo
  script.
- **Deviations:** The agent first proposed 14 phases. The user merged
  the two History phases (10 + 11) and the two API write phases
  (13 + 14). The user also kept Phase 6 (budget) as one phase instead of
  splitting it as the agent offered, and kept the original order.
- **Sideways:** The grill-me decision table and the agreed field list
  were never saved to the repo; PROMPTS.md has only a summary. The
  PRD's field list was therefore rebuilt from the prototypes, and the
  agent flagged five assumptions to confirm:
  - username login
  - the linked "Create replacement" flow
  - the direct Planned → Installed transition, which comes from the
    prototype
  - the reconstructed field list
  - keeping a replacement part (with its link cleared) when the
    original is deleted

  These are still unconfirmed and the plan builds on them. The PRD also
  adds a few details that weren't explicitly discussed: VIN character
  validation (no I/O/Q), a receipt size cap, a 10% low-budget notice
  taken from the prototype, and history filters kept in the URL.

## 2026-12-08 — Interactive HTML prototypes: build budget/status and /history/ layouts

### Prompts
1. Build two self-contained interactive HTML/Tailwind/DaisyUI prototypes in prototypes/ to test our core UI layouts and logic before writing the PRD:

   1. prototypes/budget-and-status.html — An interactive prototype for a single vehicle's Build Budget panel and Parts list so I can test the exact budget math, plus a toggle showing a separate Routine Maintenance total that does not affect the build budget.
   2. prototypes/history-layout.html — An interactive prototype comparing two layouts. Layout 1: clean single table with a Parts / Service segmented toggle and top filter bar vs. Layout 2: split side-by-side cards for the /history/ page with keyword search, vehicle filter, tag pills, status filter, and sorting.

   Do not modify any existing files outside prototypes/.
2. Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** Two single-file prototypes were created in `prototypes/`
  (not committed). They load Tailwind 3.4.16 and DaisyUI 4.12.10 from a
  CDN and use plain JavaScript with no backend.
  `budget-and-status.html` has a Build Budget panel with a stacked
  bar, number cards and a formula line (Available now = Budget − Spent −
  Committed; After plans = Available now − Planned). Its parts table has
  inline price editing and shows only the status buttons allowed by the
  transition table. A "Plan replacement" button adds a linked Planned
  part. The page also has a "No budget" option, a change log showing
  how each action moves the totals, and a Routine Maintenance toggle
  whose total stays separate from the budget. A "Load BR6 scenario"
  button sets a $1,000 budget with $700 installed. Adding the $400 part
  then gives: Planned leaves Available at $300 and After plans at
  −$100 (warning); Ordered takes Available to −$100 (confirm box);
  Installed doesn't change Available. `history-layout.html` has tabs
  for the two layouts with shared filters (keyword search with
  highlighting, vehicle, part status, sort, match-any tag pills and
  removable chips) on seeded sample data. Layout 1 is one paginated
  table with a Parts/Service toggle; Layout 2 is two paginated cards
  side by side. Only `prototypes/` and this log were changed.
- **Deviations:** No recommendations were overridden and no questions
  were asked. Without being asked, the agent added two checkboxes to
  the budget page (Needs Replacement counts as spent; block vs. warn
  when going over budget) and a BR6 scenario button. Planned → Installed
  is allowed directly (for parts bought in a store); check this against
  the transition table from the grill-me session.
- **Sideways:** The JavaScript was never run. Node isn't installed, so
  the syntax check failed to start, and no browser test was done.
  Opening the files is the first real test. While re-reading, the agent
  replaced the stacked bar's DaisyUI tooltips with plain `title`
  attributes, because the bar's `overflow-hidden` would have cut them
  off. The final reply listed Needs Replacement counting as spent,
  warning instead of blocking, and the linked replacement flow as
  "open questions", although the grill-me session had already settled
  them. The prototype's defaults do match those decisions. The vehicle
  header uses VIN `1HGCM82633A004176`, which the research session found
  fails its check digit (`1HGCM82693A004176` is the valid one).

## 2026-12-08 — VIN decoder API research (vPIC vs. Auto.dev vs. CarMD)

### Prompts
1. `/research Compare the NHTSA vPIC VIN Decoder API against at least one alternative VIN API (such as Auto.dev or CarMD) for GearLog—checking official documentation, free-tier terms/pricing, rate limits, authentication requirements, and exact JSON response fields for year, make, model, and engine. Save the cited findings to docs/research/vin-api.md.`
2. Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** A background agent wrote `docs/research/vin-api.md`
  (not committed), comparing NHTSA vPIC, Auto.dev and CarMD with cited
  sources. vPIC was checked with live calls: free, no key, `format=json`
  required for JSON, and `DecodeVinValues` returns string fields
  `ModelYear`, `Make`, `Model`, `DisplacementL`, `EngineCylinders` and
  `EngineModel`. Bad VINs still return HTTP 200, so success is read from
  `ErrorCode` ("0" = clean). Auto.dev (docs only, no key used): 1,000
  free calls/month at 5 req/s, Bearer key auth, internal-use-only terms,
  engine as a single string. Recommendation: vPIC `DecodeVinValues` with
  a short timeout and fallback to manual entry, matching the earlier
  grill-me decision; Auto.dev is the only realistic alternative.
- **Deviations:** None. No follow-up questions were asked.
- **Sideways:** The example VIN `1HGCM82633A004176` (written by the
  main agent into the research brief) fails its check digit; the
  corrected `1HGCM82693A004176` should be the test fixture. NHTSA's own
  pages conflict on rate limiting (the API page mentions a traffic rate
  control; the FAQ says no daily limit). CarMD's API hosts were
  unreachable and `carmd.com/api` returned 404, so its section relies on
  a December 2025 Internet Archive copy of its docs, and its free-tier
  size is unconfirmed (secondary sources conflict). The research agent
  did the work itself instead of spawning a further agent as the skill
  describes; this didn't affect the result. The main session reported
  the findings from the agent's summary without re-reading the file.

## 2026-12-08 — Grill-me design interview for GearLog (14 decisions)

### Prompts
1. `/skills`
2. `/grill-me project-idea.md`
3. Option 2
4. Option 1
5. Option 1, and yes I agree with the shared rules.
6. Option 1 and yes the transition table looks right
7. Option 1, and yes I agree with all the shared rules.
8. Option 1, and yes I agree that Needs Replacement parts still count as Spent and that going over budget only shows a warning.
9. Option 1, and yes I agree with all the shared rules.
10. Option 1 and yes I agree with the three test cases.
11. Option 1
12. Option 1 and yes I agree with the proposed details.
13. Option 1, and yes, I agree with all the shared details.
14. Option 1, and no changes to the fields.
15. Option 1, and yes, I agree with the entire test coverage list.
16. Option 1
17. Write this session log to PROMPTS.md according to its instructions.

### Summary
- **Outcome:** No code was written. The interview settled 14 design
  decisions for GearLog: a custom `AbstractUser`; global admin-managed
  tags; an HTMX "Decode VIN" button using NHTSA vPIC with a manual
  fallback and VIN unique per owner; a part status transition table with
  `change_status()` and a linked "Create replacement" flow; a single
  decimal `price`; live budget groups (Spent = Installed + Needs
  Replacement, Committed = Ordered, Planned) that warn instead of block,
  with maintenance kept separate; one validated receipt per part or log,
  served only through ownership-checked views (404 for other users);
  cascading deletes with confirmation pages and `post_delete` +
  `on_commit` file cleanup; a `/history/` page with a Parts/Service
  toggle; a token-authenticated read/write DRF API with a status action
  and a budget endpoint; the proposed fields; pytest + pytest-django;
  and the apps `accounts`, `garage` and `api`. The full decision table
  is in the conversation's final summary. The suggested next step is
  `/to-prd`.
- **Deviations:** None. Every recommended option was accepted. Two
  follow-up sub-questions went unanswered, so the agent assumed the
  recommended defaults and said so: username login (Q1) and the linked
  "Create replacement" flow for Needs Replacement parts (Q4, option a).
  These two should be confirmed.
- **Sideways:** Nothing failed. The `/skills` command reported "No
  changes". Page layout and visual design (DaisyUI) and Ruff settings
  were not discussed.