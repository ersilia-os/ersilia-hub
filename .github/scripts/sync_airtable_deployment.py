"""Sync the Airtable Models table's "Deployment" multi-select with the models enabled on the hub.

A model gets the "Online" option when it is enabled on hub.ersilia.io and loses it when it
is not. Every other option (e.g. "Local") is left untouched.

Environment:
    AIRTABLE_API_KEY   Airtable token with read/write access to the Models base (required)
    HUB_API_URL        default https://hub.ersilia.io/api
    AIRTABLE_BASE_ID   default appR6ZwgLgG8RTdoU (Ersilia Model Hub base)
    AIRTABLE_TABLE     default Models
    DRY_RUN            "true" to only print the changes

Usage:
    python sync_airtable_deployment.py [--dry-run]
"""

import os
import sys
import time

import requests

HUB_API_URL = os.environ.get("HUB_API_URL", "https://hub.ersilia.io/api").rstrip("/")
AIRTABLE_API_URL = "https://api.airtable.com/v0"
AIRTABLE_BASE_ID = os.environ.get("AIRTABLE_BASE_ID", "appR6ZwgLgG8RTdoU")
AIRTABLE_TABLE = os.environ.get("AIRTABLE_TABLE", "Models")

IDENTIFIER_FIELD = "Identifier"
DEPLOYMENT_FIELD = "Deployment"
ONLINE_OPTION = "Online"

MAX_RECORDS_PER_PATCH = 10  # Airtable API limit
REQUEST_INTERVAL_SECONDS = 0.25  # Airtable allows 5 requests/s per base
TIMEOUT = 30


def fetch_online_model_ids() -> set[str]:
    response = requests.get(f"{HUB_API_URL}/models/online", timeout=TIMEOUT)
    response.raise_for_status()

    return set(response.json()["items"])


def fetch_airtable_records(token: str) -> list[dict]:
    records = []
    offset = None

    while True:
        params = [
            ("fields[]", IDENTIFIER_FIELD),
            ("fields[]", DEPLOYMENT_FIELD),
            ("pageSize", "100"),
        ]

        if offset is not None:
            params.append(("offset", offset))

        response = requests.get(
            f"{AIRTABLE_API_URL}/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE}",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        body = response.json()

        records.extend(body.get("records", []))
        offset = body.get("offset")

        if offset is None:
            return records

        time.sleep(REQUEST_INTERVAL_SECONDS)


def patch_airtable_records(token: str, updates: list[tuple[str, list[str]]]):
    """updates = [(record id, full list of Deployment options)]"""
    for i in range(0, len(updates), MAX_RECORDS_PER_PATCH):
        batch = updates[i : i + MAX_RECORDS_PER_PATCH]

        response = requests.patch(
            f"{AIRTABLE_API_URL}/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE}",
            json={
                "records": [
                    {"id": record_id, "fields": {DEPLOYMENT_FIELD: options}}
                    for record_id, options in batch
                ]
            },
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            timeout=TIMEOUT,
        )
        response.raise_for_status()

        time.sleep(REQUEST_INTERVAL_SECONDS)


def compute_options(current: list[str], online: bool) -> list[str]:
    """Deployment options with Online added / removed, everything else preserved."""
    options = [option for option in current if option != ONLINE_OPTION]

    if online:
        options.append(ONLINE_OPTION)

    return options


def compute_updates(records: list[dict], online_ids: set[str]):
    """Return (updates, added ids, removed ids, online ids missing in Airtable)."""
    updates, added, removed = [], [], []
    seen_ids = set()

    for record in records:
        fields = record.get("fields", {})
        identifier = fields.get(IDENTIFIER_FIELD)

        if not isinstance(identifier, str) or identifier.strip() == "":
            continue

        identifier = identifier.strip()
        seen_ids.add(identifier)

        current = fields.get(DEPLOYMENT_FIELD)
        current = list(current) if isinstance(current, list) else []

        online = identifier in online_ids
        new_options = compute_options(current, online)

        if set(new_options) == set(current):
            continue

        updates.append((record["id"], new_options))
        (added if online else removed).append(identifier)

    return updates, sorted(added), sorted(removed), sorted(online_ids - seen_ids)


def main() -> int:
    dry_run = "--dry-run" in sys.argv or os.environ.get("DRY_RUN", "").lower() == "true"

    token = os.environ.get("AIRTABLE_API_KEY")

    if not token:
        print("ERROR: AIRTABLE_API_KEY is not set")
        return 1

    online_ids = fetch_online_model_ids()
    print(f"{len(online_ids)} models enabled on the hub")

    if len(online_ids) == 0:
        # Safety net: most likely the hub is misbehaving, and syncing would strip
        # Online from every record.
        print("ERROR: hub returned no enabled models, refusing to sync")
        return 1

    records = fetch_airtable_records(token)
    print(f"{len(records)} records in Airtable {AIRTABLE_TABLE}")

    updates, added, removed, missing = compute_updates(records, online_ids)

    print(f"{ONLINE_OPTION} to add ({len(added)}): {', '.join(added) or '-'}")
    print(f"{ONLINE_OPTION} to remove ({len(removed)}): {', '.join(removed) or '-'}")

    if missing:
        print(
            f"WARNING: enabled on the hub but not in Airtable ({len(missing)}): {', '.join(missing)}"
        )

    if dry_run:
        print("Dry run, no changes written")
        return 0

    if updates:
        patch_airtable_records(token, updates)

    print(f"Updated {len(updates)} Airtable records")

    return 0


if __name__ == "__main__":
    sys.exit(main())
