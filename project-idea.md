# Project Objectives
This is a new Django application named GearLog. It is a personal vehicle maintenance and performance build tracker where car owners and DIY builders log in to manage their own private garage, track routine maintenance and aftermarket parts, upload receipt photos or PDFs, and stay on top of their build budgets.

# Technology Stack
- Python and Django
- SQLite for the database
- uv for package management
- Tailwind CSS and DaisyUI with django-tailwind-cli
- HTMX for page interactions 
- Django REST Framework for an internal API and a Python demo script
- External VIN decoder API  with a manual entry fallback
- Ruff for linting and formatting
- Automated tests using pytest or Django tests

# Business Requirements
1. Users must register, log in, and log out, and every user can only view, edit, or delete their own vehicles, parts, maintenance logs, and uploaded receipt files.
2. Users add vehicles to their garage by entering a 17-character VIN that pulls year, make, and model, from an external API (or lets the user fill them in manually if the lookup fails), and duplicate VINs are blocked within the same user's garage.
3. Each vehicle has many maintenance logs and aftermarket build parts (one-to-many), and logs/parts can be labeled with multiple category tags like Engine, Drivetrain, Suspension, and Electrical (many-to-many).
4. Users can upload optional receipt images or PDFs onto maintenance logs and parts, and we must make sure a second logged-in user cannot open another owner's uploaded receipt files.
5. Aftermarket parts move through clear statuses (`Planned`, `Ordered`, `Installed`, and `Needs Replacement`), and we need to decide which status changes are allowed and how an owner tracks a part that still needs replacement.
6. Each vehicle can have an optional build budget, and we need to walk through exact budget rules. For example, if a car has a $1,000 budget with $700 already installed and the user plans, orders, and installs a $400 part, what GearLog shows before ordering, what changes when it is installed, what happens if a price is edited later, and whether routine maintenance costs count toward the build budget or stay separate.
7. We need to decide which records such as vehicles, installed parts, maintenance logs, or tags that users are allowed to delete and what happens to linked items or receipt files when they do.
8. The main service and parts history list must support keyword search, filtering by vehicle, status, and category tag, sorting, and pagination.
9. We need an internal token-authenticated DRF API so external scripts can inspect or update records safely under the same ownership rules.