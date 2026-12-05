"""Dashboard auto-enrolment tests (fake bridge runner, no model needed).

Drives the real Flask routes against a temp data dir and asserts that
embeddings appear automatically at each step of the caregiver flow:
add person (+profile photo) -> upload enrolment photos -> camera capture
(background worker) -> consent revoke removes / re-grant restores ->
photo deletion syncs -> late consent enrols -> delete person cleans up.

The bridge subprocess is replaced with a fake that mirrors
dashboard_bridge.embed_person semantics (sync: one embedding per source
photo) and writes through the real database layer.

Run with the dashboard venv:
    .venv/bin/python dashboard/tests/test_auto_embed.py
"""
import base64
import os
import sys
import tempfile
import time
from io import BytesIO
from pathlib import Path

DASHBOARD_DIR = Path(__file__).resolve().parent.parent
os.environ["DASHBOARD_DATA_DIR"] = tempfile.mkdtemp(prefix="smaran-dash-")
sys.path.insert(0, str(DASHBOARD_DIR))

import dashboard as dash  # noqa: E402  (dashboard.py)
import database as db  # noqa: E402
import face_embedding  # noqa: E402

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAwMCAO+ip1sAAAAASUVORK5CYII="
)


def fake_run_bridge(person_ids=None):
    """Mirror bridge sync semantics without InsightFace."""
    results = []
    for pid in person_ids or []:
        person = db.get_person(pid)
        if person is None:
            continue
        if person["consent_status"] != "granted":
            db.delete_embeddings(pid)
            results.append(
                {"person_id": pid, "name": person["preferred_name"],
                 "status": "consent_required", "stored": 0, "photos": 0,
                 "removed": 0, "skipped": []}
            )
            continue
        sources = [r["filename"] for r in db.list_enrolment_photos(pid)]
        if person["photo_path"] and person["photo_path"] not in sources:
            sources.append(person["photo_path"])
        db.delete_embeddings(pid)
        if sources:
            db.add_embeddings(pid, [b"\x00" * 2048] * len(sources))
        results.append(
            {"person_id": pid, "name": person["preferred_name"],
             "status": "embedded" if sources else "no_photos",
             "stored": len(sources), "photos": len(sources),
             "removed": 0, "skipped": []}
        )
    return face_embedding.BridgeResult(ok=True, returncode=0, results=results)


face_embedding.run_bridge = fake_run_bridge

db.init_db()
client = dash.app.test_client()


def photo_tuple(name="photo.png"):
    return (BytesIO(PNG), name)


def add_person(name, *, consent=True, with_photo=True):
    data = {
        "preferred_name": name,
        "relationship": "family",
        "memory_cue": "demo cue",
        "cue_level": "2",
        "active": "on",
        "consent_status": "granted" if consent else "pending",
        "consent_recorded_by": "Tester",
    }
    if consent:
        data["caregiver_consent"] = "on"
        data["photo_consent"] = "on"
    if with_photo:
        data["photo"] = photo_tuple("me.png")
    resp = client.post("/people/new", data=data, content_type="multipart/form-data")
    assert resp.status_code == 302, resp.status_code
    person = next(p for p in db.list_people() if p["preferred_name"] == name)
    return person["id"]


def wait_for_embeddings(person_id, expected, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if db.count_embeddings(person_id) == expected:
            return
        time.sleep(0.1)
    raise AssertionError(
        f"person {person_id}: expected {expected} embeddings, "
        f"got {db.count_embeddings(person_id)}"
    )


# --- 1. Add person with consent + profile photo -> embedded immediately
asha = add_person("Asha", consent=True, with_photo=True)
assert db.count_embeddings(asha) == 1, "profile photo should auto-embed on add"

# --- 2. Upload enrolment photos -> count grows by the uploads
resp = client.post(
    f"/people/{asha}/photos",
    data={"photos": [photo_tuple("a.png"), photo_tuple("b.png")]},
    content_type="multipart/form-data",
)
assert resp.status_code == 302, resp.status_code
assert db.count_embeddings(asha) == 3, db.count_embeddings(asha)

# --- 3. Camera capture -> background worker embeds it
resp = client.post(
    f"/people/{asha}/photos/capture",
    data={"photo": photo_tuple("capture.png")},
    content_type="multipart/form-data",
)
payload = resp.get_json()
assert payload and payload["ok"], payload
assert payload["recognition"]["state"] in ("pending", "running", "ready"), payload
wait_for_embeddings(asha, 4)
status = client.get(f"/people/{asha}/recognition").get_json()
assert status["ok"] and status["state"] == "ready" and status["embeddings_count"] == 4, status

# --- 4. People page advertises readiness; Life Card shows the status panel
html = client.get("/people").get_data(as_text=True)
assert "Ready to recognise" in html
html = client.get(f"/people/{asha}/life-card").get_data(as_text=True)
assert "data-recognition-status" in html and "Ready to recognise" in html

# --- 5. Revoking consent removes embeddings; re-granting restores them
resp = client.post(
    f"/people/{asha}/consent",
    data={"consent_status": "pending", "consent_recorded_by": "Tester"},
)
assert resp.status_code == 302
assert db.count_embeddings(asha) == 0, "revoked consent must clear embeddings"

resp = client.post(
    f"/people/{asha}/consent",
    data={
        "consent_status": "granted",
        "consent_recorded_by": "Tester",
        "caregiver_consent": "on",
        "photo_consent": "on",
    },
)
assert resp.status_code == 302
assert db.count_embeddings(asha) == 4, db.count_embeddings(asha)

# --- 6. Deleting an enrolment photo syncs the model (3 left)
first_photo = db.list_enrolment_photos(asha)[0]
resp = client.post(f"/people/{asha}/photos/{first_photo['id']}/delete")
assert resp.status_code == 302
assert db.count_embeddings(asha) == 3, db.count_embeddings(asha)

# --- 7. Added without consent -> not embedded until consent is granted
bikram = add_person("Bikram", consent=False, with_photo=True)
assert db.count_embeddings(bikram) == 0
resp = client.post(
    f"/people/{bikram}/consent",
    data={
        "consent_status": "granted",
        "consent_recorded_by": "Tester",
        "caregiver_consent": "on",
        "photo_consent": "on",
    },
)
assert resp.status_code == 302
assert db.count_embeddings(bikram) == 1, "granting consent should enrol existing photo"

# --- 8. Deleting a person removes their embeddings too
resp = client.post(f"/people/{bikram}/delete")
assert resp.status_code == 302
assert db.get_person(bikram) is None
assert db.count_embeddings(bikram) == 0

print("All dashboard auto-embed tests passed.")
