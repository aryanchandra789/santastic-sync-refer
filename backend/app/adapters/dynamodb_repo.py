"""Multi-table Amazon DynamoDB repository adapter implementing RepositoryPort.

Implements the 10-table schema from docs/DATA_MODEL.md (+ private WishlistImages table)
using conditional writes, GSIs (no full-table scans on assignments/events),
two-phase atomic draw/recovery publication (`TransactWriteItems`), and 1-year TTLs.
"""

import base64
from datetime import datetime, timezone
from decimal import Decimal
import os
import time
from typing import Any, Iterable

from app.config import Settings
from app.errors import (
    AlreadyJoinedError,
    AssignmentVersionConflictError,
    EventNotFoundError,
    EventNotOpenError,
    InvalidParticipantDataError,
    InvitationExpiredError,
    InvitationInvalidError,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _now_epoch() -> int:
    return int(time.time())


def _to_ddb_tree(value: Any) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_ddb_tree(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_ddb_tree(v) for v in value]
    return value


def _from_ddb_tree(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else str(value)
    if isinstance(value, dict):
        return {k: _from_ddb_tree(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_ddb_tree(v) for v in value]
    return value


def _is_ddb_condition_failure(exc: Exception) -> bool:
    resp = getattr(exc, "response", None)
    if not isinstance(resp, dict):
        return False
    code = (resp.get("Error") or {}).get("Code", "")
    return code in {"ConditionalCheckFailedException", "TransactionCanceledException"}


def _assignment_pk(event_id: str, version: int) -> str:
    return f"{event_id}#v{int(version)}"


DEFAULT_TABLE_NAMES: dict[str, str] = {
    "users": "Users",
    "events": "Events",
    "participants": "EventParticipants",
    "prior_year_emails": "PriorYearParticipantEmails",
    "wishlists": "Wishlists",
    "wishlist_images": "WishlistImages",
    "assignment_versions": "AssignmentVersions",
    "assignments": "Assignments",
    "recovery_cases": "RecoveryCases",
    "invitations": "Invitations",
    "notifications": "Notifications",
}


DEFAULT_LOCAL_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"
DEFAULT_LOCAL_SECRET_ACCESS_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"


class DynamoDBMultiTableRepository:
    """AWS DynamoDB and ExtendDB (local DynamoDB-compatible) multi-table adapter."""

    def __init__(
        self,
        settings: Settings,
        dynamodb_resource: Any = None,
        dynamodb_client: Any = None,
        table_names: dict[str, str] | None = None,
    ) -> None:
        self._table_names = {
            "users": os.environ.get("USERS_TABLE", DEFAULT_TABLE_NAMES["users"]),
            "events": os.environ.get("EVENTS_TABLE", DEFAULT_TABLE_NAMES["events"]),
            "participants": os.environ.get(
                "PARTICIPANTS_TABLE", DEFAULT_TABLE_NAMES["participants"]
            ),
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
            "assignments": os.environ.get(
                "ASSIGNMENTS_TABLE", DEFAULT_TABLE_NAMES["assignments"]
            ),
            "recovery_cases": os.environ.get(
                "RECOVERY_CASES_TABLE", DEFAULT_TABLE_NAMES["recovery_cases"]
            ),
            "invitations": os.environ.get(
                "INVITATIONS_TABLE", DEFAULT_TABLE_NAMES["invitations"]
            ),
            "notifications": os.environ.get(
                "NOTIFICATIONS_TABLE", DEFAULT_TABLE_NAMES["notifications"]
            ),
        }
        if table_names:
            self._table_names.update(table_names)

        if dynamodb_resource is None or dynamodb_client is None:
            import boto3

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
            self._resource = dynamodb_resource or boto3.resource("dynamodb", **kwargs)
            self._client = dynamodb_client or boto3.client("dynamodb", **kwargs)
        else:
            self._resource = dynamodb_resource
            self._client = dynamodb_client

    def _table(self, key: str) -> Any:
        return self._resource.Table(self._table_names[key])

    # --- Users ---
    def upsert_user(self, user_item: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_user_by_email(user_item["email_normalized"])
        if existing and existing["user_id"] != user_item["user_id"]:
            raise InvalidParticipantDataError("An account with this email already exists.")
        current = self.get_user(user_item["user_id"]) or {}
        item = {**current, **user_item}
        item.setdefault("account_status", "active")
        item.setdefault("created_at", _utc_now_iso())
        self._table("users").put_item(Item=_to_ddb_tree(item))
        return item

    def update_user_session(
        self,
        user_id: str,
        active_session_jti: str | None,
        active_session_iat: int | None,
        last_revoked_jti: str | None = None,
        revoked_at_epoch: int | None = None,
    ) -> None:
        current = self.get_user(user_id)
        if not current:
            return
        current["active_session_jti"] = active_session_jti
        current["active_session_iat"] = active_session_iat
        current["last_revoked_jti"] = last_revoked_jti
        current["revoked_at_epoch"] = revoked_at_epoch
        self._table("users").put_item(Item=_to_ddb_tree(current))

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        item = self._table("users").get_item(Key={"user_id": user_id}).get("Item")
        return _from_ddb_tree(item) if item else None

    def get_user_by_email(self, email_normalized: str) -> dict[str, Any] | None:
        from boto3.dynamodb.conditions import Key

        resp = self._table("users").query(
            IndexName="GSI_UserEmail",
            KeyConditionExpression=Key("email_normalized").eq(email_normalized),
        )
        items = resp.get("Items", [])
        return _from_ddb_tree(items[0]) if items else None

    # --- Events ---
    def create_event_with_organizer(
        self,
        event_item: dict[str, Any],
        organizer_participant: dict[str, Any],
    ) -> None:
        from boto3.dynamodb.types import TypeSerializer

        serializer = TypeSerializer()
        ev_ddb = {k: serializer.serialize(v) for k, v in _to_ddb_tree(event_item).items()}
        p_copy = dict(organizer_participant)
        p_copy.setdefault("previous_year_data_expires_at", _now_epoch() + 365 * 24 * 60 * 60)
        part_ddb = {
            k: serializer.serialize(v)
            for k, v in _to_ddb_tree(p_copy).items()
            if v is not None
        }
        try:
            self._client.transact_write_items(
                TransactItems=[
                    {
                        "Put": {
                            "TableName": self._table_names["events"],
                            "Item": ev_ddb,
                            "ConditionExpression": "attribute_not_exists(event_id)",
                        }
                    },
                    {
                        "Put": {
                            "TableName": self._table_names["participants"],
                            "Item": part_ddb,
                            "ConditionExpression": "attribute_not_exists(user_id)",
                        }
                    },
                ]
            )
        except Exception as exc:
            if _is_ddb_condition_failure(exc):
                raise AssignmentVersionConflictError("Event creation conflicted.") from exc
            raise

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        item = self._table("events").get_item(Key={"event_id": event_id}).get("Item")
        return _from_ddb_tree(item) if item else None

    def list_events_for_user(self, user_id: str) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Key

        resp = self._table("participants").query(
            IndexName="GSI_UserMemberships",
            KeyConditionExpression=Key("user_id").eq(user_id),
        )
        events: list[dict[str, Any]] = []
        for membership in resp.get("Items", []):
            ev = self.get_event(str(membership["event_id"]))
            if ev:
                ev["my_participant_status"] = str(membership.get("participant_status", "confirmed"))
                events.append(ev)
        events.sort(key=lambda e: str(e.get("created_at", "")), reverse=True)
        return events

    def update_event(self, event_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        ev = self.get_event(event_id)
        if not ev:
            raise EventNotFoundError()
        for key in (
            "name",
            "budget_amount_minor",
            "budget_currency_code",
            "registration_close_at",
            "status",
        ):
            if key in updates:
                ev[key] = updates[key]
        ev["updated_at"] = _utc_now_iso()
        self._table("events").put_item(Item=_to_ddb_tree(ev))
        return ev

    # --- EventParticipants ---
    def _hydrate_participant(self, item: dict[str, Any]) -> dict[str, Any]:
        clean = _from_ddb_tree(item)
        if int(clean.get("previous_year_data_expires_at", _now_epoch() + 1)) <= _now_epoch():
            clean["previous_year_recipient_email_normalized"] = None
        return clean

    def get_participant(self, event_id: str, user_id: str) -> dict[str, Any] | None:
        item = (
            self._table("participants")
            .get_item(Key={"event_id": event_id, "user_id": user_id})
            .get("Item")
        )
        return self._hydrate_participant(item) if item else None

    def list_participants(self, event_id: str) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Key

        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {"KeyConditionExpression": Key("event_id").eq(event_id)}
        while True:
            resp = self._table("participants").query(**kwargs)
            items.extend(self._hydrate_participant(i) for i in resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        items.sort(key=lambda p: str(p.get("joined_at", "")))
        return items

    def put_participant(self, participant_item: dict[str, Any]) -> None:
        item = dict(participant_item)
        item.setdefault("previous_year_data_expires_at", _now_epoch() + 365 * 24 * 60 * 60)
        self._table("participants").put_item(Item=_to_ddb_tree(item))

    def update_participant_profile(
        self,
        event_id: str,
        user_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        existing = self.get_participant(event_id, user_id)
        if not existing:
            raise EventNotFoundError("Participant membership not found.")
        for key in (
            "display_name_snapshot",
            "city",
            "country_code",
            "normalized_city_country_key",
            "previous_year_recipient_email_normalized",
            "participant_status",
        ):
            if key in updates:
                existing[key] = updates[key]
        existing["updated_at"] = _utc_now_iso()
        self._table("participants").put_item(Item=_to_ddb_tree(existing))
        return existing

    def update_participant_status(
        self,
        event_id: str,
        user_id: str,
        status: str,
    ) -> None:
        self._table("participants").update_item(
            Key={"event_id": event_id, "user_id": user_id},
            UpdateExpression="SET participant_status = :s, updated_at = :ts",
            ConditionExpression="attribute_exists(event_id) AND attribute_exists(user_id)",
            ExpressionAttributeValues={":s": status, ":ts": _utc_now_iso()},
        )

    # --- PriorYearParticipantEmails ---
    def prior_year_email_exists(self, email_normalized: str) -> bool:
        item = (
            self._table("prior_year_emails")
            .get_item(Key={"registry_scope": "GLOBAL", "email_normalized": email_normalized})
            .get("Item")
        )
        if not item:
            return False
        return int(item.get("expires_at", 0)) > _now_epoch()

    def list_prior_year_emails(self) -> set[str]:
        from boto3.dynamodb.conditions import Key

        now = _now_epoch()
        emails: set[str] = set()
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": Key("registry_scope").eq("GLOBAL")
        }
        while True:
            resp = self._table("prior_year_emails").query(**kwargs)
            for row in resp.get("Items", []):
                if int(row.get("expires_at", 0)) > now and row.get("email_normalized"):
                    emails.add(str(row["email_normalized"]))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return emails

    def record_prior_year_emails(
        self,
        emails_normalized: Iterable[str],
        expires_at_epoch: int,
    ) -> None:
        now = _utc_now_iso()
        with self._table("prior_year_emails").batch_writer() as batch:
            for email in emails_normalized:
                batch.put_item(
                    Item={
                        "registry_scope": "GLOBAL",
                        "email_normalized": email,
                        "recorded_at": now,
                        "expires_at": int(expires_at_epoch),
                    }
                )

    # --- Wishlists & Private Images ---
    def get_wishlist(self, event_id: str, owner_user_id: str) -> dict[str, Any] | None:
        item = (
            self._table("wishlists")
            .get_item(Key={"event_id": event_id, "owner_user_id": owner_user_id})
            .get("Item")
        )
        return _from_ddb_tree(item) if item else None

    def put_wishlist(
        self,
        event_id: str,
        owner_user_id: str,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        doc = {
            "event_id": event_id,
            "owner_user_id": owner_user_id,
            "items": items,
            "updated_at": _utc_now_iso(),
        }
        self._table("wishlists").put_item(Item=_to_ddb_tree(doc))
        return doc

    # Raw bytes per DynamoDB chunk (240 KB raw -> 320 KB base64, safely under DynamoDB's 400 KB item limit)
    _IMAGE_CHUNK_RAW_BYTES = 240_000

    def put_wishlist_image(
        self,
        image_id: str,
        event_id: str,
        owner_user_id: str,
        content_type: str,
        data: bytes,
    ) -> None:
        now = _utc_now_iso()
        chunk_size = self._IMAGE_CHUNK_RAW_BYTES
        chunks = [
            data[offset : offset + chunk_size]
            for offset in range(0, len(data), chunk_size)
        ] or [b""]
        total_chunks = len(chunks)

        with self._table("wishlist_images").batch_writer() as batch:
            for idx, chunk in enumerate(chunks):
                batch.put_item(
                    Item={
                        "image_id": image_id,
                        "chunk_index": idx,
                        "chunk_count": total_chunks,
                        "event_id": event_id,
                        "owner_user_id": owner_user_id,
                        "content_type": content_type,
                        "image_b64": base64.b64encode(chunk).decode("ascii"),
                        "created_at": now,
                    }
                )

    def get_wishlist_image(self, image_id: str) -> dict[str, Any] | None:
        from boto3.dynamodb.conditions import Key

        rows: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": Key("image_id").eq(image_id),
            "ScanIndexForward": True,
        }
        while True:
            resp = self._table("wishlist_images").query(**kwargs)
            rows.extend(resp.get("Items", []))
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]

        if not rows:
            return None

        rows.sort(key=lambda r: int(r.get("chunk_index", 0)))
        first = rows[0]
        expected_count = int(first.get("chunk_count", len(rows)))
        if len(rows) != expected_count:
            return None

        assembled = b"".join(base64.b64decode(r["image_b64"]) for r in rows)
        return {
            "image_id": first["image_id"],
            "event_id": first["event_id"],
            "owner_user_id": first["owner_user_id"],
            "content_type": first["content_type"],
            "image_bytes": assembled,
            "created_at": first["created_at"],
        }

    # --- Invitations ---
    def put_invitation(self, invitation_item: dict[str, Any]) -> None:
        item = {
            k: v
            for k, v in _to_ddb_tree(invitation_item).items()
            if v is not None
        }
        self._table("invitations").put_item(Item=item)

    def get_invitation_by_hash(self, token_hash: str) -> dict[str, Any] | None:
        item = self._table("invitations").get_item(Key={"token_hash": token_hash}).get("Item")
        return _from_ddb_tree(item) if item else None

    def _query_event_invitations_raw(self, event_id: str) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Key

        table = self._table("invitations")
        rows: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {
            "IndexName": "GSI_EventInvites",
            "KeyConditionExpression": Key("event_id").eq(event_id),
        }
        while True:
            resp = table.query(**kwargs)
            rows.extend(resp.get("Items", []))
            last_key = resp.get("LastEvaluatedKey")
            if not last_key:
                break
            kwargs["ExclusiveStartKey"] = last_key
        return rows

    def list_invitations_for_event(self, event_id: str) -> list[dict[str, Any]]:
        items = [
            {
                "invitation_id": r["invitation_id"],
                "event_id": r["event_id"],
                "created_at": r["created_at"],
                "expires_at": r["expires_at"],
                "used_at": r.get("used_at"),
                "status": r["status"],
            }
            for r in self._query_event_invitations_raw(event_id)
        ]
        items.sort(key=lambda i: str(i.get("created_at", "")), reverse=True)
        return items

    def redeem_invitation_and_join(
        self,
        token_hash: str,
        participant_item: dict[str, Any],
        max_participants: int,
    ) -> None:
        from boto3.dynamodb.types import TypeSerializer

        inv = self.get_invitation_by_hash(token_hash)
        if not inv:
            raise InvitationInvalidError()
        if inv["status"] == "expired":
            raise InvitationExpiredError()
        if inv["status"] != "active":
            raise InvitationInvalidError("This invitation link is no longer active.")

        ev = self.get_event(inv["event_id"])
        if not ev:
            raise EventNotFoundError()
        if ev["status"] not in {"open", "recovery_needed"}:
            raise InvitationExpiredError("Invitations expire once the draw is published.")

        exp_dt = datetime.fromisoformat(str(inv["expires_at"]).replace("Z", "+00:00"))
        if exp_dt.tzinfo is None:
            exp_dt = exp_dt.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) >= exp_dt.astimezone(timezone.utc):
            self._table("invitations").update_item(
                Key={"token_hash": token_hash},
                UpdateExpression="SET #st = :exp",
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={":exp": "expired"},
            )
            raise InvitationExpiredError()

        if self.get_participant(inv["event_id"], participant_item["user_id"]):
            raise AlreadyJoinedError()

        active_count = sum(
            1
            for p in self.list_participants(inv["event_id"])
            if p.get("participant_status") in {"joined", "confirmed"}
        )
        if active_count >= max_participants:
            raise EventNotOpenError("This event has reached its configured participant limit.")

        serializer = TypeSerializer()
        p_copy = dict(participant_item)
        p_copy.setdefault("previous_year_data_expires_at", _now_epoch() + 365 * 24 * 60 * 60)
        part_ddb = {
            k: serializer.serialize(v)
            for k, v in _to_ddb_tree(p_copy).items()
            if v is not None
        }

        try:
            self._client.transact_write_items(
                TransactItems=[
                    {
                        "ConditionCheck": {
                            "TableName": self._table_names["invitations"],
                            "Key": {"token_hash": {"S": token_hash}},
                            "ConditionExpression": "#st = :active",
                            "ExpressionAttributeNames": {"#st": "status"},
                            "ExpressionAttributeValues": {":active": {"S": "active"}},
                        }
                    },
                    {
                        "ConditionCheck": {
                            "TableName": self._table_names["events"],
                            "Key": {"event_id": {"S": inv["event_id"]}},
                            "ConditionExpression": "#st IN (:open, :rec)",
                            "ExpressionAttributeNames": {"#st": "status"},
                            "ExpressionAttributeValues": {
                                ":open": {"S": "open"},
                                ":rec": {"S": "recovery_needed"},
                            },
                        }
                    },
                    {
                        "Put": {
                            "TableName": self._table_names["participants"],
                            "Item": part_ddb,
                            "ConditionExpression": "attribute_not_exists(user_id)",
                        }
                    },
                ]
            )
        except Exception as exc:
            if _is_ddb_condition_failure(exc):
                resp = getattr(exc, "response", None) or {}
                reasons = resp.get("CancellationReasons") or []
                if len(reasons) >= 3 and (reasons[2] or {}).get("Code") == "ConditionalCheckFailed":
                    raise AlreadyJoinedError() from exc
                if len(reasons) >= 2 and (reasons[1] or {}).get("Code") == "ConditionalCheckFailed":
                    raise InvitationExpiredError(
                        "Invitations expire once the draw is published."
                    ) from exc
                if len(reasons) >= 1 and (reasons[0] or {}).get("Code") == "ConditionalCheckFailed":
                    latest_inv = self.get_invitation_by_hash(token_hash)
                    if latest_inv and latest_inv.get("status") == "expired":
                        raise InvitationExpiredError() from exc
                    raise InvitationInvalidError("This invitation link is no longer active.") from exc

                if self.get_participant(inv["event_id"], participant_item["user_id"]):
                    raise AlreadyJoinedError() from exc
                latest_ev = self.get_event(inv["event_id"])
                if not latest_ev or latest_ev.get("status") not in {"open", "recovery_needed"}:
                    raise InvitationExpiredError(
                        "Invitations expire once the draw is published."
                    ) from exc
                raise InvitationExpiredError() from exc
            raise

    def expire_event_invitations(self, event_id: str) -> None:
        now = _utc_now_iso()
        for inv in self._query_event_invitations_raw(event_id):
            if inv.get("status") == "active":
                try:
                    self._table("invitations").update_item(
                        Key={"token_hash": inv["token_hash"]},
                        UpdateExpression="SET #st = :exp, expires_at = :ts",
                        ConditionExpression="#st = :active",
                        ExpressionAttributeNames={"#st": "status"},
                        ExpressionAttributeValues={
                            ":exp": "expired",
                            ":active": "active",
                            ":ts": now,
                        },
                    )
                except Exception as exc:
                    if not _is_ddb_condition_failure(exc):
                        raise

    # --- AssignmentVersions & Assignments ---
    def get_single_assignment(
        self,
        event_id: str,
        version: int,
        giver_user_id: str,
    ) -> dict[str, Any] | None:
        item = (
            self._table("assignments")
            .get_item(
                Key={
                    "event_id_version": _assignment_pk(event_id, version),
                    "giver_user_id": giver_user_id,
                }
            )
            .get("Item")
        )
        if not item or int(item.get("expires_at", 0)) <= _now_epoch():
            return None
        return _from_ddb_tree(item)

    def get_assignments_for_version(
        self,
        event_id: str,
        version: int,
    ) -> dict[str, str]:
        from boto3.dynamodb.conditions import Key

        now = _now_epoch()
        pk = _assignment_pk(event_id, version)
        assignments: dict[str, str] = {}
        kwargs: dict[str, Any] = {"KeyConditionExpression": Key("event_id_version").eq(pk)}
        while True:
            resp = self._table("assignments").query(**kwargs)
            for row in resp.get("Items", []):
                if int(row.get("expires_at", 0)) > now:
                    assignments[str(row["giver_user_id"])] = str(row["recipient_user_id"])
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return assignments

    def is_current_assigned_santa(
        self,
        event_id: str,
        version: int,
        santa_user_id: str,
        recipient_user_id: str,
    ) -> bool:
        edge = self.get_single_assignment(event_id, version, giver_user_id=santa_user_id)
        return bool(edge and edge["recipient_user_id"] == recipient_user_id)

    def get_assignment_version_metadata(
        self,
        event_id: str,
        version: int,
    ) -> dict[str, Any] | None:
        item = (
            self._table("assignment_versions")
            .get_item(Key={"event_id": event_id, "version": int(version)})
            .get("Item")
        )
        return _from_ddb_tree(item) if item else None

    def _two_phase_publish(
        self,
        event_id: str,
        expected_version: int,
        new_version: int,
        assignments: dict[str, str],
        algorithm_metadata: dict[str, Any],
        notifications: list[dict[str, Any]],
        ttl_epoch: int,
        extra_transact_items: list[dict[str, Any]] | None = None,
    ) -> None:
        now = _utc_now_iso()
        version_item = {
            "event_id": event_id,
            "version": int(new_version),
            "status": "candidate",
            "created_at": now,
            "published_at": None,
            "participant_count": len(assignments),
            "algorithm_metadata": algorithm_metadata,
            "created_from_version": int(expected_version) if expected_version > 0 else None,
        }
        try:
            self._table("assignment_versions").put_item(
                Item=_to_ddb_tree(version_item),
                ConditionExpression="attribute_not_exists(event_id) AND attribute_not_exists(version)",
            )
        except Exception as exc:
            if _is_ddb_condition_failure(exc):
                raise AssignmentVersionConflictError() from exc
            raise

        pk = _assignment_pk(event_id, new_version)
        with self._table("assignments").batch_writer() as batch:
            for giver_id, recipient_id in assignments.items():
                batch.put_item(
                    Item={
                        "event_id_version": pk,
                        "event_id": event_id,
                        "assignment_version": int(new_version),
                        "giver_user_id": giver_id,
                        "recipient_user_id": recipient_id,
                        "created_at": now,
                        "expires_at": int(ttl_epoch),
                    }
                )

        event_condition = (
            "(attribute_not_exists(current_assignment_version) OR current_assignment_version = :zero)"
            if expected_version == 0
            else "current_assignment_version = :expected"
        )
        event_vals: dict[str, Any] = {
            ":new_v": {"N": str(new_version)},
            ":status": {"S": "drawn"},
            ":ts": {"S": now},
        }
        if expected_version == 0:
            event_vals[":zero"] = {"N": "0"}
        else:
            event_vals[":expected"] = {"N": str(expected_version)}

        transact_items: list[dict[str, Any]] = [
            {
                "Update": {
                    "TableName": self._table_names["events"],
                    "Key": {"event_id": {"S": event_id}},
                    "UpdateExpression": (
                        "SET current_assignment_version = :new_v, #st = :status, updated_at = :ts"
                    ),
                    "ConditionExpression": event_condition,
                    "ExpressionAttributeNames": {"#st": "status"},
                    "ExpressionAttributeValues": event_vals,
                }
            },
            {
                "Update": {
                    "TableName": self._table_names["assignment_versions"],
                    "Key": {
                        "event_id": {"S": event_id},
                        "version": {"N": str(new_version)},
                    },
                    "UpdateExpression": "SET #st = :pub, published_at = :ts",
                    "ConditionExpression": "#st = :cand",
                    "ExpressionAttributeNames": {"#st": "status"},
                    "ExpressionAttributeValues": {
                        ":pub": {"S": "published"},
                        ":cand": {"S": "candidate"},
                        ":ts": {"S": now},
                    },
                }
            },
        ]
        if expected_version > 0:
            transact_items.append(
                {
                    "Update": {
                        "TableName": self._table_names["assignment_versions"],
                        "Key": {
                            "event_id": {"S": event_id},
                            "version": {"N": str(expected_version)},
                        },
                        "UpdateExpression": "SET #st = :sup",
                        "ConditionExpression": "#st = :pub",
                        "ExpressionAttributeNames": {"#st": "status"},
                        "ExpressionAttributeValues": {
                            ":sup": {"S": "superseded"},
                            ":pub": {"S": "published"},
                        },
                    }
                }
            )
        if extra_transact_items:
            transact_items.extend(extra_transact_items)

        try:
            self._client.transact_write_items(TransactItems=transact_items)
        except Exception as exc:
            if _is_ddb_condition_failure(exc):
                raise AssignmentVersionConflictError() from exc
            raise

        if notifications:
            with self._table("notifications").batch_writer() as batch:
                for notice in notifications:
                    item = dict(notice)
                    item["created_at_notif_id"] = (
                        f"{item['created_at']}#{item['notification_id']}"
                    )
                    batch.put_item(Item=_to_ddb_tree(item))

    def publish_initial_draw(
        self,
        event_id: str,
        expected_version: int,
        new_version: int,
        assignments: dict[str, str],
        algorithm_metadata: dict[str, Any],
        notifications: list[dict[str, Any]],
        participant_emails: Iterable[str],
        ttl_epoch: int,
    ) -> None:
        self._two_phase_publish(
            event_id=event_id,
            expected_version=expected_version,
            new_version=new_version,
            assignments=assignments,
            algorithm_metadata=algorithm_metadata,
            notifications=notifications,
            ttl_epoch=ttl_epoch,
        )
        self.expire_event_invitations(event_id)
        self.record_prior_year_emails(participant_emails, ttl_epoch)

    def commit_dropout_recovery(
        self,
        event_id: str,
        withdrawn_user_id: str,
        expected_version: int,
        new_version: int,
        recovery_case: dict[str, Any],
        assignments: dict[str, str],
        algorithm_metadata: dict[str, Any],
        notifications: list[dict[str, Any]],
        ttl_epoch: int,
    ) -> None:
        from boto3.dynamodb.types import TypeSerializer

        now = _utc_now_iso()
        serializer = TypeSerializer()
        rc_item = dict(recovery_case)
        rc_item["status"] = "succeeded"
        rc_item["target_assignment_version"] = int(new_version)
        rc_item["resolved_at"] = now
        rc_ddb = {
            k: serializer.serialize(v)
            for k, v in _to_ddb_tree(rc_item).items()
            if v is not None
        }
        extra = [
            {
                "Update": {
                    "TableName": self._table_names["participants"],
                    "Key": {
                        "event_id": {"S": event_id},
                        "user_id": {"S": withdrawn_user_id},
                    },
                    "UpdateExpression": "SET participant_status = :w, updated_at = :ts",
                    "ConditionExpression": "participant_status <> :w",
                    "ExpressionAttributeValues": {
                        ":w": {"S": "withdrawn"},
                        ":ts": {"S": now},
                    },
                }
            },
            {
                "Put": {
                    "TableName": self._table_names["recovery_cases"],
                    "Item": rc_ddb,
                }
            },
        ]
        self._two_phase_publish(
            event_id=event_id,
            expected_version=expected_version,
            new_version=new_version,
            assignments=assignments,
            algorithm_metadata=algorithm_metadata,
            notifications=notifications,
            ttl_epoch=ttl_epoch,
            extra_transact_items=extra,
        )

    def record_infeasible_withdrawal(
        self,
        event_id: str,
        withdrawn_user_id: str,
        expected_version: int,
        recovery_case: dict[str, Any],
    ) -> None:
        from boto3.dynamodb.types import TypeSerializer

        now = _utc_now_iso()
        serializer = TypeSerializer()
        rc_item = dict(recovery_case)
        rc_item["status"] = "infeasible"
        rc_ddb = {
            k: serializer.serialize(v)
            for k, v in _to_ddb_tree(rc_item).items()
            if v is not None
        }
        try:
            self._client.transact_write_items(
                TransactItems=[
                    {
                        "Update": {
                            "TableName": self._table_names["participants"],
                            "Key": {
                                "event_id": {"S": event_id},
                                "user_id": {"S": withdrawn_user_id},
                            },
                            "UpdateExpression": "SET participant_status = :w, updated_at = :ts",
                            "ExpressionAttributeValues": {
                                ":w": {"S": "withdrawn"},
                                ":ts": {"S": now},
                            },
                        }
                    },
                    {
                        "Update": {
                            "TableName": self._table_names["events"],
                            "Key": {"event_id": {"S": event_id}},
                            "UpdateExpression": "SET #st = :rn, updated_at = :ts",
                            "ConditionExpression": "current_assignment_version = :exp",
                            "ExpressionAttributeNames": {"#st": "status"},
                            "ExpressionAttributeValues": {
                                ":rn": {"S": "recovery_needed"},
                                ":ts": {"S": now},
                                ":exp": {"N": str(expected_version)},
                            },
                        }
                    },
                    {
                        "Put": {
                            "TableName": self._table_names["recovery_cases"],
                            "Item": rc_ddb,
                        }
                    },
                ]
            )
        except Exception as exc:
            if _is_ddb_condition_failure(exc):
                raise AssignmentVersionConflictError() from exc
            raise

    # --- RecoveryCases ---
    def put_recovery_case(self, recovery_case: dict[str, Any]) -> None:
        self._table("recovery_cases").put_item(Item=_to_ddb_tree(recovery_case))

    def list_recovery_cases(self, event_id: str) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Key

        resp = self._table("recovery_cases").query(
            KeyConditionExpression=Key("event_id").eq(event_id),
        )
        items: list[dict[str, Any]] = []
        for raw in resp.get("Items", []):
            r = _from_ddb_tree(raw)
            items.append(
                {
                    "recovery_case_id": r["recovery_case_id"],
                    "event_id": r["event_id"],
                    "source_assignment_version": r["source_assignment_version"],
                    "target_assignment_version": r.get("target_assignment_version"),
                    "status": r["status"],
                    "created_at": r["created_at"],
                    "resolved_at": r.get("resolved_at"),
                    "diagnostic_summary": r.get("diagnostic_summary", {}),
                }
            )
        items.sort(key=lambda i: str(i.get("created_at", "")), reverse=True)
        return items

    # --- Notifications ---
    def list_notifications(
        self,
        event_id: str,
        recipient_user_id: str,
    ) -> list[dict[str, Any]]:
        all_notices = self.list_all_user_notifications(recipient_user_id)
        return [n for n in all_notices if n.get("event_id") == event_id]

    def list_all_user_notifications(
        self,
        recipient_user_id: str,
    ) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Key

        resp = self._table("notifications").query(
            KeyConditionExpression=Key("recipient_user_id").eq(recipient_user_id),
            ScanIndexForward=False,
        )
        return [
            {
                "notification_id": r["notification_id"],
                "event_id": r["event_id"],
                "recipient_user_id": r["recipient_user_id"],
                "type": r["type"],
                "message": r["message"],
                "created_at": r["created_at"],
                "read_at": r.get("read_at"),
            }
            for r in (_from_ddb_tree(i) for i in resp.get("Items", []))
        ]

    def mark_notification_read(
        self,
        notification_id: str,
        recipient_user_id: str,
    ) -> bool:
        from boto3.dynamodb.conditions import Key

        resp = self._table("notifications").query(
            KeyConditionExpression=Key("recipient_user_id").eq(recipient_user_id),
        )
        for item in resp.get("Items", []):
            if item.get("notification_id") == notification_id:
                self._table("notifications").update_item(
                    Key={
                        "recipient_user_id": recipient_user_id,
                        "created_at_notif_id": item["created_at_notif_id"],
                    },
                    UpdateExpression="SET read_at = :ts",
                    ExpressionAttributeValues={":ts": _utc_now_iso()},
                )
                return True
        return False
