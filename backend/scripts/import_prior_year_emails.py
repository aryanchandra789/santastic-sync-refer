"""Backend-only administrative utility to import real prior-year participant emails.

Per docs/SECURITY_PRIVACY.md Section 6 & Locked Decision D-032:
  - The prior-year participant email registry is backend-only and never readable
    through organizer or participant APIs.
  - Draws conducted within Santastic Sync automatically record active participant
    emails for 1 year. For a group's first year migrating from an external exchange,
    an operator can import real prior-year emails via this server-side CLI tool.

Usage:
  python backend/scripts/import_prior_year_emails.py --file path/to/emails.txt
"""

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.adapters.dynamodb_repo import DynamoDBMultiTableRepository
from app.adapters.engine_adapter import normalize_email
from app.adapters.sqlite_repo import SQLiteMultiTableRepository
from app.config import load_settings

ONE_YEAR_SECONDS = 365 * 24 * 60 * 60


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import normalized prior-year participant emails into the backend-only registry."
    )
    parser.add_argument(
        "--file",
        required=True,
        help="Path to a UTF-8 text file containing one prior-year participant email per line.",
    )
    args = parser.parse_args()

    input_path = Path(args.file)
    if not input_path.is_file():
        print(f"Error: File not found: {input_path}", file=sys.stderr)
        return 1

    normalized_emails: list[str] = []
    for line_no, raw_line in enumerate(input_path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            normalized_emails.append(normalize_email(stripped))
        except ValueError:
            print(f"Error: Invalid email format on line {line_no}.", file=sys.stderr)
            return 1

    if not normalized_emails:
        print("No email addresses found to import.")
        return 0

    settings = load_settings()
    repo = (
        DynamoDBMultiTableRepository(settings)
        if settings.db_backend == "dynamodb"
        else SQLiteMultiTableRepository(settings.sqlite_path)
    )
    ttl_epoch = int((datetime.now(timezone.utc) + timedelta(seconds=ONE_YEAR_SECONDS)).timestamp())
    unique_emails = sorted(set(normalized_emails))
    repo.record_prior_year_emails(unique_emails, expires_at_epoch=ttl_epoch)
    print(
        f"Recorded {len(unique_emails)} unique prior-year participant email(s) "
        f"into {settings.db_backend} registry with 1-year retention TTL."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
