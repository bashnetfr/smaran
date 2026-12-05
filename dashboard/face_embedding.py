"""Automatic face-model enrolment for the caregiver dashboard.

The dashboard process itself never imports InsightFace/OpenCV for
recognition. Instead, whenever enrolment photos change (or consent is
granted), it runs ``face-recognition/dashboard_bridge.py`` as a subprocess
with the Python that has the face-recognition dependencies installed.
That keeps the dashboard usable on its own (embedding failures degrade to
a clear message) and lets the two existing virtualenvs keep working.

Usage from dashboard routes:
- ``embed_now(person_id)`` — synchronous, for form posts (upload, consent,
  profile-photo changes, photo deletion), so the flash message can report
  the real result.
- ``request_embedding(person_id)`` — queued on a coalescing background
  worker, for the camera-capture endpoint, so capturing a burst of photos
  triggers one bridge run instead of one per photo.
- ``queue_missing_embeddings()`` — at startup, enrols anyone who already
  has photos + consent but no embeddings (backfill for people added
  before this automation existed).

Consent gate: embeddings are only created while ``consent_status`` is
``granted``. Revoking consent deletes the person's embeddings.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import database as db

_HERE = Path(__file__).resolve().parent
BASE_DIR = _HERE.parent if _HERE.name == "dashboard" else _HERE
FACE_DIR = BASE_DIR / "face-recognition"
BRIDGE_PATH = FACE_DIR / "dashboard_bridge.py"
MODEL_NAME = "buffalo_m"

_WORKER_DEBOUNCE_SEC = 0.8
_BRIDGE_TIMEOUT_SEC = int(os.environ.get("SMARAN_EMBED_TIMEOUT", "300"))


def _venv_python(base: Path) -> Path:
    return base / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _python_candidates() -> list[Path]:
    seen: list[Path] = []
    for candidate in (
        Path(os.environ["SMARAN_FACE_PYTHON"]) if os.environ.get("SMARAN_FACE_PYTHON") else None,
        _venv_python(FACE_DIR),
        _venv_python(BASE_DIR),
        Path(sys.executable),
    ):
        if candidate is not None and candidate not in seen:
            seen.append(candidate)
    return seen


_probe_cache: dict[str, bool] = {}
_probe_lock = threading.Lock()


def _probe_python(path: Path) -> bool:
    """True if this interpreter imports the face stack (result cached)."""
    key = str(path)
    with _probe_lock:
        if key in _probe_cache:
            return _probe_cache[key]
    ok = False
    if path.exists():
        try:
            result = subprocess.run(
                [str(path), "-c", "import cv2, insightface, onnxruntime, numpy"],
                capture_output=True,
                text=True,
                timeout=60,
            )
            ok = result.returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
    with _probe_lock:
        _probe_cache[key] = ok
    return ok


def resolve_python() -> Path | None:
    """Interpreter for the bridge: the face venv if present, else ours."""
    for candidate in _python_candidates():
        if _probe_python(candidate):
            return candidate
    return None


INSTALL_HINT = (
    "Face model not installed. Run "
    "`pip install -r face-recognition/requirements.txt` (or "
    "`pip install -r dashboard/requirements.txt` if it includes the "
    "face stack), then re-save a photo."
)


@dataclass
class BridgeResult:
    ok: bool
    returncode: int | None = None
    results: list[dict] = field(default_factory=list)
    error: str | None = None
    stdout: str = ""
    stderr: str = ""


def _parse_bridge_json(stdout: str) -> dict | None:
    text = stdout.strip()
    if not text:
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                data = json.loads(text[start : end + 1])
                return data if isinstance(data, dict) else None
            except json.JSONDecodeError:
                return None
    return None


_run_lock = threading.Lock()


def run_bridge(person_ids: list[int] | None = None) -> BridgeResult:
    """Run dashboard_bridge.py (subprocess) and parse its --json summary."""
    with _run_lock:
        python = resolve_python()
        if python is None:
            return BridgeResult(
                ok=False,
                error=INSTALL_HINT,
            )
        if not BRIDGE_PATH.is_file():
            return BridgeResult(
                ok=False,
                error=f"Face-recognition bridge not found at {BRIDGE_PATH}.",
            )
        cmd = [str(python), str(BRIDGE_PATH), "--json"]
        for person_id in person_ids or []:
            cmd += ["--person-id", str(person_id)]
        env = dict(os.environ)
        env["DASHBOARD_DATA_DIR"] = str(db.DATA_DIR)
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(BASE_DIR),
                env=env,
                capture_output=True,
                text=True,
                timeout=_BRIDGE_TIMEOUT_SEC,
            )
        except subprocess.TimeoutExpired:
            return BridgeResult(
                ok=False,
                error="Face model took too long to analyse the photos and was stopped.",
            )
        except OSError as error:
            return BridgeResult(ok=False, error=f"Could not start the face model ({error}).")
        payload = _parse_bridge_json(proc.stdout)
        results = payload.get("results", []) if payload else []
        error = (payload.get("error") if payload else None) or (
            None if returncode_ok(proc.returncode, results)
            else (proc.stderr.strip().splitlines() or ["Face model failed."])[-1]
        )
        return BridgeResult(
            ok=proc.returncode == 0 and payload is not None,
            returncode=proc.returncode,
            results=results,
            error=error,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )


def returncode_ok(returncode: int | None, results: list[dict]) -> bool:
    # Bridge exits 0 on a completed run even when individual photos were
    # skipped; those per-person outcomes are in `results`.
    return returncode == 0 or bool(results)


# ---------------------------------------------------------------------------
# Status tracking (in-memory; the embeddings table is the durable truth)
# ---------------------------------------------------------------------------

_status_lock = threading.Lock()
_status: dict[int, dict] = {}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _set_status(person_id: int, **values) -> dict:
    with _status_lock:
        current = dict(_status.get(person_id, {}))
        current.update(values)
        current["person_id"] = person_id
        current["updated_at"] = _now_iso()
        _status[person_id] = current
        return dict(current)


def _get_status(person_id: int) -> dict:
    with _status_lock:
        return dict(_status.get(person_id, {}))


def has_embedding_source(person) -> bool:
    """True when the person has anything the bridge could embed."""
    if person is None:
        return False
    if "photo_path" in person.keys() and person["photo_path"]:
        return True
    return bool(db.list_enrolment_photos(person["id"]))


def message_for_state(state: str, *, count: int = 0, skipped: list | None = None) -> str:
    skipped = skipped or []
    if state in ("pending", "running"):
        return "Face model: analysing photos…"
    if state == "ready":
        message = f"Ready to recognise — {count} face embedding(s) stored."
        if skipped:
            first = skipped[0]
            message += (
                f" {len(skipped)} photo(s) could not be used "
                f"(e.g. {first.get('file', 'photo')}: {first.get('reason', 'skipped')})."
            )
        return message
    if state == "consent_required":
        return (
            "Face recognition waiting for consent — tick both consent boxes "
            "and photos will be added to the face model automatically."
        )
    if state == "no_photos":
        return "No photos yet — add enrolment photos to enable face recognition."
    if state == "no_usable_faces":
        message = "Photos saved, but none could be used by the face model yet."
        if skipped:
            # Name the dominant rejection reason so the caregiver knows
            # what to fix (e.g. bystanders, blur, no face in frame).
            counts: dict[str, int] = {}
            for entry in skipped:
                reason = entry.get("reason", "skipped")
                counts[reason] = counts.get(reason, 0) + 1
            reason, n = max(counts.items(), key=lambda kv: kv[1])
            message += f" Main reason: {reason} ({n} photo(s))."
        message += (
            " Try clear, well-lit photos with the person centred, "
            "looking at the camera, and closer than anyone else."
        )
        return message
    if state == "cleared":
        return "Face-model embeddings removed."
    if state == "failed":
        return "Face model could not be updated — see dashboard README setup."
    # not_enrolled: granted, has photos, zero embeddings, no attempt yet
    return (
        "Photos are saved but this person is not in the face model yet — "
        "re-save a photo or consent and embeddings will be created automatically."
    )


def status_for(person_id: int) -> dict:
    """Full recognition status for one person (UI + /recognition endpoint)."""
    person = db.get_person(person_id)
    if person is None:
        return {"person_id": person_id, "state": "missing", "message": "Person not found."}
    count = db.count_embeddings(person_id, MODEL_NAME)
    photos = len(db.list_enrolment_photos(person_id))
    last = _get_status(person_id)
    last_state = last.get("state")
    skipped = last.get("skipped") or []

    if last_state in ("pending", "running"):
        state = last_state
    elif person["consent_status"] != "granted":
        state = "consent_required"
    elif count > 0:
        state = "ready"
    elif last_state == "no_usable_faces":
        state = "no_usable_faces"
    elif last_state == "failed":
        state = "failed"
    elif photos == 0 and not person["photo_path"]:
        state = "no_photos"
    elif last_state == "cleared":
        state = "cleared" if photos == 0 else "not_enrolled"
    else:
        state = "not_enrolled"

    if state == "failed" and last.get("message"):
        message = last["message"]
    elif state == "ready" and not person["active"]:
        message = (
            f"{count} face embedding(s) stored — resume this person "
            "to be recognised."
        )
    else:
        message = message_for_state(
            state,
            count=count,
            skipped=skipped if state in ("ready", "no_usable_faces") else None,
        )
    return {
        "person_id": person_id,
        "state": state,
        "message": message,
        "embeddings_count": count,
        "photos_count": photos,
        "has_profile_photo": bool(person["photo_path"]),
        "consent_status": person["consent_status"],
        "active": bool(person["active"]),
        "stored": last.get("stored"),
        "skipped": skipped,
        "updated_at": last.get("updated_at"),
    }


def _apply_results(bridge_result: BridgeResult, person_ids: list[int]) -> None:
    by_id = {}
    for result in bridge_result.results or []:
        try:
            by_id[int(result["person_id"])] = result
        except (KeyError, TypeError, ValueError):
            continue
    for person_id in person_ids:
        result = by_id.get(person_id)
        if result is None:
            _set_status(
                person_id,
                state="failed",
                message=bridge_result.error or "Face model could not be updated.",
                stored=0,
                skipped=[],
            )
            continue
        status = result.get("status")
        if status == "embedded":
            state = "ready"
        elif status in ("no_usable_faces", "no_photos", "consent_required"):
            state = status
        else:
            state = "failed"
        _set_status(
            person_id,
            state=state,
            message=bridge_result.error if state == "failed" and bridge_result.error else None,
            stored=result.get("stored", 0),
            skipped=result.get("skipped", []),
        )


def embed_now(person_id: int) -> dict:
    """Synchronously (re)embed one person. Returns status_for()."""
    person = db.get_person(person_id)
    if person is None:
        return {"person_id": person_id, "state": "missing", "message": "Person not found."}
    if person["consent_status"] != "granted":
        if db.count_embeddings(person_id, MODEL_NAME):
            db.delete_embeddings(person_id, MODEL_NAME)
        _set_status(person_id, state="consent_required", stored=0, skipped=[])
        return status_for(person_id)
    _set_status(person_id, state="running", skipped=_get_status(person_id).get("skipped", []))
    bridge_result = run_bridge([person_id])
    _apply_results(bridge_result, [person_id])
    return status_for(person_id)


def clear_embeddings(person_id: int, message: str | None = None) -> dict:
    """Remove a person's embeddings (consent revoked/withdrawn)."""
    db.delete_embeddings(person_id, MODEL_NAME)
    _set_status(
        person_id,
        state="consent_required",
        message=message,
        stored=0,
        skipped=[],
    )
    return status_for(person_id)


def forget_person(person_id: int) -> None:
    with _status_lock:
        _status.pop(person_id, None)


def clear_all_statuses() -> None:
    with _status_lock:
        _status.clear()


# ---------------------------------------------------------------------------
# Background worker for camera captures (coalesces bursts into one bridge run)
# ---------------------------------------------------------------------------

_queue: queue.Queue[int] = queue.Queue()
_queued_ids: set[int] = set()
_queued_lock = threading.Lock()
_worker_started = False


def _ensure_worker() -> None:
    global _worker_started
    with _queued_lock:
        if _worker_started:
            return
        _worker_started = True
    worker = threading.Thread(target=_worker_loop, name="face-embedding", daemon=True)
    worker.start()


def request_embedding(person_id: int) -> dict:
    """Queue a background (re)embed; coalesces with other pending requests."""
    person = db.get_person(person_id)
    if person is None:
        return {"person_id": person_id, "state": "missing", "message": "Person not found."}
    if person["consent_status"] != "granted":
        _set_status(person_id, state="consent_required", stored=0, skipped=[])
        return status_for(person_id)
    _set_status(person_id, state="pending", skipped=_get_status(person_id).get("skipped", []))
    with _queued_lock:
        if person_id not in _queued_ids:
            _queued_ids.add(person_id)
            _queue.put(person_id)
    _ensure_worker()
    return status_for(person_id)


def _worker_loop() -> None:
    while True:
        first = _queue.get()
        with _queued_lock:
            _queued_ids.discard(first)
        batch = {first}
        # Debounce: keep collecting while captures keep arriving.
        while True:
            try:
                item = _queue.get(timeout=_WORKER_DEBOUNCE_SEC)
            except queue.Empty:
                break
            with _queued_lock:
                _queued_ids.discard(item)
            batch.add(item)
        ids = sorted(batch)
        # Re-check consent at run time; drop anyone who lost it meanwhile.
        run_ids = []
        for person_id in ids:
            person = db.get_person(person_id)
            if person is None:
                forget_person(person_id)
            elif person["consent_status"] != "granted":
                clear_embeddings(person_id)
            else:
                run_ids.append(person_id)
                _set_status(person_id, state="running")
        if not run_ids:
            continue
        bridge_result = run_bridge(run_ids)
        _apply_results(bridge_result, run_ids)


def queue_missing_embeddings() -> list[int]:
    """Enqueue everyone with consent + photos but no embeddings (startup)."""
    queued = []
    for person in db.list_people():
        if person["consent_status"] != "granted":
            continue
        if db.count_embeddings(person["id"], MODEL_NAME):
            continue
        if not has_embedding_source(person):
            continue
        request_embedding(person["id"])
        queued.append(int(person["id"]))
    return queued
