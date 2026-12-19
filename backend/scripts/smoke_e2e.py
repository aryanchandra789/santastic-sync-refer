"""End-to-end smoke test against running local servers (via Vite proxy on :5173)."""
import json
import sys
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5173/api/v1"


def call(method, path, token=None, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


run = uuid.uuid4().hex[:6]
people = [("Ana", "Delhi", "IN"), ("Ben", "London", "GB"), ("Cai", "Tokyo", "JP"), ("Dee", "Lima", "PE")]
tokens = {}
for name, _, _ in people:
    s, d = call("POST", "/auth/signup", body={"email": f"{name.lower()}-{run}@smoke.test", "password": "SmokeTest2026", "display_name": name})
    assert s == 201, d
    tokens[name] = d["access_token"]

s, ev = call("POST", "/events", tokens["Ana"], {
    "name": "Smoke Exchange", "budget": {"amount_minor": 150000, "currency": "INR"},
    "registration_close_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
    "city": "Delhi", "country_code": "IN"})
assert s == 201, ev
eid = ev["event_id"]
for name, city, cc in people[1:]:
    s, inv = call("POST", f"/events/{eid}/invitations", tokens["Ana"])
    s, j = call("POST", f"/invitations/{inv['token']}/join", tokens[name], {"display_name": name, "city": city, "country_code": cc})
    assert s == 200, j

s, d = call("POST", f"/events/{eid}/draw", tokens["Ana"])
assert s == 200 and "assignments" not in d, d
print("draw:", d["assignment_version"], d["algorithm_metadata"]["strategy"])
for name in tokens:
    s, m = call("GET", f"/events/{eid}/me/assignment", tokens[name])
    assert s == 200, m
    print(f"  {name} -> (private) ok")

s, w = call("POST", f"/events/{eid}/withdraw", tokens["Dee"])
assert s == 200 and w["recovery_status"] == "succeeded", w
print("withdraw/recovery:", w["recovery_status"], "v", w["assignment_version"])
s, r = call("GET", f"/events/{eid}/recovery-status", tokens["Ana"])
print("organizer sees strategy:", r["recovery_cases"][0]["diagnostic_summary"].get("strategy"))
print("E2E SMOKE PASSED")
