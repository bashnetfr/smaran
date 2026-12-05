"""Offline tests for dashboard_bridge auto-enrolment (no model needed).

Uses a fake InsightFace app against a temp dashboard DB:
- usable photos embed; no-face / ambiguous multi-face / blurry photos are
  skipped with reasons. Duplicate detections of one face de-duplicate,
  and a clearly dominant main face (with bystanders behind) embeds
- the profile photo (pfp) is a source, but not double-counted when it is
  also a starred enrolment photo
- re-running syncs: embeddings of removed photos disappear
- consent is enforced: non-granted people get no embeddings (existing
  ones are removed), and neither do people with no usable photos

Run with the face venv:
    face-recognition/.venv/bin/python face-recognition/tests/test_dashboard_bridge.py
"""
import os
import sys
import tempfile
from pathlib import Path

FACE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = FACE_DIR.parent
os.environ["DASHBOARD_DATA_DIR"] = tempfile.mkdtemp(prefix="smaran-bridge-")
os.environ["MEMCUE_DATA"] = tempfile.mkdtemp(prefix="smaran-face-")
sys.path.insert(0, str(FACE_DIR))
sys.path.insert(0, str(REPO_DIR / "dashboard"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import common  # noqa: E402
import dashboard_bridge as bridge  # noqa: E402
import database as dashdb  # noqa: E402

rng = np.random.default_rng(7)
CFG = common.load_config()


class FakeFace:
    def __init__(self, bbox=(10, 10, 110, 110)):
        self.bbox = np.array(bbox, dtype=float)
        self.det_score = 0.99
        self.normed_embedding = common.unit(rng.normal(size=512))


class FakeApp:
    """Face behaviour keyed off image brightness + a corner marker.

    Marker = brightness of the 8x8 top-left patch, set by make_image:
      ~255 duplicate detections of one face (overlapping boxes)
        ~0 a dominant main face with a small bystander face
      ~128 two similar-sized faces (ambiguous — must be rejected)
    """

    def get(self, frame):
        mean = float(frame.mean())
        if mean < 5:
            return []
        if mean < 60:
            marker = float(frame[:8, :8].mean())
            if marker > 200:
                return [FakeFace(), FakeFace(bbox=(15, 15, 115, 115))]
            if marker < 60:
                return [FakeFace(), FakeFace(bbox=(118, 10, 138, 30))]
            return [
                FakeFace(bbox=(2, 40, 62, 120)),
                FakeFace(bbox=(78, 40, 138, 120)),
            ]
        return [FakeFace()]


def make_image(kind: str) -> np.ndarray:
    if kind == "good":
        return rng.integers(90, 200, size=(140, 140, 3), dtype=np.uint8)
    if kind == "noface":
        return np.zeros((140, 140, 3), dtype=np.uint8)
    if kind == "twoface":  # duplicate detections of the same face
        img = rng.integers(20, 80, size=(140, 140, 3), dtype=np.uint8)
        img[:8, :8] = 255
        return img
    if kind == "bystander":  # dominant main face + small background face
        img = rng.integers(20, 80, size=(140, 140, 3), dtype=np.uint8)
        img[:8, :8] = 0
        return img
    if kind == "ambiguous":  # two similar-sized faces
        img = rng.integers(20, 80, size=(140, 140, 3), dtype=np.uint8)
        img[:8, :8] = 128
        return img
    if kind == "blurry":
        return np.full((140, 140, 3), 140, dtype=np.uint8)
    raise ValueError(kind)


def write_photo(relative: str, kind: str) -> None:
    path = dashdb.DATA_DIR / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    assert cv2.imwrite(str(path), make_image(kind)), relative


def make_person(name: str, *, granted: bool = True, photo_path=None) -> int:
    return dashdb.create_person(
        {
            "preferred_name": name,
            "full_name": None,
            "relationship": "family",
            "memory_cue": "",
            "last_visit_note": None,
            "cue_level": 2,
            "voice_enabled": False,
            "voice_path": None,
            "language": "English",
            "cooldown_override": None,
            "consent_status": "granted" if granted else "pending",
            "consent_recorded_by": "Tester",
            "caregiver_consent": granted,
            "photo_consent": granted,
            "photo_path": photo_path,
            "active": True,
        }
    )


dashdb.init_db()
app = FakeApp()

# --- A: granted, mixed-quality enrolment photos + distinct profile photo
# "good" embeds; "noface" skips; "twoface" (duplicate detections) embeds;
# "bystander" (dominant main face + small background face) embeds the main
# face; "ambiguous" (two similar faces) skips; profile photo embeds.
asha_pfp = "Asha/pfp/profile.png"
asha = make_person("Asha", photo_path=asha_pfp)
write_photo(asha_pfp, "good")
for i, kind in enumerate(["good", "noface", "twoface", "bystander", "ambiguous"]):
    rel = f"Asha/photos/p{i}.png"
    write_photo(rel, kind)
    dashdb.add_enrolment_photo(asha, rel)

person = dashdb.get_person(asha)
assert len(bridge.person_photo_sources(person, dashdb)) == 6
result = bridge.embed_person(app, CFG, person)
assert result["status"] == "embedded" and result["stored"] == 4, result
assert result["photos"] == 6 and len(result["skipped"]) == 2, result
reasons = " ".join(s["reason"] for s in result["skipped"])
assert "no face found" in reasons and "no single main face" in reasons, reasons
assert dashdb.count_embeddings(asha) == 4

# --- B: sync on re-run — removing a photo removes its embedding
rows = dashdb.list_enrolment_photos(asha)
good_row = rows[0]
dashdb.delete_enrolment_photo(good_row["id"])
result = bridge.embed_person(app, CFG, dashdb.get_person(asha))
assert result["stored"] == 3 and dashdb.count_embeddings(asha) == 3, result

# --- C: starred profile photo is not double-counted
rel = "Bikram/photos/star.png"
write_photo(rel, "good")
bikram = make_person("Bikram", photo_path=rel)
dashdb.add_enrolment_photo(bikram, rel)
result = bridge.embed_person(app, CFG, dashdb.get_person(bikram))
assert result["photos"] == 1 and result["stored"] == 1, result

# --- D: all photos unusable -> no usable faces, embeddings cleared
crel = "Chitra/photos/blur.png"
write_photo(crel, "blurry")
chitra = make_person("Chitra")
dashdb.add_enrolment_photo(chitra, crel)
dashdb.add_embeddings(chitra, [b"x" * 2048], common.MODEL_NAME)
result = bridge.embed_person(app, CFG, dashdb.get_person(chitra))
assert result["status"] == "no_usable_faces" and result["stored"] == 0, result
assert "blurry" in result["skipped"][0]["reason"], result
assert dashdb.count_embeddings(chitra) == 0

# --- E: consent not granted -> no enrolment, existing embeddings removed
erel = "Dev/photos/good.png"
write_photo(erel, "good")
dev = make_person("Dev", granted=False)
dashdb.add_enrolment_photo(dev, erel)
dashdb.add_embeddings(dev, [b"x" * 2048], common.MODEL_NAME)
result = bridge.embed_person(app, CFG, dashdb.get_person(dev))
assert result["status"] == "consent_required" and result["removed"] == 1, result
assert dashdb.count_embeddings(dev) == 0

# --- F: granted but no photos at all -> no_photos, stale embeddings cleared
esha = make_person("Esha")
dashdb.add_embeddings(esha, [b"x" * 2048], common.MODEL_NAME)
result = bridge.embed_person(app, CFG, dashdb.get_person(esha))
assert result["status"] == "no_photos" and result["removed"] == 1, result
assert dashdb.count_embeddings(esha) == 0

print("All dashboard bridge tests passed.")
