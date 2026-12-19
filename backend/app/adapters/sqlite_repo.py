"""Multi-table SQLite repository adapter implementing RepositoryPort.

Mirrors the 10 logical tables in docs/DATA_MODEL.md with strict foreign/key
boundaries, ACID `BEGIN IMMEDIATE` transactions, optimistic concurrency version
checks, 1-year retention TTL enforcement, and zero floating-point money storage.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Generator, Iterable
import uuid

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


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"Type {type(obj).__name__} is not JSON serializable")


class SQLiteMultiTableRepository:
    """10-table SQLite persistence adapter for zero-daemon local hosting and testing."""

    def __init__(self, db_path: str) -> None:
        self._lock = threading.RLock()
        self._anchor_conn: sqlite3.Connection | None = None
        if db_path == ":memory:":
            mem_id = uuid.uuid4().hex
            self._uri = f"file:santastic_{mem_id}?mode=memory&cache=shared"
            self._use_uri = True
            self._anchor_conn = sqlite3.connect(
                self._uri,
                uri=True,
                check_same_thread=False,
                isolation_level=None,
            )
        else:
            path_obj = Path(db_path)
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            self._uri = str(path_obj)
            self._use_uri = False

        self._initialize_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self._uri,
            uri=self._use_uri,
            timeout=15.0,
            isolation_level=None,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    @contextmanager
    def _read_conn(self) -> Generator[sqlite3.Connection, None, None]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def _write_tx(self) -> Generator[sqlite3.Connection, None, None]:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                conn.execute("COMMIT;")
            except Exception:
                try:
                    conn.execute("ROLLBACK;")
                except sqlite3.Error:
                    pass
                raise
            finally:
                conn.close()

    def _initialize_schema(self) -> None:
        with self._lock:
            with self._read_conn() as conn:
                if not self._use_uri:
                    conn.execute("PRAGMA journal_mode = WAL;")
                conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    email_normalized TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    password_hash TEXT,
                    account_status TEXT NOT NULL DEFAULT 'active',
                    active_session_jti TEXT,
                    active_session_iat INTEGER,
                    last_revoked_jti TEXT,
                    revoked_at_epoch INTEGER,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    organizer_user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    budget_amount_minor INTEGER NOT NULL,
                    budget_currency_code TEXT NOT NULL,
                    registration_close_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_assignment_version INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS event_participants (
                    event_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    display_name_snapshot TEXT NOT NULL,
                    email_normalized TEXT NOT NULL,
                    city TEXT NOT NULL,
                    country_code TEXT NOT NULL,
                    normalized_city_country_key TEXT NOT NULL,
                    previous_year_recipient_email_normalized TEXT,
                    participant_status TEXT NOT NULL,
                    joined_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    previous_year_data_expires_at INTEGER NOT NULL,
                    PRIMARY KEY (event_id, user_id)
                );
                CREATE INDEX IF NOT EXISTS idx_participants_user
                    ON event_participants(user_id);

                CREATE TABLE IF NOT EXISTS prior_year_participant_emails (
                    email_normalized TEXT PRIMARY KEY,
                    recorded_at TEXT NOT NULL,
                    expires_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS wishlists (
                    event_id TEXT NOT NULL,
                    owner_user_id TEXT NOT NULL,
                    items_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (event_id, owner_user_id)
                );

                CREATE TABLE IF NOT EXISTS wishlist_images (
                    image_id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL,
                    owner_user_id TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    image_bytes BLOB NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS assignment_versions (
                    event_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    published_at TEXT,
                    participant_count INTEGER NOT NULL,
                    algorithm_metadata_json TEXT NOT NULL,
                    created_from_version INTEGER,
                    PRIMARY KEY (event_id, version)
                );

                CREATE TABLE IF NOT EXISTS assignments (
                    event_id TEXT NOT NULL,
                    assignment_version INTEGER NOT NULL,
                    giver_user_id TEXT NOT NULL,
                    recipient_user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at INTEGER NOT NULL,
                    PRIMARY KEY (event_id, assignment_version, giver_user_id)
                );

                CREATE TABLE IF NOT EXISTS recovery_cases (
                    recovery_case_id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL,
                    withdrawn_user_id TEXT NOT NULL,
                    source_assignment_version INTEGER NOT NULL,
                    target_assignment_version INTEGER,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    resolved_at TEXT,
                    diagnostic_summary_json TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_recovery_event
                    ON recovery_cases(event_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS invitations (
                    token_hash TEXT PRIMARY KEY,
                    invitation_id TEXT NOT NULL UNIQUE,
                    event_id TEXT NOT NULL,
                    created_by TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    used_at TEXT,
                    used_by_user_id TEXT,
                    status TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_invitations_event
                    ON invitations(event_id, created_at DESC);

                CREATE TABLE IF NOT EXISTS notifications (
                    notification_id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL,
                    recipient_user_id TEXT NOT NULL,
                    type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    read_at TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_notifications_user_event
                    ON notifications(recipient_user_id, event_id, created_at DESC);
                """
            )

    # --- Users ---
    def upsert_user(self, user_item: dict[str, Any]) -> dict[str, Any]:
        with self._write_tx() as conn:
            existing_by_email = conn.execute(
                "SELECT user_id FROM users WHERE email_normalized = ?",
                (user_item["email_normalized"],),
            ).fetchone()
            if existing_by_email and existing_by_email["user_id"] != user_item["user_id"]:
                raise InvalidParticipantDataError("An account with this email already exists.")

            conn.execute(
                """
                INSERT INTO users (
                    user_id, email_normalized, display_name, password_hash,
                    account_status, active_session_jti, active_session_iat,
                    last_revoked_jti, revoked_at_epoch, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    email_normalized = excluded.email_normalized,
                    display_name = excluded.display_name,
                    password_hash = COALESCE(excluded.password_hash, users.password_hash),
                    account_status = excluded.account_status,
                    active_session_jti = COALESCE(excluded.active_session_jti, users.active_session_jti),
                    active_session_iat = COALESCE(excluded.active_session_iat, users.active_session_iat),
                    last_revoked_jti = COALESCE(excluded.last_revoked_jti, users.last_revoked_jti),
                    revoked_at_epoch = COALESCE(excluded.revoked_at_epoch, users.revoked_at_epoch)
                """,
                (
                    user_item["user_id"],
                    user_item["email_normalized"],
                    user_item["display_name"],
                    user_item.get("password_hash"),
                    user_item.get("account_status", "active"),
                    user_item.get("active_session_jti"),
                    user_item.get("active_session_iat"),
                    user_item.get("last_revoked_jti"),
                    user_item.get("revoked_at_epoch"),
                    user_item.get("created_at", _utc_now_iso()),
                ),
            )
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_item["user_id"],),
            ).fetchone()
            return dict(row)

    def update_user_session(
        self,
        user_id: str,
        active_session_jti: str | None,
        active_session_iat: int | None,
        last_revoked_jti: str | None = None,
        revoked_at_epoch: int | None = None,
    ) -> None:
        with self._write_tx() as conn:
            conn.execute(
                """
                UPDATE users
                SET active_session_jti = ?,
                    active_session_iat = ?,
                    last_revoked_jti = ?,
                    revoked_at_epoch = ?
                WHERE user_id = ?
                """,
                (
                    active_session_jti,
                    active_session_iat,
                    last_revoked_jti,
                    revoked_at_epoch,
                    user_id,
                ),
            )

    def get_user(self, user_id: str) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_email(self, email_normalized: str) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email_normalized = ?",
                (email_normalized,),
            ).fetchone()
            return dict(row) if row else None

    # --- Events ---
    def create_event_with_organizer(
        self,
        event_item: dict[str, Any],
        organizer_participant: dict[str, Any],
    ) -> None:
        with self._write_tx() as conn:
            conn.execute(
                """
                INSERT INTO events (
                    event_id, organizer_user_id, name, budget_amount_minor,
                    budget_currency_code, registration_close_at, status,
                    current_assignment_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_item["event_id"],
                    event_item["organizer_user_id"],
                    event_item["name"],
                    int(event_item["budget_amount_minor"]),
                    event_item["budget_currency_code"],
                    event_item["registration_close_at"],
                    event_item["status"],
                    int(event_item.get("current_assignment_version", 0)),
                    event_item["created_at"],
                    event_item["updated_at"],
                ),
            )
            self._insert_participant_row(conn, organizer_participant)

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            return dict(row) if row else None

    def list_events_for_user(self, user_id: str) -> list[dict[str, Any]]:
        with self._read_conn() as conn:
            rows = conn.execute(
                """
                SELECT e.*, ep.participant_status AS my_participant_status
                FROM events e
                INNER JOIN event_participants ep
                    ON ep.event_id = e.event_id
                WHERE ep.user_id = ?
                ORDER BY e.created_at DESC
                """,
                (user_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def update_event(self, event_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        allowed_cols = {
            "name",
            "budget_amount_minor",
            "budget_currency_code",
            "registration_close_at",
            "status",
            "updated_at",
        }
        filtered = {k: v for k, v in updates.items() if k in allowed_cols}
        filtered["updated_at"] = _utc_now_iso()
        assignments_sql = ", ".join(f"{col} = ?" for col in filtered)
        params = list(filtered.values()) + [event_id]

        with self._write_tx() as conn:
            cur = conn.execute(
                f"UPDATE events SET {assignments_sql} WHERE event_id = ?",
                params,
            )
            if cur.rowcount == 0:
                raise EventNotFoundError()
            row = conn.execute(
                "SELECT * FROM events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            return dict(row)

    # --- EventParticipants ---
    def _insert_participant_row(
        self,
        conn: sqlite3.Connection,
        participant_item: dict[str, Any],
    ) -> None:
        ttl = int(
            participant_item.get(
                "previous_year_data_expires_at",
                _now_epoch() + 365 * 24 * 60 * 60,
            )
        )
        conn.execute(
            """
            INSERT INTO event_participants (
                event_id, user_id, display_name_snapshot, email_normalized,
                city, country_code, normalized_city_country_key,
                previous_year_recipient_email_normalized, participant_status,
                joined_at, updated_at, previous_year_data_expires_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                participant_item["event_id"],
                participant_item["user_id"],
                participant_item["display_name_snapshot"],
                participant_item["email_normalized"],
                participant_item["city"],
                participant_item["country_code"],
                participant_item["normalized_city_country_key"],
                participant_item.get("previous_year_recipient_email_normalized"),
                participant_item["participant_status"],
                participant_item["joined_at"],
                participant_item["updated_at"],
                ttl,
            ),
        )

    def _hydrate_participant(self, row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        # Enforce 1-year retention TTL on previous-year recipient email data
        if item.get("previous_year_data_expires_at", 0) <= _now_epoch():
            item["previous_year_recipient_email_normalized"] = None
        return item

    def get_participant(self, event_id: str, user_id: str) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM event_participants WHERE event_id = ? AND user_id = ?",
                (event_id, user_id),
            ).fetchone()
            return self._hydrate_participant(row) if row else None

    def list_participants(self, event_id: str) -> list[dict[str, Any]]:
        with self._read_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM event_participants WHERE event_id = ? ORDER BY joined_at ASC",
                (event_id,),
            ).fetchall()
            return [self._hydrate_participant(r) for r in rows]

    def put_participant(self, participant_item: dict[str, Any]) -> None:
        with self._write_tx() as conn:
            self._insert_participant_row(conn, participant_item)

    def update_participant_profile(
        self,
        event_id: str,
        user_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        allowed = {
            "display_name_snapshot",
            "city",
            "country_code",
            "normalized_city_country_key",
            "previous_year_recipient_email_normalized",
            "participant_status",
            "updated_at",
        }
        filtered = {k: v for k, v in updates.items() if k in allowed}
        filtered["updated_at"] = _utc_now_iso()
        sql_cols = ", ".join(f"{col} = ?" for col in filtered)
        params = list(filtered.values()) + [event_id, user_id]

        with self._write_tx() as conn:
            cur = conn.execute(
                f"UPDATE event_participants SET {sql_cols} WHERE event_id = ? AND user_id = ?",
                params,
            )
            if cur.rowcount == 0:
                raise EventNotFoundError("Participant membership not found.")
            row = conn.execute(
                "SELECT * FROM event_participants WHERE event_id = ? AND user_id = ?",
                (event_id, user_id),
            ).fetchone()
            return self._hydrate_participant(row)

    def update_participant_status(
        self,
        event_id: str,
        user_id: str,
        status: str,
    ) -> None:
        with self._write_tx() as conn:
            cur = conn.execute(
                """
                UPDATE event_participants
                SET participant_status = ?, updated_at = ?
                WHERE event_id = ? AND user_id = ?
                """,
                (status, _utc_now_iso(), event_id, user_id),
            )
            if cur.rowcount == 0:
                raise EventNotFoundError("Participant membership not found.")

    # --- PriorYearParticipantEmails (backend-only, 1-year TTL) ---
    def prior_year_email_exists(self, email_normalized: str) -> bool:
        with self._read_conn() as conn:
            row = conn.execute(
                """
                SELECT 1 FROM prior_year_participant_emails
                WHERE email_normalized = ? AND expires_at > ?
                """,
                (email_normalized, _now_epoch()),
            ).fetchone()
            return row is not None

    def list_prior_year_emails(self) -> set[str]:
        with self._read_conn() as conn:
            rows = conn.execute(
                "SELECT email_normalized FROM prior_year_participant_emails WHERE expires_at > ?",
                (_now_epoch(),),
            ).fetchall()
            return {str(r["email_normalized"]) for r in rows}

    def record_prior_year_emails(
        self,
        emails_normalized: Iterable[str],
        expires_at_epoch: int,
    ) -> None:
        now = _utc_now_iso()
        with self._write_tx() as conn:
            for email in emails_normalized:
                conn.execute(
                    """
                    INSERT INTO prior_year_participant_emails (
                        email_normalized, recorded_at, expires_at
                    ) VALUES (?, ?, ?)
                    ON CONFLICT(email_normalized) DO UPDATE SET
                        recorded_at = excluded.recorded_at,
                        expires_at = MAX(prior_year_participant_emails.expires_at, excluded.expires_at)
                    """,
                    (email, now, int(expires_at_epoch)),
                )

    # --- Wishlists & Private Images ---
    def get_wishlist(self, event_id: str, owner_user_id: str) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM wishlists WHERE event_id = ? AND owner_user_id = ?",
                (event_id, owner_user_id),
            ).fetchone()
            if not row:
                return None
            return {
                "event_id": row["event_id"],
                "owner_user_id": row["owner_user_id"],
                "items": json.loads(row["items_json"], parse_float=Decimal),
                "updated_at": row["updated_at"],
            }

    def put_wishlist(
        self,
        event_id: str,
        owner_user_id: str,
        items: list[dict[str, Any]],
    ) -> dict[str, Any]:
        now = _utc_now_iso()
        serialized = json.dumps(items, default=_json_default)
        with self._write_tx() as conn:
            conn.execute(
                """
                INSERT INTO wishlists (event_id, owner_user_id, items_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(event_id, owner_user_id) DO UPDATE SET
                    items_json = excluded.items_json,
                    updated_at = excluded.updated_at
                """,
                (event_id, owner_user_id, serialized, now),
            )
        return {
            "event_id": event_id,
            "owner_user_id": owner_user_id,
            "items": items,
            "updated_at": now,
        }

    def put_wishlist_image(
        self,
        image_id: str,
        event_id: str,
        owner_user_id: str,
        content_type: str,
        data: bytes,
    ) -> None:
        with self._write_tx() as conn:
            conn.execute(
                """
                INSERT INTO wishlist_images (
                    image_id, event_id, owner_user_id, content_type, image_bytes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (image_id, event_id, owner_user_id, content_type, data, _utc_now_iso()),
            )

    def get_wishlist_image(self, image_id: str) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM wishlist_images WHERE image_id = ?",
                (image_id,),
            ).fetchone()
            return dict(row) if row else None

    # --- Invitations ---
    def put_invitation(self, invitation_item: dict[str, Any]) -> None:
        with self._write_tx() as conn:
            conn.execute(
                """
                INSERT INTO invitations (
                    token_hash, invitation_id, event_id, created_by,
                    created_at, expires_at, used_at, used_by_user_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invitation_item["token_hash"],
                    invitation_item["invitation_id"],
                    invitation_item["event_id"],
                    invitation_item["created_by"],
                    invitation_item["created_at"],
                    invitation_item["expires_at"],
                    invitation_item.get("used_at"),
                    invitation_item.get("used_by_user_id"),
                    invitation_item["status"],
                ),
            )

    def get_invitation_by_hash(self, token_hash: str) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM invitations WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
            return dict(row) if row else None

    def list_invitations_for_event(self, event_id: str) -> list[dict[str, Any]]:
        with self._read_conn() as conn:
            rows = conn.execute(
                """
                SELECT invitation_id, event_id, created_at, expires_at, used_at, status
                FROM invitations
                WHERE event_id = ?
                ORDER BY created_at DESC
                """,
                (event_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def redeem_invitation_and_join(
        self,
        token_hash: str,
        participant_item: dict[str, Any],
        max_participants: int,
    ) -> None:
        now = _utc_now_iso()
        with self._write_tx() as conn:
            inv = conn.execute(
                "SELECT * FROM invitations WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
            if not inv:
                raise InvitationInvalidError()
            if inv["status"] == "expired":
                raise InvitationExpiredError()
            if inv["status"] != "active" or inv["used_at"] is not None:
                raise InvitationInvalidError("This single-use invitation link has already been used.")

            ev = conn.execute(
                "SELECT * FROM events WHERE event_id = ?",
                (inv["event_id"],),
            ).fetchone()
            if not ev:
                raise EventNotFoundError()

            if ev["status"] not in {"open", "recovery_needed"}:
                raise InvitationExpiredError(
                    "Invitations expire once the draw is published."
                )

            exp_dt = datetime.fromisoformat(str(inv["expires_at"]).replace("Z", "+00:00"))
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= exp_dt.astimezone(timezone.utc):
                conn.execute(
                    "UPDATE invitations SET status = 'expired' WHERE token_hash = ?",
                    (token_hash,),
                )
                raise InvitationExpiredError()

            existing = conn.execute(
                "SELECT participant_status FROM event_participants WHERE event_id = ? AND user_id = ?",
                (inv["event_id"], participant_item["user_id"]),
            ).fetchone()
            if existing:
                raise AlreadyJoinedError()

            active_count_row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM event_participants
                WHERE event_id = ? AND participant_status IN ('joined', 'confirmed')
                """,
                (inv["event_id"],),
            ).fetchone()
            if active_count_row and int(active_count_row["cnt"]) >= max_participants:
                raise EventNotOpenError("This event has reached its configured participant limit.")

            cur = conn.execute(
                """
                UPDATE invitations
                SET status = 'used', used_at = ?, used_by_user_id = ?
                WHERE token_hash = ? AND status = 'active' AND used_at IS NULL
                """,
                (now, participant_item["user_id"], token_hash),
            )
            if cur.rowcount != 1:
                raise InvitationInvalidError("This single-use invitation link has already been used.")

            self._insert_participant_row(conn, participant_item)

    def expire_event_invitations(self, event_id: str) -> None:
        now = _utc_now_iso()
        with self._write_tx() as conn:
            conn.execute(
                """
                UPDATE invitations
                SET status = 'expired', expires_at = ?
                WHERE event_id = ? AND status = 'active'
                """,
                (now, event_id),
            )

    # --- AssignmentVersions & Assignments ---
    def get_single_assignment(
        self,
        event_id: str,
        version: int,
        giver_user_id: str,
    ) -> dict[str, Any] | None:
        with self._read_conn() as conn:
            row = conn.execute(
                """
                SELECT event_id, assignment_version, giver_user_id, recipient_user_id, created_at
                FROM assignments
                WHERE event_id = ? AND assignment_version = ? AND giver_user_id = ? AND expires_at > ?
                """,
                (event_id, int(version), giver_user_id, _now_epoch()),
            ).fetchone()
            return dict(row) if row else None

    def get_assignments_for_version(
        self,
        event_id: str,
        version: int,
    ) -> dict[str, str]:
        with self._read_conn() as conn:
            rows = conn.execute(
                """
                SELECT giver_user_id, recipient_user_id
                FROM assignments
                WHERE event_id = ? AND assignment_version = ? AND expires_at > ?
                """,
                (event_id, int(version), _now_epoch()),
            ).fetchall()
            return {str(r["giver_user_id"]): str(r["recipient_user_id"]) for r in rows}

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
        with self._read_conn() as conn:
            row = conn.execute(
                "SELECT * FROM assignment_versions WHERE event_id = ? AND version = ?",
                (event_id, int(version)),
            ).fetchone()
            if not row:
                return None
            return {
                "event_id": row["event_id"],
                "version": row["version"],
                "status": row["status"],
                "created_at": row["created_at"],
                "published_at": row["published_at"],
                "participant_count": row["participant_count"],
                "algorithm_metadata": json.loads(row["algorithm_metadata_json"]),
                "created_from_version": row["created_from_version"],
            }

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
        now = _utc_now_iso()
        with self._write_tx() as conn:
            ev = conn.execute(
                "SELECT status, current_assignment_version FROM events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if not ev:
                raise EventNotFoundError()
            if int(ev["current_assignment_version"]) != int(expected_version):
                raise AssignmentVersionConflictError()
            if ev["status"] not in {"open", "recovery_needed"}:
                raise EventNotOpenError("Draw cannot run in the current event state.")

            if expected_version > 0:
                conn.execute(
                    """
                    UPDATE assignment_versions
                    SET status = 'superseded'
                    WHERE event_id = ? AND version = ?
                    """,
                    (event_id, int(expected_version)),
                )

            conn.execute(
                """
                INSERT INTO assignment_versions (
                    event_id, version, status, created_at, published_at,
                    participant_count, algorithm_metadata_json, created_from_version
                ) VALUES (?, ?, 'published', ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    int(new_version),
                    now,
                    now,
                    len(assignments),
                    json.dumps(algorithm_metadata, default=_json_default),
                    int(expected_version) if expected_version > 0 else None,
                ),
            )

            for giver_id, recipient_id in assignments.items():
                conn.execute(
                    """
                    INSERT INTO assignments (
                        event_id, assignment_version, giver_user_id,
                        recipient_user_id, created_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (event_id, int(new_version), giver_id, recipient_id, now, int(ttl_epoch)),
                )

            cur = conn.execute(
                """
                UPDATE events
                SET current_assignment_version = ?, status = 'drawn', updated_at = ?
                WHERE event_id = ? AND current_assignment_version = ?
                """,
                (int(new_version), now, event_id, int(expected_version)),
            )
            if cur.rowcount != 1:
                raise AssignmentVersionConflictError()

            # Expire all unused invitations at draw publication (D-028)
            conn.execute(
                """
                UPDATE invitations
                SET status = 'expired', expires_at = ?
                WHERE event_id = ? AND status = 'active'
                """,
                (now, event_id),
            )

            # Resolve any open infeasible recovery cases once a valid redraw succeeds
            conn.execute(
                """
                UPDATE recovery_cases
                SET status = 'resolved_by_redraw',
                    target_assignment_version = ?,
                    resolved_at = ?
                WHERE event_id = ? AND status = 'infeasible'
                """,
                (int(new_version), now, event_id),
            )

            # Record participant emails into backend-only prior-year registry (1-year TTL)
            for email in participant_emails:
                conn.execute(
                    """
                    INSERT INTO prior_year_participant_emails (
                        email_normalized, recorded_at, expires_at
                    ) VALUES (?, ?, ?)
                    ON CONFLICT(email_normalized) DO UPDATE SET
                        recorded_at = excluded.recorded_at,
                        expires_at = MAX(prior_year_participant_emails.expires_at, excluded.expires_at)
                    """,
                    (email, now, int(ttl_epoch)),
                )

            for notice in notifications:
                conn.execute(
                    """
                    INSERT INTO notifications (
                        notification_id, event_id, recipient_user_id,
                        type, message, created_at, read_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        notice["notification_id"],
                        notice["event_id"],
                        notice["recipient_user_id"],
                        notice["type"],
                        notice["message"],
                        notice["created_at"],
                        notice.get("read_at"),
                    ),
                )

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
        now = _utc_now_iso()
        with self._write_tx() as conn:
            ev = conn.execute(
                "SELECT status, current_assignment_version FROM events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if not ev:
                raise EventNotFoundError()
            if int(ev["current_assignment_version"]) != int(expected_version):
                raise AssignmentVersionConflictError()

            part = conn.execute(
                "SELECT participant_status FROM event_participants WHERE event_id = ? AND user_id = ?",
                (event_id, withdrawn_user_id),
            ).fetchone()
            if not part or part["participant_status"] == "withdrawn":
                raise AssignmentVersionConflictError("Participant has already withdrawn.")

            conn.execute(
                """
                UPDATE event_participants
                SET participant_status = 'withdrawn', updated_at = ?
                WHERE event_id = ? AND user_id = ?
                """,
                (now, event_id, withdrawn_user_id),
            )

            conn.execute(
                """
                UPDATE assignment_versions
                SET status = 'superseded'
                WHERE event_id = ? AND version = ? AND status = 'published'
                """,
                (event_id, int(expected_version)),
            )

            conn.execute(
                """
                INSERT INTO assignment_versions (
                    event_id, version, status, created_at, published_at,
                    participant_count, algorithm_metadata_json, created_from_version
                ) VALUES (?, ?, 'published', ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    int(new_version),
                    now,
                    now,
                    len(assignments),
                    json.dumps(algorithm_metadata, default=_json_default),
                    int(expected_version),
                ),
            )

            for giver_id, recipient_id in assignments.items():
                conn.execute(
                    """
                    INSERT INTO assignments (
                        event_id, assignment_version, giver_user_id,
                        recipient_user_id, created_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (event_id, int(new_version), giver_id, recipient_id, now, int(ttl_epoch)),
                )

            cur = conn.execute(
                """
                UPDATE events
                SET current_assignment_version = ?, status = 'drawn', updated_at = ?
                WHERE event_id = ? AND current_assignment_version = ?
                """,
                (int(new_version), now, event_id, int(expected_version)),
            )
            if cur.rowcount != 1:
                raise AssignmentVersionConflictError()

            conn.execute(
                """
                INSERT INTO recovery_cases (
                    recovery_case_id, event_id, withdrawn_user_id,
                    source_assignment_version, target_assignment_version,
                    status, created_at, resolved_at, diagnostic_summary_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recovery_case["recovery_case_id"],
                    event_id,
                    withdrawn_user_id,
                    int(expected_version),
                    int(new_version),
                    "succeeded",
                    recovery_case["created_at"],
                    now,
                    json.dumps(recovery_case["diagnostic_summary"], default=_json_default),
                ),
            )

            for notice in notifications:
                conn.execute(
                    """
                    INSERT INTO notifications (
                        notification_id, event_id, recipient_user_id,
                        type, message, created_at, read_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        notice["notification_id"],
                        notice["event_id"],
                        notice["recipient_user_id"],
                        notice["type"],
                        notice["message"],
                        notice["created_at"],
                        notice.get("read_at"),
                    ),
                )

    def record_infeasible_withdrawal(
        self,
        event_id: str,
        withdrawn_user_id: str,
        expected_version: int,
        recovery_case: dict[str, Any],
    ) -> None:
        now = _utc_now_iso()
        with self._write_tx() as conn:
            ev = conn.execute(
                "SELECT current_assignment_version FROM events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if not ev:
                raise EventNotFoundError()
            if int(ev["current_assignment_version"]) != int(expected_version):
                raise AssignmentVersionConflictError()

            conn.execute(
                """
                UPDATE event_participants
                SET participant_status = 'withdrawn', updated_at = ?
                WHERE event_id = ? AND user_id = ?
                """,
                (now, event_id, withdrawn_user_id),
            )

            cur = conn.execute(
                """
                UPDATE events
                SET status = 'recovery_needed', updated_at = ?
                WHERE event_id = ? AND current_assignment_version = ?
                """,
                (now, event_id, int(expected_version)),
            )
            if cur.rowcount != 1:
                raise AssignmentVersionConflictError()

            conn.execute(
                """
                INSERT INTO recovery_cases (
                    recovery_case_id, event_id, withdrawn_user_id,
                    source_assignment_version, target_assignment_version,
                    status, created_at, resolved_at, diagnostic_summary_json
                ) VALUES (?, ?, ?, ?, NULL, 'infeasible', ?, NULL, ?)
                """,
                (
                    recovery_case["recovery_case_id"],
                    event_id,
                    withdrawn_user_id,
                    int(expected_version),
                    recovery_case["created_at"],
                    json.dumps(recovery_case["diagnostic_summary"], default=_json_default),
                ),
            )

    # --- RecoveryCases ---
    def put_recovery_case(self, recovery_case: dict[str, Any]) -> None:
        with self._write_tx() as conn:
            conn.execute(
                """
                INSERT INTO recovery_cases (
                    recovery_case_id, event_id, withdrawn_user_id,
                    source_assignment_version, target_assignment_version,
                    status, created_at, resolved_at, diagnostic_summary_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    recovery_case["recovery_case_id"],
                    recovery_case["event_id"],
                    recovery_case["withdrawn_user_id"],
                    int(recovery_case["source_assignment_version"]),
                    recovery_case.get("target_assignment_version"),
                    recovery_case["status"],
                    recovery_case["created_at"],
                    recovery_case.get("resolved_at"),
                    json.dumps(recovery_case["diagnostic_summary"], default=_json_default),
                ),
            )

    def list_recovery_cases(self, event_id: str) -> list[dict[str, Any]]:
        with self._read_conn() as conn:
            rows = conn.execute(
                """
                SELECT recovery_case_id, event_id, source_assignment_version,
                       target_assignment_version, status, created_at,
                       resolved_at, diagnostic_summary_json
                FROM recovery_cases
                WHERE event_id = ?
                ORDER BY created_at DESC
                """,
                (event_id,),
            ).fetchall()
            result: list[dict[str, Any]] = []
            for r in rows:
                result.append(
                    {
                        "recovery_case_id": r["recovery_case_id"],
                        "event_id": r["event_id"],
                        "source_assignment_version": r["source_assignment_version"],
                        "target_assignment_version": r["target_assignment_version"],
                        "status": r["status"],
                        "created_at": r["created_at"],
                        "resolved_at": r["resolved_at"],
                        "diagnostic_summary": json.loads(r["diagnostic_summary_json"]),
                    }
                )
            return result

    # --- Notifications ---
    def list_notifications(
        self,
        event_id: str,
        recipient_user_id: str,
    ) -> list[dict[str, Any]]:
        with self._read_conn() as conn:
            rows = conn.execute(
                """
                SELECT notification_id, event_id, recipient_user_id,
                       type, message, created_at, read_at
                FROM notifications
                WHERE event_id = ? AND recipient_user_id = ?
                ORDER BY created_at DESC
                """,
                (event_id, recipient_user_id),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_all_user_notifications(
        self,
        recipient_user_id: str,
    ) -> list[dict[str, Any]]:
        with self._read_conn() as conn:
            rows = conn.execute(
                """
                SELECT notification_id, event_id, recipient_user_id,
                       type, message, created_at, read_at
                FROM notifications
                WHERE recipient_user_id = ?
                ORDER BY created_at DESC
                """,
                (recipient_user_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_notification_read(
        self,
        notification_id: str,
        recipient_user_id: str,
    ) -> bool:
        with self._write_tx() as conn:
            cur = conn.execute(
                """
                UPDATE notifications
                SET read_at = COALESCE(read_at, ?)
                WHERE notification_id = ? AND recipient_user_id = ?
                """,
                (_utc_now_iso(), notification_id, recipient_user_id),
            )
            return cur.rowcount > 0
