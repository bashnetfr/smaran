"""Feed dashboard enrolment photos into face recognition.

Reads every enrolment photo recorded by the caregiver dashboard
(``data/<person>/photos/`` in the shared root ``data/`` folder), runs the
InsightFace model through the same quality gate as the live engine, and
stores the resulting embeddings in the dashboard database
(``embeddings`` table, model ``buffalo_m``). Re-running replaces a
person's embeddings with fresh ones from their current photos, so run
this again after adding photos in the dashboard.

    # from the repo root
    .venv/bin/python face-recognition/dashboard_bridge.py
    .venv/bin/python face-recognition/dashboard_bridge.py --person-id 42
    .venv/bin/python face-recognition/dashboard_bridge.py --data-dir ../data

Also importable: ``load_dashboard_gallery()`` returns
{dashboard_person_id: (n, 512) array} for the live engine (run.py
--dashboard).
"""
import argparse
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


def embed_photo(app, path: Path, cfg: dict) -> tuple[bytes | None, str]:
    """Embed one photo, or explain why it can't be used for enrolment."""
    frame = cv2.imread(str(path))
    if frame is None:
        return None, "unreadable image"
    faces = app.get(frame)
    if len(faces) != 1:
        return None, f"{len(faces)} face(s) found"
    ok, reason = common.quality_check(faces[0], frame, cfg)
    if not ok:
        return None, reason
    embedding = common.unit(faces[0].normed_embedding).astype(np.float32).tobytes()
    return embedding, "ok"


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
        "--person-id", type=int, help="Only enrol this dashboard person id"
    )
    args = parser.parse_args(argv)
    if args.data_dir:
        os.environ["DASHBOARD_DATA_DIR"] = args.data_dir

    dashdb = _dashdb()
    dashdb.init_db()
    people = dashdb.list_people()
    if args.person_id is not None:
        people = [p for p in people if p["id"] == args.person_id]
    if not people:
        print("No dashboard people found. Add a person in the dashboard first.")
        return 1

    cfg = common.load_config()
    try:
        app = common.load_face_app()
    except Exception as error:  # missing insightface/onnxruntime or model
        print(f"Could not load the face model ({error}).")
        print("Install the engine dependencies first:")
        print("  .venv/bin/pip install -r face-recognition/requirements.txt")
        return 2
    print(f"Model '{common.MODEL_NAME}' ready. Dashboard DB: {dashdb.DB_PATH}")

    total_photos = 0
    total_stored = 0
    for person in people:
        rows = dashdb.list_enrolment_photos(person["id"])
        total_photos += len(rows)
        embeddings: list[bytes] = []
        skipped: list[str] = []
        for row in rows:
            path = dashdb.DATA_DIR / row["filename"]
            embedding, reason = embed_photo(app, path, cfg)
            if embedding is None:
                skipped.append(f"{row['filename']}: {reason}")
            else:
                embeddings.append(embedding)
        if embeddings:
            dashdb.delete_embeddings(person["id"], common.MODEL_NAME)
            dashdb.add_embeddings(person["id"], embeddings, common.MODEL_NAME)
            total_stored += len(embeddings)
            print(
                f"{person['preferred_name']}: stored {len(embeddings)} embedding(s) "
                f"from {len(rows)} photo(s) (model {common.MODEL_NAME})"
            )
        else:
            print(
                f"{person['preferred_name']}: no usable faces in {len(rows)} photo(s); "
                "keeping any existing embeddings"
            )
        for line in skipped:
            print(f"  skipped {line}")

    if total_photos == 0:
        print("No enrolment photos found. Capture or upload photos in the dashboard first.")
        return 1

    gallery = load_dashboard_gallery()
    summary = {pid: tuple(arr.shape) for pid, arr in sorted(gallery.items())}
    print(f"Gallery: {summary}")
    print(f"Done: {total_stored} new embedding(s) from {total_photos} photo(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
