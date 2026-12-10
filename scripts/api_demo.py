"""GearLog API demo: get a token, list vehicles, add a part, order it and print the budget.

Uses only the Python standard library. Start the dev server first, then run:

    uv run python scripts/api_demo.py --username <you>

The password is asked for (or read from GEARLOG_PASSWORD). Pass --token instead to skip
the password entirely. The demo part is left in your garage so you can see it on the
website; delete it there, or rerun with --cleanup to have the script delete it at the end.
"""

import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.request
from decimal import Decimal


class ApiError(Exception):
    def __init__(self, status, body):
        super().__init__(f"HTTP {status}: {body}")
        self.status = status
        self.body = body


class GearLogClient:
    def __init__(self, base_url, token=None):
        self.base_url = base_url.rstrip("/") + "/api/"
        self.token = token

    def request(self, method, path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(self.base_url + path, data=body, method=method)
        req.add_header("Accept", "application/json")
        if body is not None:
            req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Token {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise ApiError(exc.code, exc.read().decode(errors="replace")) from exc
        return json.loads(raw) if raw else None

    def login(self, username, password):
        self.token = self.request("POST", "token/", {"username": username, "password": password})[
            "token"
        ]
        return self.token


def vehicle_label(vehicle):
    base = f"{vehicle['year']} {vehicle['make']} {vehicle['model']}"
    return f"{vehicle['nickname']} ({base})" if vehicle["nickname"] else base


def money(value):
    """'-100.00' -> '-$100.00'; None (no budget set) -> 'n/a'. Plain ASCII for any console."""
    if value is None:
        return "n/a"
    amount = Decimal(value)
    return f"{'-' if amount < 0 else ''}${abs(amount):,.2f}"


def print_budget(budget, out):
    for key, label in (
        ("budget", "Budget"),
        ("spent", "Spent"),
        ("committed", "Committed"),
        ("planned", "Planned"),
        ("available_now", "Available now"),
        ("after_plans", "After plans"),
    ):
        print(f"  {label:<14} {money(budget[key])}", file=out)


def run(
    client,
    *,
    vehicle_id=None,
    part_name="API demo part",
    price="49.99",
    cleanup=False,
    out=sys.stdout,
):
    """Run the demo against an authenticated client. Returns the created part."""
    vehicles = client.request("GET", "vehicles/")
    print(f"Your vehicles ({len(vehicles)}):", file=out)
    for vehicle in vehicles:
        print(f"  #{vehicle['id']}  {vehicle_label(vehicle)}  VIN {vehicle['vin']}", file=out)
    if not vehicles:
        print("Add a vehicle on the website first, then rerun the demo.", file=out)
        return None

    vehicle = (
        next((v for v in vehicles if v["id"] == vehicle_id), None) if vehicle_id else vehicles[0]
    )
    if vehicle is None:
        raise SystemExit(f"Vehicle #{vehicle_id} is not in your garage.")
    print(f"\nUsing #{vehicle['id']} {vehicle_label(vehicle)}", file=out)

    part = client.request(
        "POST", "parts/", {"vehicle": vehicle["id"], "name": part_name, "price": price}
    )
    print(
        f"Created part #{part['id']} {part['name']} (${part['price']}): {part['status']}", file=out
    )

    part = client.request("POST", f"parts/{part['id']}/status/", {"status": "ordered"})
    print(f"Changed status: {part['status']}", file=out)

    try:
        client.request("POST", f"parts/{part['id']}/status/", {"status": "needs_replacement"})
    except ApiError as exc:
        print(f"Disallowed change rejected as expected (HTTP {exc.status}): {exc.body}", file=out)

    print(f"\nBuild budget for {vehicle_label(vehicle)}:", file=out)
    print_budget(client.request("GET", f"vehicles/{vehicle['id']}/budget/"), out)

    if cleanup:
        client.request("DELETE", f"parts/{part['id']}/")
        print(f"\nDeleted demo part #{part['id']}.", file=out)
    return part


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--username")
    parser.add_argument("--token", default=os.environ.get("GEARLOG_TOKEN"))
    parser.add_argument("--vehicle", type=int, help="vehicle ID (default: your first vehicle)")
    parser.add_argument("--name", default="API demo part")
    parser.add_argument("--price", default="49.99")
    parser.add_argument("--cleanup", action="store_true", help="delete the demo part at the end")
    args = parser.parse_args(argv)

    client = GearLogClient(args.base_url, token=args.token)
    try:
        if not client.token:
            if not args.username:
                parser.error("give --username (or --token / GEARLOG_TOKEN)")
            password = os.environ.get("GEARLOG_PASSWORD") or getpass.getpass("Password: ")
            client.login(args.username, password)
            print(f"Got an API token for {args.username}.\n")
        run(
            client,
            vehicle_id=args.vehicle,
            part_name=args.name,
            price=args.price,
            cleanup=args.cleanup,
        )
    except ApiError as exc:
        raise SystemExit(f"API error: {exc}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"Can't reach {args.base_url}: is the dev server running? ({exc})"
        ) from exc


if __name__ == "__main__":
    main()
