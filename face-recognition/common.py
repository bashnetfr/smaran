"""Shared config, database, matching rules and quality gate for Smaran."""
import json
import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("MEMCUE_DATA", ROOT / "data"))
DB_PATH = DATA_DIR / "memory_cues.db"
CONFIG_PATH = DATA_DIR / "config.json"

MODEL_NAME = "buffalo_m"
DET_SIZE = (320, 320)

# match_threshold is a PLACEHOLDER (cosine similarity). Run calibrate.py on your
# own test photos and use its recommendation instead of trusting this number.
DEFAULTS = {
    "match_threshold": 0.45,
    "uncertain_band": 0.10,    # best score within this band below threshold -> "uncertain"
    "margin": 0.08,            # best must beat 2nd-best person by this much
    "min_det_score": 0.60,
    "min_face_px": 60,
    "min_blur": 40.0,          # Laplacian variance on a 112x112 grayscale crop
    "confirm_frames": 4,       # recognised results needed for the same person
    "max_misses": 1,           # tolerated non-recognised results in a row
    "dwell_sec": 1.0,
    "cooldown_sec": 60.0,
    "recog_interval_sec": 0.25,
    "show_sec": 10.0,
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS people (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    relationship  TEXT DEFAULT '',
    memory_cue    TEXT DEFAULT '',
    cue_level     INTEGER NOT NULL DEFAULT 2 CHECK (cue_level BETWEEN 1 AND 3),
    voice_enabled INTEGER NOT NULL DEFAULT 1,
    active        INTEGER NOT NULL DEFAULT 1,
    consent_by    TEXT NOT NULL,
    consent_date  TEXT NOT NULL DEFAULT (date('now'))
);
CREATE TABLE IF NOT EXISTS embeddings (
    id         INTEGER PRIMARY KEY,
    person_id  INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    embedding  BLOB NOT NULL,
    model_name TEXT NOT NULL
);
"""


# ---------------------------------------------------------------- config / db
def load_config():
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        cfg.update(json.loads(CONFIG_PATH.read_text()))
    return cfg


def save_config_values(**values):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    current = json.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else {}
    current.update(values)
    CONFIG_PATH.write_text(json.dumps(current, indent=2))


def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def add_person(con, name, relationship, memory_cue, cue_level, consent_by):
    cur = con.execute(
        "INSERT INTO people (name, relationship, memory_cue, cue_level, consent_by)"
        " VALUES (?, ?, ?, ?, ?)",
        (name, relationship, memory_cue, cue_level, consent_by),
    )
    return cur.lastrowid


def add_embeddings(con, person_id, embeddings):
    con.executemany(
        "INSERT INTO embeddings (person_id, embedding, model_name) VALUES (?, ?, ?)",
        [(person_id, unit(e).astype(np.float32).tobytes(), MODEL_NAME) for e in embeddings],
    )


def delete_person(con, person_id):
    """Remove Life Card + embeddings, then VACUUM so the bytes leave the file."""
    con.execute("DELETE FROM people WHERE id = ?", (person_id,))
    con.commit()
    con.execute("VACUUM")


def load_people(con):
    return {r["id"]: dict(r) for r in con.execute("SELECT * FROM people")}


def load_gallery(con):
    """{person_id: (n, 512) array of unit vectors} for active people, current model only."""
    rows = con.execute(
        "SELECT e.person_id, e.embedding FROM embeddings e"
        " JOIN people p ON p.id = e.person_id"
        " WHERE p.active = 1 AND e.model_name = ?",
        (MODEL_NAME,),
    ).fetchall()
    grouped = {}
    for r in rows:
        grouped.setdefault(r["person_id"], []).append(np.frombuffer(r["embedding"], dtype=np.float32))
    return {pid: np.stack(v) for pid, v in grouped.items()}


# ------------------------------------------------------------------- matching
def unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


def score_all(embedding, gallery):
    """Cosine similarity per person (best of their enrolled samples), sorted high to low."""
    q = unit(embedding)
    scores = [(pid, float(np.max(m @ q))) for pid, m in gallery.items()]
    return sorted(scores, key=lambda kv: -kv[1])


@dataclass
class MatchResult:
    status: str            # "recognised" | "uncertain" | "unknown"
    person_id: int | None
    best: float
    second: float


def decide(best, second, thr, margin):
    return best >= thr and (best - second) >= margin


def match(embedding, gallery, cfg):
    ranked = score_all(embedding, gallery)
    if not ranked:
        return MatchResult("unknown", None, 0.0, 0.0)
    best_id, best = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else -1.0
    thr, margin = cfg["match_threshold"], cfg["margin"]
    if decide(best, second, thr, margin):
        return MatchResult("recognised", best_id, best, second)
    if best >= thr - cfg["uncertain_band"]:
        return MatchResult("uncertain", best_id, best, second)
    return MatchResult("unknown", None, best, second)


class Confirmer:
    """Multi-frame confirmation + dwell + cooldown. Feed it one result at a time."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.cand = None
        self.count = 0
        self.misses = 0
        self.since = 0.0
        self.last_announce = {}

    def _reset(self):
        self.cand, self.count, self.misses = None, 0, 0

    def update(self, result, now, paused=False):
        """Return a person_id to announce now, or None."""
        if result.get("status") != "recognised":
            self.misses += 1
            if self.misses > self.cfg["max_misses"]:
                self._reset()
            return None
        pid = result["person_id"]
        if pid != self.cand:               # a different identity never inherits progress
            self.cand, self.count, self.since = pid, 1, now
        else:
            self.count += 1
        self.misses = 0
        if paused:
            return None
        ready = self.count >= self.cfg["confirm_frames"] and now - self.since >= self.cfg["dwell_sec"]
        cooled = now - self.last_announce.get(pid, -1e9) >= self.cfg["cooldown_sec"]
        if ready and cooled:
            self.last_announce[pid] = now
            return pid
        return None


# --------------------------------------------------------- faces and quality
def pick_face(faces, frame_shape):
    """Choose one face: big and near the centre of the camera view (not true gaze)."""
    if not faces:
        return None
    h, w = frame_shape[:2]
    cx, cy, diag = w / 2, h / 2, float(np.hypot(w / 2, h / 2))

    def score(f):
        x1, y1, x2, y2 = f.bbox
        dist = np.hypot((x1 + x2) / 2 - cx, (y1 + y2) / 2 - cy) / diag
        return (x2 - x1) * (y2 - y1) * (1 - 0.7 * dist)

    return max(faces, key=score)


def quality_metrics(face, frame, cfg):
    """Measured quality of one detected face, against the cfg thresholds.

    Single source of truth for the enrolment gate: ``quality_check`` below
    (used by the dashboard bridge) and the live camera check
    (``live_analyzer``) both derive their verdicts from these numbers, so a
    frame shown green in the dashboard is a frame the bridge will accept.

    Returns a dict: box (clamped to the frame), raw_box, clipped (the raw
    box extended past a frame edge, so the face is cut off), face_px (the
    smaller of width/height), det_score, blur (Laplacian variance of the
    112x112 grayscale crop), brightness (mean of that crop), issues (every
    failing check, as codes in the same priority order quality_check has
    always used: too_small, low_det_score, blurry, too_dark/too_bright)
    and ok (no issues).
    """
    import cv2

    h, w = frame.shape[:2]
    raw_box = [float(v) for v in face.bbox]
    x1, y1, x2, y2 = [int(v) for v in face.bbox]
    x1, y1, x2, y2 = max(x1, 0), max(y1, 0), min(x2, w), min(y2, h)
    # Only a box that extends *past* the frame means part of the face is
    # cut off; a box ending exactly at the edge can still be a full face.
    clipped = raw_box[0] < 0 or raw_box[1] < 0 or raw_box[2] > w or raw_box[3] > h

    crop = frame[y1:y2, x1:x2]
    if crop.size and crop.shape[0] > 0 and crop.shape[1] > 0:
        gray = crop if crop.ndim == 2 else cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (112, 112))
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        brightness = float(gray.mean())
    else:
        blur, brightness = 0.0, 0.0

    face_px = min(max(x2 - x1, 0), max(y2 - y1, 0))
    det_score = float(face.det_score)
    issues = []
    if face_px < cfg["min_face_px"]:
        issues.append("too_small")
    if det_score < cfg["min_det_score"]:
        issues.append("low_det_score")
    if blur < cfg["min_blur"]:
        issues.append("blurry")
    if brightness < 40:
        issues.append("too_dark")
    elif brightness > 220:
        issues.append("too_bright")
    return {
        "box": [x1, y1, x2, y2],
        "raw_box": raw_box,
        "clipped": clipped,
        "face_px": face_px,
        "det_score": det_score,
        "blur": blur,
        "brightness": brightness,
        "issues": issues,
        "ok": not issues,
    }


# Legacy bridge wording for each issue code (kept stable: these strings are
# shown to caregivers as the reason a photo was skipped).
_QUALITY_REASONS = {
    "too_small": "too small / far",
    "low_det_score": "low detector score",
    "blurry": "blurry",
    "too_dark": "bad lighting",
    "too_bright": "bad lighting",
}


def quality_check(face, frame, cfg):
    """(ok, reason). Poor quality means 'uncertain', never a guess."""
    metrics = quality_metrics(face, frame, cfg)
    if metrics["ok"]:
        return True, "ok"
    return False, _QUALITY_REASONS[metrics["issues"][0]]


def _flatten_model_dir():
    """The buffalo_m zip has an extra top-level folder, so it extracts to
    models/buffalo_m/buffalo_m/*.onnx and InsightFace can't find the detector.
    Move the files up one level."""
    base = Path(os.path.expanduser("~/.insightface/models")) / MODEL_NAME
    nested = base / MODEL_NAME
    if not nested.is_dir():
        return False
    for f in nested.iterdir():
        f.replace(base / f.name)
    nested.rmdir()
    return True


def load_face_app(allowed_modules=("detection", "recognition")):
    from insightface.app import FaceAnalysis

    def build():
        return FaceAnalysis(
            name=MODEL_NAME,
            providers=["CPUExecutionProvider"],
            allowed_modules=list(allowed_modules),
        )

    try:
        app = build()
    except AssertionError:             # nested-folder quirk, see _flatten_model_dir
        if not _flatten_model_dir():
            raise
        app = build()
    app.prepare(ctx_id=-1, det_size=DET_SIZE)
    return app


# ------------------------------------------------------------------- reminders
def build_message(person):
    level = person["cue_level"]
    msg = f"This is {person['name']}"
    if level >= 2 and person.get("relationship"):
        msg += f", {person['relationship']}"
    msg += "."
    if level >= 3 and person.get("memory_cue"):
        msg += f" {person['memory_cue'].rstrip('.')}."
    return msg


def build_cue_lines(person):
    """Display lines for the on-screen cue: name / relationship / memory cue."""
    level = person["cue_level"]
    lines = [person["name"].strip()]
    if level >= 2 and person.get("relationship"):
        lines.append(person["relationship"].strip().rstrip("."))
    if level >= 3 and person.get("memory_cue"):
        lines.append(person["memory_cue"].strip().rstrip("."))
    return lines
