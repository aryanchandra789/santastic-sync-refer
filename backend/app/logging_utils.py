"""Privacy-preserving operational logger aligned with docs/SECURITY_PRIVACY.md Section 9.

Allowed fields:
  - correlation_id, event_id, operation, status_code, assignment_version,
    solver_status, duration_ms, error_code.

Forbidden fields (strictly blocked/stripped):
  - assignments, mappings, recipient names/emails, giver/recipient IDs,
    wishlist items, previous-year recipient emails, tokens, passwords.
"""

import json
import logging
from typing import Any

logger = logging.getLogger("santastic_sync")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

_ALLOWED_EXTRA_KEYS = frozenset(
    {
        "correlation_id",
        "event_id",
        "operation",
        "status_code",
        "assignment_version",
        "solver_status",
        "strategy",
        "duration_ms",
        "error_code",
        "participant_count",
        "recovery_status",
    }
)


def log_operation(
    operation: str,
    status_code: int,
    duration_ms: float | None = None,
    event_id: str | None = None,
    correlation_id: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    record: dict[str, Any] = {
        "operation": operation,
        "status_code": status_code,
    }
    if correlation_id:
        record["correlation_id"] = correlation_id
    if event_id:
        record["event_id"] = event_id
    if duration_ms is not None:
        record["duration_ms"] = round(duration_ms, 2)
    if extra:
        for key, value in extra.items():
            if key in _ALLOWED_EXTRA_KEYS and not isinstance(value, (dict, list)):
                record[key] = value
    logger.info(json.dumps(record))
