"""Feed dashboard enrolment photos into face recognition.

Reads every enrolment photo recorded by the caregiver dashboard
(``data/<person>/photos/`` in the shared root ``data/`` folder, plus the
profile photo in ``data/<person>/pfp/`` when it is a different file), runs
the InsightFace model through the same quality gate as the live engine, and
stores the resulting embeddings in the dashboard database (``embeddings``
table, model ``buffalo_m``).

The dashboard runs this automatically (via ``dashboard/face_embedding.py``)
whenever photos are added/removed or consent is granted, so caregivers never
need to invoke it by hand. It remains available for manual re-enrolment /
backfill of pre-existing people:

    # from the repo root
    .venv/bin/python face-recognition/dashboard_bridge.py
    .venv/bin/python face-recognition/dashboard_bridge.py --person-id 42
    .venv/bin/python face-recognition/dashboard_bridge.py --person-id 42 --json

Semantics per person are a *sync* of the current photos: embeddings are
replaced with fresh ones from the usable photos, so deleting a photo also
deletes its embedding. Consent is enforced — a person whose consent is not
"granted" gets no embeddings (any existing ones are removed).

Also importable: ``load_dashboard_gallery()`` returns
{dashboard_person_id: (n, 512) array} for the live engine (run.py
--dashboard), and ``embed_person()`` enrols one dashboard person dict.
"""
import argparse
import json
import os
import sys
from pathlib import Path

FACE_DIR = Path(__file__).resolve().parent
REPO_ROOT = FACE_DIR.parent if FACE_DIR.name == "face-recognition" else FACE_DIR
DASHBOARD_DIR = REPO_ROOT / "dashboard"

sys.path.insert(0, str(FACE_DIR))
sys.path.insert(0, str(DASHBOARD_DIR))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import common  # noqa: E402


def _dashdb():
    """Import the dashboard database layer (honours $DASHBOARD_DATA_DIR)."""
    if "database" not in sys.modules:
        import database as dashdb

        return dashdb
    return sys.modules["database"]


def _iou(a: list[float], b: list[float]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _main_face(faces, frame_shape):
    """The one face to enrol from a photo, or None if there isn't one.

    Real enrolment photos often contain bystanders in the background, so
    instead of demanding exactly one detected face:
    - overlapping detections of the same face are de-duplicated (IoU > .5)
    - if several distinct faces remain, the largest/central one (the same
      choice the live recogniser makes) is accepted only when it clearly
      dominates — at least 4x the area of the next face. Ambiguous photos
      are rejected rather than risking enrolment of the wrong person.
    """
    ordered = sorted(faces, key=lambda f: -float(f.det_score))
    unique = []
    for face in ordered:
        box = [float(v) for v in face.bbox]
        if any(_iou(box, [float(v) for v in kept.bbox]) > 0.5 for kept in unique):
            continue
        unique.append(face)
    if len(unique) == 1:
        return unique[0]
    candidate = common.pick_face(unique, frame_shape)
    if candidate is None:
        return None

    def area(face) -> float:
        x1, y1, x2, y2 = [float(v) for v in face.bbox]
        return max(0.0, x2 - x1) * max(0.0, y2 - y1)

    areas = sorted((area(f) for f in unique), reverse=True)
    if area(candidate) >= areas[0] and area(candidate) >= 4 * areas[1]:
        return candidate
    return None


def embed_photo(app, path: Path, cfg: dict) -> tuple[bytes | None, str]:
    """Embed one photo, or explain why it can't be used for enrolment."""
    frame = cv2.imread(str(path))
    if frame is None:
        return None, "unreadable image"
    faces = app.get(frame)
    if not faces:
        return None, "no face found"
    face = _main_face(faces, frame.shape)
    if face is None:
        return (
            None,
            f"{len(faces)} faces found — no single main face "
            "(subject closer to camera, others out of frame)",
        )
    ok, reason = common.quality_check(face, frame, cfg)
    if not ok:
        return None, reason
    embedding = common.unit(face.normed_embedding).astype(np.float32).tobytes()
    return embedding, "ok"


def person_photo_sources(person, dashdb) -> list[str]:
    """Data-relative image paths to embed for a person.

    Every enrolment photo, plus the profile photo when it is a different
    file (a starred enrolment photo *is* the profile photo and must only
    be embedded once).
    """
    sources: list[str] = []
    seen: set[str] = set()

    def _add(relative: str | None) -> None:
        if not relative:
            return
        key = relative
        try:
            key = str((dashdb.DATA_DIR / relative).resolve())
        except OSError:
            pass
        if key in seen:
            return
        seen.add(key)
        sources.append(relative)

    for row in dashdb.list_enrolment_photos(person["id"]):
        _add(row["filename"])
    if "photo_path" in person.keys():
        _add(person["photo_path"])
    return sources


def embed_person(app, cfg: dict, person, dashdb=None) -> dict:
    """Sync one person's embeddings with their current usable photos.

    Returns a JSON-serialisable result dict:
    {person_id, name, status, stored, photos, removed, skipped}
    where status is "embedded" | "no_usable_faces" | "no_photos" |
    "consent_required" and skipped is [{file, reason}, ...].
    """
    dashdb = dashdb or _dashdb()
    person_id = int(person["id"])
    name = person["preferred_name"]
    before = dashdb.count_embeddings(person_id, common.MODEL_NAME)

    # Consent first: no consent, no biometric enrolment.
    if person["consent_status"] != "granted":
        if before:
            dashdb.delete_embeddings(person_id, common.MODEL_NAME)
        return {
            "person_id": person_id,
            "name": name,
            "status": "consent_required",
            "stored": 0,
            "photos": 0,
            "removed": before,
            "skipped": [],
        }

    sources = person_photo_sources(person, dashdb)
    embeddings: list[bytes] = []
    skipped: list[dict] = []
    for relative in sources:
        path = dashdb.DATA_DIR / relative
        try:
            embedding, reason = embed_photo(app, path, cfg)
        except Exception as error:  # one bad photo must not sink the batch
            embedding, reason = None, f"could not be processed ({error})"
        if embedding is None:
            skipped.append({"file": relative, "reason": reason})
        else:
            embeddings.append(embedding)

    # Sync semantics: replace whatever was stored with the fresh set
    # (which may be empty), so removed photos lose their embeddings too.
    # Single transaction: the live recogniser must never see an empty gap.
    dashdb.replace_embeddings(person_id, embeddings, common.MODEL_NAME)
    if embeddings:
        status = "embedded"
    elif sources:
        status = "no_usable_faces"
    else:
        status = "no_photos"
    return {
        "person_id": person_id,
        "name": name,
        "status": status,
        "stored": len(embeddings),
        "photos": len(sources),
        "removed": 0 if embeddings else before,
        "skipped": skipped,
    }


def describe_result(result: dict) -> list[str]:
    """Human-readable lines for one embed_person() result."""
    name = result["name"]
    if result["status"] == "embedded":
        lines = [
            f"{name}: stored {result['stored']} embedding(s) "
            f"from {result['photos']} photo(s) (model {common.MODEL_NAME})"
        ]
    elif result["status"] == "consent_required":
        lines = [
            f"{name}: skipped — consent is not granted "
            "(tick both consent boxes in the dashboard to enrol)"
        ]
        if result.get("removed"):
            lines.append(f"  removed {result['removed']} existing embedding(s)")
    elif result["status"] == "no_usable_faces":
        lines = [
            f"{name}: no usable faces in {result['photos']} photo(s); "
            "embeddings cleared"
        ]
        if result.get("removed"):
            lines.append(f"  removed {result['removed']} existing embedding(s)")
    else:  # no_photos
        lines = [f"{name}: no enrolment or profile photos yet"]
        if result.get("removed"):
            lines.append(f"  removed {result['removed']} existing embedding(s)")
    lines += [f"  skipped {s['file']}: {s['reason']}" for s in result.get("skipped", [])]
    return lines


def load_dashboard_gallery(model_name: str = common.MODEL_NAME) -> dict:
    """{dashboard_person_id: (n, 512) array} from the dashboard database."""
    dashdb = _dashdb()
    grouped: dict[int, list[np.ndarray]] = {}
    for row in dashdb.list_embeddings(model_name=model_name):
        grouped.setdefault(row["person_id"], []).append(
            np.frombuffer(row["embedding"], dtype=np.float32)
        )
    return {pid: np.stack(values) for pid, values in grouped.items() if values}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate face embeddings from dashboard enrolment photos."
    )
    parser.add_argument(
        "--data-dir",
        help="Shared data directory (default: <repo>/data, or $DASHBOARD_DATA_DIR)",
    )
    parser.add_argument(
        "--person-id",
        type=int,
        action="append",
        default=[],
        help="Only enrol this dashboard person id (repeatable)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print one JSON summary object instead of human-readable lines",
    )
    args = parser.parse_args(argv)
    if args.data_dir:
        os.environ["DASHBOARD_DATA_DIR"] = args.data_dir

    def emit(payload: dict, lines: list[str]) -> None:
        if args.json:
            print(json.dumps(payload))
        else:
            for line in lines:
                print(line)

    dashdb = _dashdb()
    dashdb.init_db()
    people = dashdb.list_people()
    if args.person_id:
        wanted = set(args.person_id)
        people = [p for p in people if p["id"] in wanted]
    if not people:
        message = "No dashboard people found. Add a person in the dashboard first."
        emit({"results": [], "error": message, "gallery": {}}, [message])
        return 1

    cfg = common.load_config()
    try:
        app = common.load_face_app()
    except Exception as error:  # missing insightface/onnxruntime or model
        message = f"Could not load the face model ({error})."
        emit(
            {"results": [], "error": message, "hint": "install face-recognition/requirements.txt", "gallery": {}},
            [
                message,
                "Install the engine dependencies first:",
                "  .venv/bin/pip install -r face-recognition/requirements.txt",
            ],
        )
        return 2
    if not args.json:
        print(f"Model '{common.MODEL_NAME}' ready. Dashboard DB: {dashdb.DB_PATH}")

    results = [embed_person(app, cfg, person, dashdb) for person in people]
    total_photos = sum(r["photos"] for r in results)
    total_stored = sum(r["stored"] for r in results)

    gallery = load_dashboard_gallery()
    summary = {str(pid): list(arr.shape) for pid, arr in sorted(gallery.items())}
    lines: list[str] = []
    for result in results:
        lines += describe_result(result)
    if total_photos == 0 and all(r["status"] != "consent_required" for r in results):
        lines.append(
            "No enrolment photos found. Capture or upload photos in the dashboard first."
        )
    lines.append(f"Gallery: {summary}")
    lines.append(f"Done: {total_stored} new embedding(s) from {total_photos} photo(s).")
    emit({"results": results, "gallery": summary, "error": None}, lines)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
