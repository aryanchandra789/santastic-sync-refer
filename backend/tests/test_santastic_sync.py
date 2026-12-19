"""Comprehensive test suite for Santastic Sync aligned with docs/TESTING.md.

Covers:
  1. Independent validator & three baseline rules (no self-edge, directional
     previous-year rule allowing reverse direction, normalized city+country rule
     allowing same city name across different countries, reciprocal pairs allowed).
  2. Prior-year participant email registry enforcement & zero exposure.
  3. Event creation with automatic organizer enrollment & reusable invitations (expire on draw)
     expiring at draw publication.
  4. Privacy & authorization invariants (organizer zero-secret boundary, non-member
     denial, display-name-only roster, dynamic wishlist & uploaded image access
     revocation upon reassignment, location lock after draw, zero secrets in notices).
  5. Minimum-disruption post-draw dropout recovery & infeasible human recovery flow.
  6. Multi-event isolation & optimistic version conflict rejection.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from typing import Any

from fastapi.testclient import TestClient
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.adapters.sqlite_repo import SQLiteMultiTableRepository
from app.config import Settings
from app.domain.validator import validate_assignment_mapping
from app.errors import AssignmentVersionConflictError, ValidatorViolationError
from app.main import create_app


def _future_iso(days: int = 10) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


@pytest.fixture()
def test_env() -> tuple[TestClient, SQLiteMultiTableRepository]:
    settings = Settings(
        environment="test",
        db_backend="sqlite",
        sqlite_path=":memory:",
        dynamodb_endpoint=None,
        aws_region="ap-south-1",
        auth_mode="local",
        jwt_secret="pytest-secret-key-for-santastic-sync-2026-test",
        jwt_issuer="santastic-sync-test",
        jwt_audience="santastic-sync-web",
        jwt_ttl_seconds=3600,
        cognito_user_pool_id=None,
        cognito_app_client_id=None,
        allowed_origins=["http://localhost:5173"],
        max_event_participants=200,
        max_wishlist_image_bytes=2 * 1024 * 1024,
        expose_recipient_location=False,
    )
    repo = SQLiteMultiTableRepository(":memory:")
    app = create_app(settings=settings, repository=repo)
    return TestClient(app), repo


def _signup_user(
    client: TestClient,
    email: str,
    display_name: str,
    password: str = "WinterSanta2026",
) -> tuple[dict[str, str], dict[str, Any]]:
    resp = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": display_name},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    return headers, data["user"]


def _invite_and_join(
    client: TestClient,
    org_headers: dict[str, str],
    event_id: str,
    joiner_headers: dict[str, str],
    display_name: str,
    city: str,
    country_code: str,
    previous_year_recipient_email: str | None = None,
) -> str:
    inv_resp = client.post(f"/api/v1/events/{event_id}/invitations", headers=org_headers)
    assert inv_resp.status_code == 201, inv_resp.text
    token = inv_resp.json()["token"]

    join_resp = client.post(
        f"/api/v1/invitations/{token}/join",
        headers=joiner_headers,
        json={
            "display_name": display_name,
            "city": city,
            "country_code": country_code,
            "previous_year_recipient_email": previous_year_recipient_email,
        },
    )
    assert join_resp.status_code == 200, join_resp.text
    return token


# ---------------------------------------------------------------------------
# 1. Independent Deterministic Validator Tests
# ---------------------------------------------------------------------------


def test_independent_validator_enforces_three_rules_and_allows_reciprocal_and_reverse() -> None:
    participants = [
        {
            "user_id": "u1",
            "email_normalized": "a@example.com",
            "city": "Hyderabad",
            "country_code": "IN",
            "previous_year_recipient_email_normalized": "b@example.com",
            "participant_status": "confirmed",
        },
        {
            "user_id": "u2",
            "email_normalized": "b@example.com",
            "city": "Hyderabad",
            "country_code": "PK",  # Same city text, DIFFERENT country -> allowed!
            "previous_year_recipient_email_normalized": None,
            "participant_status": "confirmed",
        },
        {
            "user_id": "u3",
            "email_normalized": "c@example.com",
            "city": "Tokyo",
            "country_code": "JP",
            "previous_year_recipient_email_normalized": None,
            "participant_status": "confirmed",
        },
        {
            "user_id": "u4",
            "email_normalized": "d@example.com",
            "city": "Berlin",
            "country_code": "DE",
            "previous_year_recipient_email_normalized": None,
            "participant_status": "confirmed",
        },
    ]

    # Valid mapping with reverse previous-year edge (u2 -> u1) AND reciprocal pair (u3 <-> u4)
    validate_assignment_mapping(
        {"u1": "u3", "u2": "u1", "u3": "u4", "u4": "u2"},
        participants,
    )

    # Rule 1 violation: self-assignment
    with pytest.raises(ValidatorViolationError, match="Rule 1"):
        validate_assignment_mapping(
            {"u1": "u1", "u2": "u3", "u3": "u4", "u4": "u2"},
            participants,
        )

    # Rule 2 violation: directed repeat u1 -> u2 (u1 gifted to b@example.com last year)
    with pytest.raises(ValidatorViolationError, match="Rule 2"):
        validate_assignment_mapping(
            {"u1": "u2", "u2": "u3", "u3": "u4", "u4": "u1"},
            participants,
        )

    # Rule 3 violation: same city AND country
    same_city_participants = [
        *participants[:3],
        {
            "user_id": "u4",
            "email_normalized": "d@example.com",
            "city": "  hyderabad ",
            "country_code": "in",
            "previous_year_recipient_email_normalized": None,
            "participant_status": "confirmed",
        },
    ]
    with pytest.raises(ValidatorViolationError, match="Rule 3"):
        validate_assignment_mapping(
            {"u1": "u4", "u4": "u2", "u2": "u3", "u3": "u1"},
            same_city_participants,
        )


# ---------------------------------------------------------------------------
# 2. Directional Previous-Year Rule, Same-City International Rule & Registry
# ---------------------------------------------------------------------------


def test_directional_previous_year_and_same_city_different_country_draw(
    test_env: tuple[TestClient, SQLiteMultiTableRepository],
) -> None:
    """
    3 participants:
      - Aarav (Hyderabad, IN) gifted to Priya last year (Aarav -> Priya prohibited)
      - Priya (Hyderabad, PK) gifted to Rohan last year (Priya -> Rohan prohibited)
      - Rohan (Paris, FR) gifted to Aarav last year (Rohan -> Aarav prohibited)
    Notice:
      - If Rule 2 were undirected, NO draw would exist!
      - Because Rule 2 is directional AND Hyderabad, IN != Hyderabad, PK:
        the unique valid cycle is Aarav -> Rohan -> Priya -> Aarav (reverse directions!).
    """
    client, repo = test_env
    # Verify zero demo emails are pre-seeded on a clean production-grade repository
    assert repo.list_prior_year_emails() == set()

    # Record prior-year exchange participants in the backend-only registry (as an earlier year's draw does)
    repo.record_prior_year_emails(
        ["aarav@example.com", "priya@example.com", "rohan@example.com"],
        expires_at_epoch=int((datetime.now(timezone.utc) + timedelta(days=365)).timestamp()),
    )

    h_aarav, _ = _signup_user(client, "aarav@example.com", "Aarav")
    h_priya, _ = _signup_user(client, "priya@example.com", "Priya")
    h_rohan, _ = _signup_user(client, "rohan@example.com", "Rohan")

    create_resp = client.post(
        "/api/v1/events",
        headers=h_aarav,
        json={
            "name": "Global Solstice Exchange",
            "budget": {"amount_minor": 250000, "currency": "INR"},
            "registration_close_at": _future_iso(),
            "city": "Hyderabad",
            "country_code": "IN",
            "previous_year_recipient_email": "  PRIYA@example.com ",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    event_id = create_resp.json()["event_id"]

    # Unknown previous-year email NOT in registry must be rejected!
    inv_bad = client.post(f"/api/v1/events/{event_id}/invitations", headers=h_aarav).json()[
        "token"
    ]
    bad_join = client.post(
        f"/api/v1/invitations/{inv_bad}/join",
        headers=h_priya,
        json={
            "display_name": "Priya",
            "city": "Hyderabad",
            "country_code": "PK",
            "previous_year_recipient_email": "never-participated@unknown.org",
        },
    )
    assert bad_join.status_code == 400
    assert bad_join.json()["error"]["code"] == "INVALID_PARTICIPANT_DATA"

    # Join with valid prior-year registry emails
    _invite_and_join(
        client,
        h_aarav,
        event_id,
        h_priya,
        "Priya",
        "Hyderabad",
        "PK",
        "rohan@example.com",
    )
    _invite_and_join(
        client,
        h_aarav,
        event_id,
        h_rohan,
        "Rohan",
        "Paris",
        "FR",
        "aarav@example.com",
    )

    draw_resp = client.post(f"/api/v1/events/{event_id}/draw", headers=h_aarav)
    assert draw_resp.status_code == 200, draw_resp.text
    draw_body = draw_resp.json()
    assert draw_body["assignment_version"] == 1
    assert "assignments" not in draw_body

    # Verify exact reverse cycle: Aarav -> Rohan, Rohan -> Priya, Priya -> Aarav
    m_aarav = client.get(f"/api/v1/events/{event_id}/me/assignment", headers=h_aarav).json()
    m_priya = client.get(f"/api/v1/events/{event_id}/me/assignment", headers=h_priya).json()
    m_rohan = client.get(f"/api/v1/events/{event_id}/me/assignment", headers=h_rohan).json()

    assert m_aarav["recipient"]["display_name"] == "Rohan"
    assert m_rohan["recipient"]["display_name"] == "Priya"
    assert m_priya["recipient"]["display_name"] == "Aarav"


# ---------------------------------------------------------------------------
# 3. Privacy, Threats, Invitations Expiry, Location Lock & Image Revocation
# ---------------------------------------------------------------------------


def test_privacy_boundaries_reusable_invites_and_wishlist_image_revocation(
    test_env: tuple[TestClient, SQLiteMultiTableRepository],
) -> None:
    client, _ = test_env
    h_org, u_org = _signup_user(client, "aarav@example.com", "Aarav Org")
    h_p2, u_p2 = _signup_user(client, "priya@example.com", "Priya")
    h_p3, u_p3 = _signup_user(client, "rohan@example.com", "Rohan")
    h_p4, u_p4 = _signup_user(client, "meera@example.com", "Meera")
    h_outsider, _ = _signup_user(client, "outsider@example.com", "Outsider")

    ev = client.post(
        "/api/v1/events",
        headers=h_org,
        json={
            "name": "Privacy Fortress Exchange",
            "budget": {"amount_minor": 5000, "currency": "USD"},
            "registration_close_at": _future_iso(),
            "city": "Mumbai",
            "country_code": "IN",
        },
    ).json()
    event_id = ev["event_id"]

    # Reusable invite link: multiple participants can join with the same token until draw runs
    shared_token = client.post(
        f"/api/v1/events/{event_id}/invitations", headers=h_org
    ).json()["token"]
    for hdr, name, city, cc in [
        (h_p2, "Priya", "London", "GB"),
        (h_p3, "Rohan", "Tokyo", "JP"),
        (h_p4, "Meera", "Toronto", "CA"),
    ]:
        join_resp = client.post(
            f"/api/v1/invitations/{shared_token}/join",
            headers=hdr,
            json={"display_name": name, "city": city, "country_code": cc},
        )
        assert join_resp.status_code == 200, join_resp.text

    # Link remains active and previewable until draw runs
    preview_resp = client.get(f"/api/v1/invitations/{shared_token}")
    assert preview_resp.status_code == 200
    assert preview_resp.json()["status"] == "valid"

    # Duplicate join by an existing member via the same reusable link is rejected
    dup_resp = client.post(
        f"/api/v1/invitations/{shared_token}/join",
        headers=h_p2,
        json={"display_name": "Priya Again", "city": "London", "country_code": "GB"},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "ALREADY_JOINED"

    # Outsider cannot read event details or roster
    assert client.get(f"/api/v1/events/{event_id}", headers=h_outsider).status_code == 403
    assert (
        client.get(f"/api/v1/events/{event_id}/participants", headers=h_outsider).status_code
        == 403
    )

    # Member roster exposes display_name ONLY (zero emails, zero location, zero user_ids)
    roster = client.get(f"/api/v1/events/{event_id}/participants", headers=h_p2).json()
    assert roster["active_count"] == 4
    for entry in roster["participants"]:
        assert set(entry.keys()) == {"display_name"}

    # Each participant uploads a private wishlist image and saves a wishlist
    headers_by_name = {
        "Aarav Org": (h_org, u_org["user_id"]),
        "Priya": (h_p2, u_p2["user_id"]),
        "Rohan": (h_p3, u_p3["user_id"]),
        "Meera": (h_p4, u_p4["user_id"]),
    }
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
        b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    image_url_by_name: dict[str, str] = {}
    for name, (hdr, _) in headers_by_name.items():
        up = client.post(
            f"/api/v1/events/{event_id}/me/wishlist/images",
            headers=hdr,
            files={"file": ("gift.png", tiny_png, "image/png")},
        )
        assert up.status_code == 201, up.text
        img_data = up.json()
        image_url_by_name[name] = img_data["image_url"]

        wl = client.put(
            f"/api/v1/events/{event_id}/me/wishlist",
            headers=hdr,
            json={
                "items": [
                    {
                        "title": f"{name} Within Budget Book",
                        "price_minor": 3500,
                        "priority": 1,
                        "link": "https://example.com/book",
                        "image_ref": img_data["image_ref"],
                    },
                    {
                        "title": f"{name} Stretch Headphones",
                        "price_minor": 9000,
                        "priority": 2,
                    },
                ]
            },
        )
        assert wl.status_code == 200, wl.text

    # Before draw, organizer cannot view Priya's private wishlist image
    assert client.get(image_url_by_name["Priya"], headers=h_org).status_code == 403

    # Non-organizer cannot trigger draw
    assert client.post(f"/api/v1/events/{event_id}/draw", headers=h_p2).status_code == 403

    # Organizer runs draw
    draw_res = client.post(f"/api/v1/events/{event_id}/draw", headers=h_org)
    assert draw_res.status_code == 200
    assert "assignments" not in draw_res.json()

    # Shared reusable invitation link expires immediately once the draw is published!
    exp_preview = client.get(f"/api/v1/invitations/{shared_token}")
    assert exp_preview.status_code == 410
    assert exp_preview.json()["error"]["code"] == "INVITATION_EXPIRED"

    exp_join = client.post(
        f"/api/v1/invitations/{shared_token}/join",
        headers=h_outsider,
        json={"display_name": "Outsider", "city": "Sydney", "country_code": "AU"},
    )
    assert exp_join.status_code == 410
    assert exp_join.json()["error"]["code"] == "INVITATION_EXPIRED"

    # Location is locked after draw publication (D-030)
    loc_change = client.patch(
        f"/api/v1/events/{event_id}/me/profile",
        headers=h_p2,
        json={"city": "Manchester", "country_code": "GB"},
    )
    assert loc_change.status_code == 409
    assert loc_change.json()["error"]["code"] == "EVENT_NOT_OPEN"

    # Discover each participant's own recipient strictly through their own token
    recipient_of: dict[str, str] = {}
    for name, (hdr, _) in headers_by_name.items():
        match_resp = client.get(f"/api/v1/events/{event_id}/me/assignment", headers=hdr)
        assert match_resp.status_code == 200
        m_data = match_resp.json()
        rec_name = m_data["recipient"]["display_name"]
        recipient_of[name] = rec_name

        # Budget split verification
        assert len(m_data["wishlist"]["within_budget"]) == 1
        assert len(m_data["wishlist"]["over_budget"]) == 1

        # Assigned Santa CAN access their recipient's private wishlist image
        assert client.get(image_url_by_name[rec_name], headers=hdr).status_code == 200

        # Non-assigned non-owner CANNOT access other people's private wishlist images
        for other_name, img_url in image_url_by_name.items():
            if other_name not in {name, rec_name}:
                assert client.get(img_url, headers=hdr).status_code == 403

        # Dashboard notifications contain ZERO recipient names!
        notices = client.get(
            f"/api/v1/events/{event_id}/me/notifications", headers=hdr
        ).json()["notifications"]
        assert len(notices) == 1
        for member_name in headers_by_name:
            assert member_name not in notices[0]["message"]

    # Post-draw withdrawal & dynamic wishlist image revocation test!
    # Pick Priya to withdraw. Find who had Priya (orphan_giver) and whom Priya had (orphan_receiver).
    withdrawing_name = "Priya"
    orphan_receiver = recipient_of[withdrawing_name]
    orphan_giver = next(g for g, r in recipient_of.items() if r == withdrawing_name)

    withdraw_resp = client.post(
        f"/api/v1/events/{event_id}/withdraw",
        headers=headers_by_name[withdrawing_name][0],
    )
    assert withdraw_resp.status_code == 200, withdraw_resp.text
    w_body = withdraw_resp.json()
    assert w_body["recovery_status"] == "succeeded"
    assert w_body["assignment_version"] == 2
    assert "assignments" not in w_body

    # Withdrawn participant can NO LONGER access event assignments
    assert (
        client.get(
            f"/api/v1/events/{event_id}/me/assignment",
            headers=headers_by_name[withdrawing_name][0],
        ).status_code
        == 403
    )

    # Former Santa (orphan_giver) can NO LONGER access withdrawn Priya's wishlist image!
    assert (
        client.get(
            image_url_by_name[withdrawing_name],
            headers=headers_by_name[orphan_giver][0],
        ).status_code
        == 403
    )

    # And whoever is NOW assigned `orphan_receiver` has access, while any displaced former Santa lost access!
    new_recipient_of: dict[str, str] = {}
    for name in ("Aarav Org", "Rohan", "Meera"):
        hdr = headers_by_name[name][0]
        new_match = client.get(f"/api/v1/events/{event_id}/me/assignment", headers=hdr).json()
        assert new_match["assignment_version"] == 2
        new_rec = new_match["recipient"]["display_name"]
        new_recipient_of[name] = new_rec
        assert client.get(image_url_by_name[new_rec], headers=hdr).status_code == 200
        for other_name, img_url in image_url_by_name.items():
            if other_name not in {name, new_rec}:
                assert client.get(img_url, headers=hdr).status_code == 403

    assert set(new_recipient_of.keys()) == {"Aarav Org", "Rohan", "Meera"}
    assert set(new_recipient_of.values()) == {"Aarav Org", "Rohan", "Meera"}
    assert orphan_receiver in new_recipient_of.values()


# ---------------------------------------------------------------------------
# 4. Infeasible Initial Draw & Infeasible Post-Draw Human Recovery Loop
# ---------------------------------------------------------------------------


def test_infeasible_draw_and_post_draw_human_add_participant_recovery(
    test_env: tuple[TestClient, SQLiteMultiTableRepository],
) -> None:
    client, _ = test_env
    h1, _ = _signup_user(client, "u1@example.com", "Alex")
    h2, _ = _signup_user(client, "u2@example.com", "Blair")
    h3, _ = _signup_user(client, "u3@example.com", "Casey")
    h4, _ = _signup_user(client, "u4@example.com", "Devon")

    # All 3 initial participants in the same city -> draw must fail with 422 DRAW_NOT_FEASIBLE
    same_city_ev = client.post(
        "/api/v1/events",
        headers=h1,
        json={
            "name": "Same City Infeasible Test",
            "budget": {"amount_minor": 10000, "currency": "EUR"},
            "registration_close_at": _future_iso(),
            "city": "Berlin",
            "country_code": "DE",
        },
    ).json()
    sc_id = same_city_ev["event_id"]
    _invite_and_join(client, h1, sc_id, h2, "Blair", "Berlin", "DE")
    _invite_and_join(client, h1, sc_id, h3, "Casey", "  berlin ", "de")

    infeasible_draw = client.post(f"/api/v1/events/{sc_id}/draw", headers=h1)
    assert infeasible_draw.status_code == 422
    err = infeasible_draw.json()["error"]
    assert err["code"] == "DRAW_NOT_FEASIBLE"
    assert "SAME_CITY_MAJORITY_CONCENTRATION" in err["diagnostics"]["reason_codes"]

    # Now create a valid 3-person event, draw it, have 1 person withdraw (leaving 2 -> infeasible),
    # then resolve via approved human action: add a 4th participant and re-run draw!
    ev2 = client.post(
        "/api/v1/events",
        headers=h1,
        json={
            "name": "Human Recovery Loop Event",
            "budget": {"amount_minor": 4000, "currency": "GBP"},
            "registration_close_at": _future_iso(),
            "city": "Dublin",
            "country_code": "IE",
        },
    ).json()["event_id"]
    _invite_and_join(client, h1, ev2, h2, "Blair", "Seoul", "KR")
    _invite_and_join(client, h1, ev2, h3, "Casey", "Lima", "PE")

    assert client.post(f"/api/v1/events/{ev2}/draw", headers=h1).status_code == 200

    # Casey withdraws -> only 2 active remain -> enters `recovery_needed` immediately
    w_res = client.post(f"/api/v1/events/{ev2}/withdraw", headers=h3)
    assert w_res.status_code == 200
    assert w_res.json()["recovery_status"] == "infeasible"
    assert w_res.json()["event_status"] == "recovery_needed"

    rec_status = client.get(f"/api/v1/events/{ev2}/recovery-status", headers=h1).json()
    assert rec_status["recovery_needed"] is True
    assert rec_status["recovery_cases"][0]["status"] == "infeasible"

    # Organizer adds Devon (Ottawa, CA) via a new single-use invitation and re-runs draw!
    _invite_and_join(client, h1, ev2, h4, "Devon", "Ottawa", "CA")
    redraw = client.post(f"/api/v1/events/{ev2}/draw", headers=h1)
    assert redraw.status_code == 200
    assert redraw.json()["assignment_version"] == 2
    assert redraw.json()["status"] == "drawn"


# ---------------------------------------------------------------------------
# 5. Multi-Event Isolation & Optimistic Version Concurrency
# ---------------------------------------------------------------------------


def test_multi_event_isolation_and_optimistic_version_locking(
    test_env: tuple[TestClient, SQLiteMultiTableRepository],
) -> None:
    client, repo = test_env
    h1, u1 = _signup_user(client, "m1@example.com", "Maya")
    h2, u2 = _signup_user(client, "m2@example.com", "Noah")
    h3, u3 = _signup_user(client, "m3@example.com", "Omar")

    ev_a = client.post(
        "/api/v1/events",
        headers=h1,
        json={
            "name": "Event Alpha",
            "budget": {"amount_minor": 3000, "currency": "USD"},
            "registration_close_at": _future_iso(),
            "city": "Austin",
            "country_code": "US",
        },
    ).json()["event_id"]

    ev_b = client.post(
        "/api/v1/events",
        headers=h2,
        json={
            "name": "Event Beta",
            "budget": {"amount_minor": 5000, "currency": "CAD"},
            "registration_close_at": _future_iso(),
            "city": "Vancouver",
            "country_code": "CA",
        },
    ).json()["event_id"]

    _invite_and_join(client, h1, ev_a, h2, "Noah", "Vancouver", "CA")
    _invite_and_join(client, h1, ev_a, h3, "Omar", "Cairo", "EG")

    _invite_and_join(client, h2, ev_b, h1, "Maya", "Austin", "US")
    _invite_and_join(client, h2, ev_b, h3, "Omar", "Cairo", "EG")

    # Organizer permissions are event-scoped: Maya cannot draw Event Beta
    assert client.post(f"/api/v1/events/{ev_b}/draw", headers=h1).status_code == 403
    assert client.post(f"/api/v1/events/{ev_a}/draw", headers=h1).status_code == 200
    assert client.post(f"/api/v1/events/{ev_b}/draw", headers=h2).status_code == 200

    # Withdrawing from Event Alpha does not affect Event Beta
    client.post(f"/api/v1/events/{ev_a}/withdraw", headers=h3)
    beta_match = client.get(f"/api/v1/events/{ev_b}/me/assignment", headers=h3)
    assert beta_match.status_code == 200
    assert beta_match.json()["assignment_version"] == 1

    # Event list summaries report accurate active member counts per event
    listed_events = {
        ev["event_id"]: ev
        for ev in client.get("/api/v1/events", headers=h1).json()["events"]
    }
    assert listed_events[ev_a]["active_participant_count"] == 2
    assert listed_events[ev_b]["active_participant_count"] == 3

    # Optimistic concurrency lock: stale expected_version fails cleanly
    with pytest.raises(AssignmentVersionConflictError):
        repo.publish_initial_draw(
            event_id=ev_b,
            expected_version=0,  # Stale! Current version is already 1
            new_version=1,
            assignments={
                u1["user_id"]: u2["user_id"],
                u2["user_id"]: u3["user_id"],
                u3["user_id"]: u1["user_id"],
            },
            algorithm_metadata={"strategy": "test"},
            notifications=[],
            participant_emails=[],
            ttl_epoch=int(datetime.now(timezone.utc).timestamp()) + 3600,
        )


# ---------------------------------------------------------------------------
# 6. Zero-Log Privacy, Minimal-Disruption Notice Scoping & Lambda Adapter
# ---------------------------------------------------------------------------


def test_minimal_disruption_notifications_only_for_affected_givers_and_zero_log_leaks(
    test_env: tuple[TestClient, SQLiteMultiTableRepository],
    caplog: pytest.LogCaptureFixture,
) -> None:
    import logging

    caplog.set_level(logging.INFO, logger="santastic_sync")
    client, _ = test_env

    # 5 participants in 5 distinct cities -> direct_splice touches ONLY 1 giver (0 unaffected)!
    users = [
        ("aarav@example.com", "Aarav", "Delhi", "IN"),
        ("priya@example.com", "Priya", "London", "GB"),
        ("rohan@example.com", "Rohan", "Tokyo", "JP"),
        ("meera@example.com", "Meera", "Toronto", "CA"),
        ("kenji@example.com", "Kenji", "Sydney", "AU"),
    ]
    hdrs: dict[str, dict[str, str]] = {}
    for email, name, _, _ in users:
        h, _ = _signup_user(client, email, name)
        hdrs[name] = h

    ev_id = client.post(
        "/api/v1/events",
        headers=hdrs["Aarav"],
        json={
            "name": "Five City Splice Test",
            "budget": {"amount_minor": 8000, "currency": "USD"},
            "registration_close_at": _future_iso(),
            "city": "Delhi",
            "country_code": "IN",
        },
    ).json()["event_id"]

    raw_tokens: list[str] = []
    for _, name, city, cc in users[1:]:
        tok = _invite_and_join(client, hdrs["Aarav"], ev_id, hdrs[name], name, city, cc)
        raw_tokens.append(tok)

    assert client.post(f"/api/v1/events/{ev_id}/draw", headers=hdrs["Aarav"]).status_code == 200

    v1_matches = {
        name: client.get(f"/api/v1/events/{ev_id}/me/assignment", headers=h).json()["recipient"][
            "display_name"
        ]
        for name, h in hdrs.items()
    }

    # Kenji withdraws -> orphan_giver (who drew Kenji) can splice directly to Kenji's recipient!
    orphan_giver = next(g for g, r in v1_matches.items() if r == "Kenji")
    client.post(f"/api/v1/events/{ev_id}/withdraw", headers=hdrs["Kenji"])

    for name in ("Aarav", "Priya", "Rohan", "Meera"):
        notices = client.get(
            f"/api/v1/events/{ev_id}/me/notifications", headers=hdrs[name]
        ).json()["notifications"]
        types = [n["type"] for n in notices]
        if name == orphan_giver:
            assert "assignment_changed" in types
        else:
            # Untouched givers keep their exact assignment and do NOT get a false change notice!
            assert "assignment_changed" not in types
            v2_rec = client.get(
                f"/api/v1/events/{ev_id}/me/assignment", headers=hdrs[name]
            ).json()["recipient"]["display_name"]
            assert v2_rec == v1_matches[name]

    # Verify logs contain ZERO raw invitation tokens, emails, or display names
    combined_logs = "\n".join(caplog.messages)
    for tok in raw_tokens:
        assert tok not in combined_logs
    for email, name, _, _ in users:
        assert email not in combined_logs
        assert name not in combined_logs


def test_mangum_lambda_handler_processes_apigw_v2_http_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib

    monkeypatch.setenv("SQLITE_PATH", ":memory:")
    import lambda_handler

    importlib.reload(lambda_handler)

    apigw_v2_event = {
        "version": "2.0",
        "routeKey": "GET /api/v1/health",
        "rawPath": "/api/v1/health",
        "rawQueryString": "",
        "headers": {"host": "example.execute-api.ap-south-1.amazonaws.com"},
        "requestContext": {
            "accountId": "123456789012",
            "apiId": "api123",
            "domainName": "example.execute-api.ap-south-1.amazonaws.com",
            "domainPrefix": "example",
            "http": {
                "method": "GET",
                "path": "/api/v1/health",
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "pytest",
            },
            "requestId": "req-1",
            "routeKey": "GET /api/v1/health",
            "stage": "$default",
            "time": "18/Dec/2026:10:00:00 +0000",
            "timeEpoch": 1797588000000,
        },
        "isBase64Encoded": False,
    }
    res = lambda_handler.handler(apigw_v2_event, None)
    assert res["statusCode"] == 200


# ---------------------------------------------------------------------------
# 7. Single-Session Enforcement, Cognito RS256 JWKS, & Large DynamoDB Images
# ---------------------------------------------------------------------------


def test_single_session_enforcement_and_server_side_logout_revocation(
    test_env: tuple[TestClient, SQLiteMultiTableRepository],
) -> None:
    client, _ = test_env
    h_session_1, _ = _signup_user(client, "single@domain.org", "Single User", "StrongPass2026")

    # Session 1 is active initially
    assert client.get("/api/v1/auth/me", headers=h_session_1).status_code == 200

    # A second login rotates the active session and immediately invalidates Session 1
    login_2 = client.post(
        "/api/v1/auth/login",
        json={"email": "single@domain.org", "password": "StrongPass2026"},
    )
    assert login_2.status_code == 200
    assert login_2.json()["remember_me"] is False
    assert login_2.json()["expires_in"] == 3600
    h_session_2 = {"Authorization": f"Bearer {login_2.json()['access_token']}"}

    assert client.get("/api/v1/auth/me", headers=h_session_1).status_code == 401
    assert client.get("/api/v1/events", headers=h_session_1).status_code == 401
    assert client.get("/api/v1/auth/me", headers=h_session_2).status_code == 200

    # Remember Me login issues a 14-day persistent token while still rotating single session
    login_remember = client.post(
        "/api/v1/auth/login",
        json={"email": "single@domain.org", "password": "StrongPass2026", "remember_me": True},
    )
    assert login_remember.status_code == 200
    assert login_remember.json()["remember_me"] is True
    assert login_remember.json()["expires_in"] == 14 * 24 * 60 * 60
    h_remember = {"Authorization": f"Bearer {login_remember.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=h_session_2).status_code == 401
    assert client.get("/api/v1/auth/me", headers=h_remember).status_code == 200

    # Server-side logout immediately revokes the Remember Me session
    logout_res = client.post("/api/v1/auth/logout", headers=h_remember)
    assert logout_res.status_code == 200
    assert client.get("/api/v1/auth/me", headers=h_remember).status_code == 401
    assert client.post("/api/v1/auth/session", headers=h_remember).status_code == 401


def _b64url_encode(raw: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _sign_rs256_jwt(
    header: dict[str, Any],
    payload: dict[str, Any],
    n: int,
    d: int,
) -> str:
    import hashlib
    import json

    k = (n.bit_length() + 7) // 8
    h_seg = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_seg = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")

    digest = hashlib.sha256(signing_input).digest()
    prefix = bytes.fromhex("3031300d060960864801650304020105000420")
    t = prefix + digest
    em = b"\x00\x01" + (b"\xff" * (k - len(t) - 3)) + b"\x00" + t
    sig_int = pow(int.from_bytes(em, "big"), d, n)
    s_seg = _b64url_encode(sig_int.to_bytes(k, "big"))
    return f"{h_seg}.{p_seg}.{s_seg}"


def test_cognito_rs256_jwks_verification_and_single_session_rotation() -> None:
    from app.adapters.cognito_auth import CognitoJwtAuthAdapter

    # Deterministic 2048-bit RSA test keypair using two known 1024-bit safe primes (RFC 3526 / Oakley primes)
    p = int(
        "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD1"
        "29024E088A67CC74020BBEA63B139B22514A08798E3404DD"
        "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245"
        "E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
        "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE65381"
        "FFFFFFFFFFFFFFFF",
        16,
    )
    # Distinct 1024-bit prime q (2^1024 - 1093337)
    q = (1 << 1024) - 1093337
    n = p * q
    e = 65537
    phi = (p - 1) * (q - 1)
    d = pow(e, -1, phi)

    k = (n.bit_length() + 7) // 8
    jwk = {
        "kty": "RSA",
        "kid": "cognito-Asia-key-1",
        "use": "sig",
        "alg": "RS256",
        "n": _b64url_encode(n.to_bytes(k, "big")),
        "e": _b64url_encode(e.to_bytes(3, "big")),
    }

    pool_id = "ap-south-1_ProdPool01"
    client_id = "7prodclientid123456789"
    issuer = f"https://cognito-idp.ap-south-1.amazonaws.com/{pool_id}"

    settings = Settings(
        environment="production",
        db_backend="sqlite",
        sqlite_path=":memory:",
        dynamodb_endpoint=None,
        aws_region="ap-south-1",
        auth_mode="cognito",
        jwt_secret="unused-in-cognito-mode-placeholder-32chars",
        jwt_issuer="santastic-sync",
        jwt_audience="santastic-sync-web",
        jwt_ttl_seconds=3600,
        cognito_user_pool_id=pool_id,
        cognito_app_client_id=client_id,
        allowed_origins=["https://main.d1234.amplifyapp.com"],
        max_event_participants=200,
        max_wishlist_image_bytes=2 * 1024 * 1024,
        expose_recipient_location=False,
    )
    cognito_adapter = CognitoJwtAuthAdapter(
        settings=settings,
        jwks_fetcher=lambda _url: {"keys": [jwk]},
    )
    repo = SQLiteMultiTableRepository(":memory:")
    app = create_app(settings=settings, repository=repo, auth_provider=cognito_adapter)
    client = TestClient(app)

    # Local login/signup endpoints must reject calls in Cognito mode
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "user@domain.org", "password": "Password123"},
        ).status_code
        == 400
    )

    now_ts = int(datetime.now(timezone.utc).timestamp())
    valid_token_1 = _sign_rs256_jwt(
        {"alg": "RS256", "kid": "cognito-Asia-key-1", "typ": "JWT"},
        {
            "sub": "cognito-sub-uuid-001",
            "iss": issuer,
            "aud": client_id,
            "token_use": "id",
            "email": "realuser@domain.org",
            "name": "Real User",
            "jti": "cog-jti-1",
            "iat": now_ts,
            "exp": now_ts + 3600,
        },
        n,
        d,
    )

    # Tampered signature must fail with 401
    tampered = valid_token_1[:-4] + ("AAAA" if not valid_token_1.endswith("AAAA") else "BBBB")
    assert (
        client.get("/api/v1/events", headers={"Authorization": f"Bearer {tampered}"}).status_code
        == 401
    )

    # Wrong audience must fail with 401
    wrong_aud_token = _sign_rs256_jwt(
        {"alg": "RS256", "kid": "cognito-Asia-key-1", "typ": "JWT"},
        {
            "sub": "cognito-sub-uuid-001",
            "iss": issuer,
            "aud": "other-client-id",
            "token_use": "id",
            "email": "realuser@domain.org",
            "jti": "cog-jti-bad",
            "iat": now_ts,
            "exp": now_ts + 3600,
        },
        n,
        d,
    )
    assert (
        client.get(
            "/api/v1/events", headers={"Authorization": f"Bearer {wrong_aud_token}"}
        ).status_code
        == 401
    )

    # Establish Session 1 with valid RS256 Cognito IdToken
    h_cog_1 = {"Authorization": f"Bearer {valid_token_1}"}
    s1 = client.post("/api/v1/auth/session", headers=h_cog_1)
    assert s1.status_code == 200
    assert s1.json()["user"]["email"] == "realuser@domain.org"
    assert client.get("/api/v1/events", headers=h_cog_1).status_code == 200

    # Establish Session 2 -> invalidates Session 1 immediately
    valid_token_2 = _sign_rs256_jwt(
        {"alg": "RS256", "kid": "cognito-Asia-key-1", "typ": "JWT"},
        {
            "sub": "cognito-sub-uuid-001",
            "iss": issuer,
            "aud": client_id,
            "token_use": "id",
            "email": "realuser@domain.org",
            "name": "Real User",
            "jti": "cog-jti-2",
            "iat": now_ts + 1,
            "exp": now_ts + 3600,
        },
        n,
        d,
    )
    h_cog_2 = {"Authorization": f"Bearer {valid_token_2}"}
    assert client.post("/api/v1/auth/session", headers=h_cog_2).status_code == 200
    assert client.get("/api/v1/events", headers=h_cog_1).status_code == 401
    assert client.get("/api/v1/events", headers=h_cog_2).status_code == 200


def test_dynamodb_large_wishlist_image_chunking_respects_400kb_item_limit() -> None:
    import json
    import os
    from app.adapters.dynamodb_repo import DynamoDBMultiTableRepository
    from app.config import load_settings

    class _FakeBatchWriter:
        def __init__(self, store: list[dict[str, Any]]) -> None:
            self._store = store

        def __enter__(self) -> "_FakeBatchWriter":
            return self

        def __exit__(self, *_: Any) -> None:
            return None

        def put_item(self, Item: dict[str, Any]) -> None:
            # Enforce DynamoDB's hard 400 KB (409,600 byte) per-item limit!
            serialized_bytes = len(json.dumps(Item).encode("utf-8"))
            assert serialized_bytes < 400_000, f"DynamoDB item exceeded 400 KB: {serialized_bytes}"
            self._store.append(dict(Item))

    class _FakeWishlistImagesTable:
        def __init__(self) -> None:
            self.items: list[dict[str, Any]] = []

        def batch_writer(self) -> _FakeBatchWriter:
            return _FakeBatchWriter(self.items)

        def query(self, **kwargs: Any) -> dict[str, Any]:
            # Simulate DynamoDB pagination (max 2 items per page)
            start_idx = int(kwargs.get("ExclusiveStartKey", 0))
            ordered = sorted(self.items, key=lambda r: int(r["chunk_index"]))
            page = ordered[start_idx : start_idx + 2]
            resp: dict[str, Any] = {"Items": page}
            if start_idx + 2 < len(ordered):
                resp["LastEvaluatedKey"] = start_idx + 2
            return resp

    class _FakeDdbResource:
        def __init__(self) -> None:
            self.img_table = _FakeWishlistImagesTable()

        def Table(self, _name: str) -> _FakeWishlistImagesTable:
            return self.img_table

    fake_resource = _FakeDdbResource()
    repo = DynamoDBMultiTableRepository(
        settings=load_settings(),
        dynamodb_resource=fake_resource,
        dynamodb_client=object(),
    )

    # 1.25 MB deterministic payload -> requires 6 chunks, each safely < 400 KB
    large_photo = os.urandom(1_250_000)
    repo.put_wishlist_image(
        image_id="img-large-01",
        event_id="ev-01",
        owner_user_id="user-01",
        content_type="image/jpeg",
        data=large_photo,
    )
    assert len(fake_resource.img_table.items) == 6

    loaded = repo.get_wishlist_image("img-large-01")
    assert loaded is not None
    assert loaded["content_type"] == "image/jpeg"
    assert loaded["image_bytes"] == large_photo


def test_production_config_enforces_asia_region_and_explicit_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import load_settings

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("AUTH_MODE", "cognito")
    monkeypatch.setenv("COGNITO_USER_POOL_ID", "us-east-1_abc")
    monkeypatch.setenv("COGNITO_APP_CLIENT_ID", "client123")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://main.d123.amplifyapp.com")

    with pytest.raises(ValueError, match="D-033"):
        load_settings()

    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setenv("COGNITO_USER_POOL_ID", "ap-south-1_abc")
    cfg = load_settings()
    assert cfg.aws_region == "ap-south-1"
    assert cfg.auth_mode == "cognito"
    assert cfg.db_backend == "dynamodb"


def test_extenddb_local_configuration_and_schema_init(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.adapters.dynamodb_repo import DEFAULT_TABLE_NAMES
    from app.config import DEFAULT_EXTENDDB_ENDPOINT, load_settings
    from scripts.init_dynamodb import create_tables

    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("DB_BACKEND", "extenddb")
    monkeypatch.delenv("DYNAMODB_ENDPOINT", raising=False)
    monkeypatch.delenv("EXTENDDB_ENDPOINT", raising=False)

    cfg_default = load_settings()
    assert cfg_default.db_backend == "dynamodb"
    assert cfg_default.dynamodb_endpoint == DEFAULT_EXTENDDB_ENDPOINT

    monkeypatch.setenv("EXTENDDB_ENDPOINT", "http://127.0.0.1:19090")
    cfg_custom = load_settings()
    assert cfg_custom.dynamodb_endpoint == "http://127.0.0.1:19090"

    monkeypatch.setenv("DYNAMODB_ENDPOINT", "http://extenddb:18080")
    cfg_override = load_settings()
    assert cfg_override.dynamodb_endpoint == "http://extenddb:18080"

    class _FakeExtendDbClient:
        def __init__(self) -> None:
            self.tables: dict[str, dict[str, Any]] = {}
            self.ttls: dict[str, dict[str, Any]] = {}

        def list_tables(self) -> dict[str, list[str]]:
            return {"TableNames": sorted(self.tables.keys())}

        def create_table(self, **kwargs: Any) -> dict[str, Any]:
            name = kwargs["TableName"]
            assert kwargs["BillingMode"] == "PAY_PER_REQUEST"
            self.tables[name] = kwargs
            return {"TableDescription": {"TableName": name}}

        def describe_time_to_live(self, TableName: str) -> dict[str, Any]:
            spec = self.ttls.get(TableName)
            status = "ENABLED" if spec and spec.get("Enabled") else "DISABLED"
            return {"TimeToLiveDescription": {"TimeToLiveStatus": status}}

        def update_time_to_live(
            self, TableName: str, TimeToLiveSpecification: dict[str, Any]
        ) -> dict[str, Any]:
            self.ttls[TableName] = dict(TimeToLiveSpecification)
            return {"TimeToLiveSpecification": TimeToLiveSpecification}

    fake_client = _FakeExtendDbClient()
    created_first = create_tables(wait_seconds=0, client=fake_client)
    assert set(created_first) == set(DEFAULT_TABLE_NAMES.values())
    assert len(fake_client.tables) == 11
    assert fake_client.ttls[DEFAULT_TABLE_NAMES["prior_year_emails"]] == {
        "Enabled": True,
        "AttributeName": "expires_at",
    }
    assert fake_client.ttls[DEFAULT_TABLE_NAMES["assignments"]] == {
        "Enabled": True,
        "AttributeName": "expires_at",
    }

    # Re-running schema initialization must be idempotent
    created_second = create_tables(wait_seconds=0, client=fake_client)
    assert created_second == []


def test_dynamodb_reusable_invitation_redemption_and_expiry() -> None:
    from boto3.dynamodb.types import TypeDeserializer
    from app.adapters.dynamodb_repo import DEFAULT_TABLE_NAMES, DynamoDBMultiTableRepository
    from app.config import load_settings
    from app.errors import AlreadyJoinedError, InvitationExpiredError

    deserializer = TypeDeserializer()

    class _FakeTable:
        def __init__(self, key_fields: tuple[str, ...]) -> None:
            self.key_fields = key_fields
            self.items: dict[tuple[Any, ...], dict[str, Any]] = {}

        def _k(self, item_or_key: dict[str, Any]) -> tuple[Any, ...]:
            return tuple(item_or_key[f] for f in self.key_fields)

        def put_item(self, Item: dict[str, Any]) -> None:
            self.items[self._k(Item)] = dict(Item)

        def get_item(self, Key: dict[str, Any]) -> dict[str, Any]:
            found = self.items.get(self._k(Key))
            return {"Item": dict(found)} if found is not None else {}

        def query(self, **kwargs: Any) -> dict[str, Any]:
            # Supports GSI_EventInvites and EventParticipants queries by event_id
            return {"Items": [dict(v) for v in self.items.values()]}

        def update_item(
            self,
            Key: dict[str, Any],
            UpdateExpression: str,
            ExpressionAttributeValues: dict[str, Any],
            **kwargs: Any,
        ) -> None:
            row = self.items[self._k(Key)]
            if ":exp" in ExpressionAttributeValues:
                row["status"] = ExpressionAttributeValues[":exp"]
            if ":ts" in ExpressionAttributeValues:
                row["expires_at"] = ExpressionAttributeValues[":ts"]

    class _FakeResource:
        def __init__(self) -> None:
            self.tables = {
                DEFAULT_TABLE_NAMES["invitations"]: _FakeTable(("token_hash",)),
                DEFAULT_TABLE_NAMES["events"]: _FakeTable(("event_id",)),
                DEFAULT_TABLE_NAMES["participants"]: _FakeTable(("event_id", "user_id")),
            }

        def Table(self, name: str) -> _FakeTable:
            return self.tables[name]

    class _FakeDdbError(Exception):
        def __init__(self, reasons: list[dict[str, str]]) -> None:
            super().__init__("TransactionCanceledException")
            self.response = {
                "Error": {"Code": "TransactionCanceledException"},
                "CancellationReasons": reasons,
            }

    class _FakeClient:
        def __init__(self, resource: _FakeResource) -> None:
            self.resource = resource

        def transact_write_items(self, TransactItems: list[dict[str, Any]]) -> None:
            reasons: list[dict[str, str]] = []
            failed = False
            pending_puts: list[tuple[_FakeTable, dict[str, Any]]] = []

            for op in TransactItems:
                if "ConditionCheck" in op:
                    chk = op["ConditionCheck"]
                    tbl = self.resource.Table(chk["TableName"])
                    key = {k: deserializer.deserialize(v) for k, v in chk["Key"].items()}
                    row = tbl.items.get(tbl._k(key))
                    vals = {
                        k: deserializer.deserialize(v)
                        for k, v in chk["ExpressionAttributeValues"].items()
                    }
                    expr = chk["ConditionExpression"]
                    ok = False
                    if row is not None:
                        if expr == "#st = :active":
                            ok = row.get("status") == vals[":active"]
                        elif expr == "#st IN (:open, :rec)":
                            ok = row.get("status") in {vals[":open"], vals[":rec"]}
                    if ok:
                        reasons.append({"Code": "None"})
                    else:
                        reasons.append({"Code": "ConditionalCheckFailed"})
                        failed = True
                elif "Put" in op:
                    put = op["Put"]
                    tbl = self.resource.Table(put["TableName"])
                    item = {k: deserializer.deserialize(v) for k, v in put["Item"].items()}
                    if tbl._k(item) in tbl.items:
                        reasons.append({"Code": "ConditionalCheckFailed"})
                        failed = True
                    else:
                        reasons.append({"Code": "None"})
                        pending_puts.append((tbl, item))

            if failed:
                raise _FakeDdbError(reasons)
            for tbl, item in pending_puts:
                tbl.put_item(Item=item)

    fake_resource = _FakeResource()
    fake_client = _FakeClient(fake_resource)
    repo = DynamoDBMultiTableRepository(
        settings=load_settings(),
        dynamodb_resource=fake_resource,
        dynamodb_client=fake_client,
    )

    ev_id = "ev-ddb-01"
    fake_resource.Table(DEFAULT_TABLE_NAMES["events"]).put_item(
        Item={"event_id": ev_id, "status": "open", "current_assignment_version": 0}
    )

    # 1. put_invitation strips None attributes (no NULL `used_at` written to DynamoDB)
    repo.put_invitation(
        {
            "invitation_id": "inv-new",
            "event_id": ev_id,
            "token_hash": "hash-new",
            "created_by": "org-1",
            "created_at": _future_iso(-1),
            "expires_at": _future_iso(10),
            "used_at": None,
            "status": "active",
        }
    )
    stored_new = fake_resource.Table(DEFAULT_TABLE_NAMES["invitations"]).items[("hash-new",)]
    assert "used_at" not in stored_new

    # 2. Legacy prod invitation item with explicit `used_at: None` (DynamoDB NULL) ALSO works
    fake_resource.Table(DEFAULT_TABLE_NAMES["invitations"]).put_item(
        Item={
            "invitation_id": "inv-legacy",
            "event_id": ev_id,
            "token_hash": "hash-legacy",
            "created_by": "org-1",
            "created_at": _future_iso(-1),
            "expires_at": _future_iso(10),
            "used_at": None,
            "status": "active",
        }
    )

    # Multiple users join via the same legacy link without error
    for uid, name in [("u-1", "Tushar"), ("u-2", "Buga")]:
        repo.redeem_invitation_and_join(
            token_hash="hash-legacy",
            participant_item={
                "event_id": ev_id,
                "user_id": uid,
                "display_name_snapshot": name,
                "email_normalized": f"{uid}@example.com",
                "city": "City" + uid,
                "country_code": "IN",
                "normalized_city_country_key": f"city{uid}|IN",
                "participant_status": "confirmed",
            },
            max_participants=100,
        )

    assert len(fake_resource.Table(DEFAULT_TABLE_NAMES["participants"]).items) == 2
    assert repo.get_invitation_by_hash("hash-legacy")["status"] == "active"

    # Duplicate join by same user raises AlreadyJoinedError
    with pytest.raises(AlreadyJoinedError):
        repo.redeem_invitation_and_join(
            token_hash="hash-legacy",
            participant_item={
                "event_id": ev_id,
                "user_id": "u-1",
                "display_name_snapshot": "Tushar",
                "email_normalized": "u-1@example.com",
                "city": "Cityu-1",
                "country_code": "IN",
                "normalized_city_country_key": "cityu-1|IN",
                "participant_status": "confirmed",
            },
            max_participants=100,
        )

    # Expiring event invitations (as done on draw) immediately invalidates all active links
    repo.expire_event_invitations(ev_id)
    assert repo.get_invitation_by_hash("hash-legacy")["status"] == "expired"
    assert repo.get_invitation_by_hash("hash-new")["status"] == "expired"

    with pytest.raises(InvitationExpiredError):
        repo.redeem_invitation_and_join(
            token_hash="hash-legacy",
            participant_item={
                "event_id": ev_id,
                "user_id": "u-3",
                "display_name_snapshot": "Late User",
                "email_normalized": "u-3@example.com",
                "city": "Delhi",
                "country_code": "IN",
                "normalized_city_country_key": "delhi|IN",
                "participant_status": "confirmed",
            },
            max_participants=100,
        )
