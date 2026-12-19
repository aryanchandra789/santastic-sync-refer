"""Creates the 11-table DynamoDB schema and TTLs in local ExtendDB (or a custom endpoint)."""

import argparse
import os
from pathlib import Path
import sys
import time
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.adapters.dynamodb_repo import (
    DEFAULT_LOCAL_ACCESS_KEY_ID,
    DEFAULT_LOCAL_SECRET_ACCESS_KEY,
    DEFAULT_TABLE_NAMES,
)
from app.config import DEFAULT_EXTENDDB_ENDPOINT


def _resolve_table_names() -> dict[str, str]:
    return {
        "users": os.environ.get("USERS_TABLE", DEFAULT_TABLE_NAMES["users"]),
        "events": os.environ.get("EVENTS_TABLE", DEFAULT_TABLE_NAMES["events"]),
        "participants": os.environ.get("PARTICIPANTS_TABLE", DEFAULT_TABLE_NAMES["participants"]),
        "prior_year_emails": os.environ.get(
            "PRIOR_YEAR_EMAILS_TABLE", DEFAULT_TABLE_NAMES["prior_year_emails"]
        ),
        "wishlists": os.environ.get("WISHLISTS_TABLE", DEFAULT_TABLE_NAMES["wishlists"]),
        "wishlist_images": os.environ.get(
            "WISHLIST_IMAGES_TABLE", DEFAULT_TABLE_NAMES["wishlist_images"]
        ),
        "assignment_versions": os.environ.get(
            "ASSIGNMENT_VERSIONS_TABLE", DEFAULT_TABLE_NAMES["assignment_versions"]
        ),
        "assignments": os.environ.get("ASSIGNMENTS_TABLE", DEFAULT_TABLE_NAMES["assignments"]),
        "recovery_cases": os.environ.get(
            "RECOVERY_CASES_TABLE", DEFAULT_TABLE_NAMES["recovery_cases"]
        ),
        "invitations": os.environ.get("INVITATIONS_TABLE", DEFAULT_TABLE_NAMES["invitations"]),
        "notifications": os.environ.get(
            "NOTIFICATIONS_TABLE", DEFAULT_TABLE_NAMES["notifications"]
        ),
    }


def _wait_for_existing_tables(client: Any, wait_seconds: float) -> set[str]:
    deadline = time.monotonic() + max(0.0, wait_seconds)
    while True:
        try:
            return set(client.list_tables().get("TableNames", []))
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)


def _ensure_ttl(client: Any, table_name: str, attribute_name: str) -> None:
    try:
        desc = client.describe_time_to_live(TableName=table_name).get("TimeToLiveDescription", {})
        if desc.get("TimeToLiveStatus") in {"ENABLED", "ENABLING"}:
            return
    except Exception:
        pass

    try:
        client.update_time_to_live(
            TableName=table_name,
            TimeToLiveSpecification={
                "Enabled": True,
                "AttributeName": attribute_name,
            },
        )
        print(f"Enabled TTL ({attribute_name}) on table: {table_name}")
    except Exception as exc:
        resp = getattr(exc, "response", None)
        code = (resp.get("Error") or {}).get("Code", "") if isinstance(resp, dict) else ""
        if code == "ValidationException" and "already enabled" in str(exc).lower():
            return
        print(f"Warning: could not configure TTL on {table_name}: {exc}", file=sys.stderr)


def create_tables(
    endpoint_url: str = DEFAULT_EXTENDDB_ENDPOINT,
    region: str = "ap-south-1",
    wait_seconds: float = 15.0,
    client: Any = None,
) -> list[str]:
    if client is None:
        import boto3

        client = boto3.client(
            "dynamodb",
            region_name=region,
            endpoint_url=endpoint_url,
            aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID") or DEFAULT_LOCAL_ACCESS_KEY_ID,
            aws_secret_access_key=(
                os.environ.get("AWS_SECRET_ACCESS_KEY") or DEFAULT_LOCAL_SECRET_ACCESS_KEY
            ),
        )

    table_names = _resolve_table_names()
    existing = _wait_for_existing_tables(client, wait_seconds=wait_seconds)

    specs = [
        {
            "TableName": table_names["users"],
            "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "user_id", "AttributeType": "S"},
                {"AttributeName": "email_normalized", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI_UserEmail",
                    "KeySchema": [{"AttributeName": "email_normalized", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": table_names["events"],
            "KeySchema": [{"AttributeName": "event_id", "KeyType": "HASH"}],
            "AttributeDefinitions": [{"AttributeName": "event_id", "AttributeType": "S"}],
        },
        {
            "TableName": table_names["participants"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "user_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "user_id", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI_UserMemberships",
                    "KeySchema": [
                        {"AttributeName": "user_id", "KeyType": "HASH"},
                        {"AttributeName": "event_id", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": table_names["prior_year_emails"],
            "KeySchema": [
                {"AttributeName": "registry_scope", "KeyType": "HASH"},
                {"AttributeName": "email_normalized", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "registry_scope", "AttributeType": "S"},
                {"AttributeName": "email_normalized", "AttributeType": "S"},
            ],
        },
        {
            "TableName": table_names["wishlists"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "owner_user_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "owner_user_id", "AttributeType": "S"},
            ],
        },
        {
            "TableName": table_names["wishlist_images"],
            "KeySchema": [
                {"AttributeName": "image_id", "KeyType": "HASH"},
                {"AttributeName": "chunk_index", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "image_id", "AttributeType": "S"},
                {"AttributeName": "chunk_index", "AttributeType": "N"},
            ],
        },
        {
            "TableName": table_names["assignment_versions"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "version", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "version", "AttributeType": "N"},
            ],
        },
        {
            "TableName": table_names["assignments"],
            "KeySchema": [
                {"AttributeName": "event_id_version", "KeyType": "HASH"},
                {"AttributeName": "giver_user_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id_version", "AttributeType": "S"},
                {"AttributeName": "giver_user_id", "AttributeType": "S"},
            ],
        },
        {
            "TableName": table_names["recovery_cases"],
            "KeySchema": [
                {"AttributeName": "event_id", "KeyType": "HASH"},
                {"AttributeName": "recovery_case_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "event_id", "AttributeType": "S"},
                {"AttributeName": "recovery_case_id", "AttributeType": "S"},
            ],
        },
        {
            "TableName": table_names["invitations"],
            "KeySchema": [{"AttributeName": "token_hash", "KeyType": "HASH"}],
            "AttributeDefinitions": [
                {"AttributeName": "token_hash", "AttributeType": "S"},
                {"AttributeName": "event_id", "AttributeType": "S"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI_EventInvites",
                    "KeySchema": [{"AttributeName": "event_id", "KeyType": "HASH"}],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
        {
            "TableName": table_names["notifications"],
            "KeySchema": [
                {"AttributeName": "recipient_user_id", "KeyType": "HASH"},
                {"AttributeName": "created_at_notif_id", "KeyType": "RANGE"},
            ],
            "AttributeDefinitions": [
                {"AttributeName": "recipient_user_id", "AttributeType": "S"},
                {"AttributeName": "created_at_notif_id", "AttributeType": "S"},
            ],
        },
    ]

    created: list[str] = []
    for spec in specs:
        name = spec["TableName"]
        if name in existing:
            continue
        client.create_table(BillingMode="PAY_PER_REQUEST", **spec)
        created.append(name)
        print(f"Created DynamoDB table: {name}")

    # Configure 1-year retention TTLs matching infra/template.yaml (Locked Decision D-032)
    for logical_key in ("prior_year_emails", "assignments"):
        _ensure_ttl(client, table_names[logical_key], "expires_at")

    return created


def main() -> int:
    default_endpoint = (
        os.environ.get("DYNAMODB_ENDPOINT", "").strip()
        or os.environ.get("EXTENDDB_ENDPOINT", "").strip()
        or DEFAULT_EXTENDDB_ENDPOINT
    )
    parser = argparse.ArgumentParser(
        description="Initialize Santastic Sync's 11 DynamoDB tables in local ExtendDB."
    )
    parser.add_argument(
        "--endpoint",
        default=default_endpoint,
        help=f"ExtendDB / DynamoDB endpoint URL (default: {DEFAULT_EXTENDDB_ENDPOINT}).",
    )
    parser.add_argument(
        "--region",
        default=os.environ.get("AWS_REGION", "ap-south-1"),
        help="AWS region name (default: ap-south-1).",
    )
    parser.add_argument(
        "--wait-seconds",
        type=float,
        default=15.0,
        help="Maximum seconds to wait for ExtendDB readiness (default: 15).",
    )
    args = parser.parse_args()
    create_tables(
        endpoint_url=args.endpoint,
        region=args.region,
        wait_seconds=args.wait_seconds,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
