"""DynamoDB multi-table backup export and restoration verification utility.

Per Locked Decision D-034 & SECURITY_PRIVACY.md Section 9:
  - Exports and restores the 11 multi-table DynamoDB stores with SHA-256 integrity verification.
  - Never prints assignment edges, emails, wishlists, or personal data to stdout or logs;
    reports only item counts and cryptographic manifest digests.

Usage:
  # Export tables to a local backup archive file (protect file permissions at rest):
  python backend/scripts/backup_restore_dynamodb.py export --output backup.json

  # Verify backup archive integrity without mutating tables:
  python backend/scripts/backup_restore_dynamodb.py verify --input backup.json

  # Restore backup archive into target tables (e.g. disaster-recovery rehearsal):
  python backend/scripts/backup_restore_dynamodb.py restore --input backup.json
"""

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import boto3

from app.adapters.dynamodb_repo import (
    DEFAULT_LOCAL_ACCESS_KEY_ID,
    DEFAULT_LOCAL_SECRET_ACCESS_KEY,
    DEFAULT_TABLE_NAMES,
    _from_ddb_tree,
    _to_ddb_tree,
)
from app.config import load_settings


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


def _canonical_digest(items: list[dict[str, Any]]) -> str:
    encoded = json.dumps(items, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _ddb_resource() -> Any:
    settings = load_settings()
    kwargs: dict[str, Any] = {"region_name": settings.aws_region}
    if settings.dynamodb_endpoint:
        kwargs["endpoint_url"] = settings.dynamodb_endpoint
        kwargs.setdefault(
            "aws_access_key_id",
            os.environ.get("AWS_ACCESS_KEY_ID") or DEFAULT_LOCAL_ACCESS_KEY_ID,
        )
        kwargs.setdefault(
            "aws_secret_access_key",
            os.environ.get("AWS_SECRET_ACCESS_KEY") or DEFAULT_LOCAL_SECRET_ACCESS_KEY,
        )
    return boto3.resource("dynamodb", **kwargs)


def export_backup(output_path: Path) -> int:
    ddb = _ddb_resource()
    table_names = _resolve_table_names()
    tables_payload: dict[str, list[dict[str, Any]]] = {}
    manifest: dict[str, dict[str, Any]] = {}

    for logical_key, physical_name in table_names.items():
        table = ddb.Table(physical_name)
        rows: list[dict[str, Any]] = []
        scan_kwargs: dict[str, Any] = {}
        while True:
            resp = table.scan(**scan_kwargs)
            rows.extend(_from_ddb_tree(item) for item in resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            scan_kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]

        tables_payload[logical_key] = rows
        manifest[logical_key] = {
            "item_count": len(rows),
            "sha256": _canonical_digest(rows),
        }

    bundle = {
        "schema_version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "manifest": manifest,
        "tables": tables_payload,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    total_items = sum(m["item_count"] for m in manifest.values())
    print(f"Exported {len(manifest)} tables ({total_items} total items) with verified SHA-256 manifest.")
    return 0


def verify_backup(input_path: Path) -> dict[str, Any]:
    bundle = json.loads(input_path.read_text(encoding="utf-8"), parse_float=Decimal)
    manifest = bundle.get("manifest", {})
    tables = bundle.get("tables", {})
    for logical_key, meta in manifest.items():
        rows = _from_ddb_tree(tables.get(logical_key, []))
        actual_count = len(rows)
        actual_sha = _canonical_digest(rows)
        if actual_count != int(meta["item_count"]) or actual_sha != meta["sha256"]:
            raise ValueError(f"Integrity check failed for logical table '{logical_key}'.")
    return bundle


def restore_backup(input_path: Path) -> int:
    bundle = verify_backup(input_path)
    ddb = _ddb_resource()
    table_names = _resolve_table_names()
    tables = bundle["tables"]
    restored_total = 0

    for logical_key, physical_name in table_names.items():
        rows = tables.get(logical_key, [])
        if not rows:
            continue
        table = ddb.Table(physical_name)
        with table.batch_writer() as batch:
            for item in rows:
                batch.put_item(Item=_to_ddb_tree(item))
                restored_total += 1

    print(f"Verified and restored {restored_total} items across {len(table_names)} tables.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Santastic Sync DynamoDB backup & restore tool.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_exp = sub.add_parser("export", help="Export all tables with SHA-256 manifest.")
    p_exp.add_argument("--output", required=True, help="Output backup JSON path.")

    p_ver = sub.add_parser("verify", help="Verify backup SHA-256 manifest integrity.")
    p_ver.add_argument("--input", required=True, help="Input backup JSON path.")

    p_res = sub.add_parser("restore", help="Verify and restore backup into configured tables.")
    p_res.add_argument("--input", required=True, help="Input backup JSON path.")

    args = parser.parse_args()
    if args.command == "export":
        return export_backup(Path(args.output))
    if args.command == "verify":
        bundle = verify_backup(Path(args.input))
        total = sum(int(m["item_count"]) for m in bundle["manifest"].values())
        print(f"Backup integrity verified ({len(bundle['manifest'])} tables, {total} items).")
        return 0
    if args.command == "restore":
        return restore_backup(Path(args.input))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
