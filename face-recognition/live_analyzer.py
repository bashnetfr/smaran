"""Live enrolment-quality check for the dashboard camera.

A long-lived worker process (spawned by ``dashboard/live_check.py`` with
the face-recognition venv Python) that loads the InsightFace model *once*
and then answers one JSON line per camera frame on stdin/stdout:

    in : {"id": 7, "image_b64": "<base64 JPEG>"}
    out: {"id": 7, "ok": true, "ready": true, "faces": [...], ...}

The first line written after the model loads is a handshake:
``{"ready": true, "model": "buffalo_m"}`` (or ``{"ready": false,
"error": ...}`` followed by exit if the model cannot load).

The verdict mirrors enrolment exactly: the main-face choice is
``dashboard_bridge._main_face`` (the largest/central face, accepted over
others only when it dominates by >= 4x area) and the quality numbers are
``common.quality_metrics`` — the same code the bridge's quality gate
uses. ``ready`` therefore means "this frame would be embedded". Unlike
the bridge (which reports one reason), the live check reports *every*
issue at once so the caregiver can fix framing while looking at the
camera: blur, darkness/overexposure, distance, cut-off faces and
ambiguous multi-person frames.

Frames are analysed in memory and discarded; no image is stored or
logged by this process, and the worker loads the detector only (no
recognition module), so live frames never produce an embedding at all.
stdout is reserved for the protocol:
library chatter is redirected to devnull before the model is imported,
and anything else unexpected on the pipe is ignored by the manager.

Run standalone for debugging (type JSON lines on stdin):

    .venv/bin/python face-recognition/live_analyzer.py
"""
from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

FACE_DIR = Path(__file__).resolve().parent
REPO_ROOT = FACE_DIR.parent if FACE_DIR.name == "face-recognition" else FACE_DIR
DASHBOARD_DIR = REPO_ROOT / "dashboard"
for _path in (str(FACE_DIR), str(DASHBOARD_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)


def _reserve_stdout() -> object:
    """Keep the real stdout as the protocol channel; send the rest to devnull."""
    proto = os.fdopen(os.dup(1), "w", buffering=1)
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    sys.stdout = os.fdopen(devnull, "w")
    return proto


# Caregiver-facing wording for every issue code, plus the short label drawn
# on the face box itself.
ISSUE_MESSAGES = {
    "no_face": (
        "No face detected",
        "No face detected — look at the camera and centre your face in the frame.",
    ),
    "multiple_faces": (
        "More than one person",
        "More than one person in frame — move closer so you fill the frame "
        "and others are out of shot.",
    ),
    "clipped": (
        "Cut off",
        "Your face is cut off at the edge — move fully into the frame.",
    ),
    "too_small": (
        "Too far away",
        "Face is too small — move closer to the camera.",
    ),
    "low_det_score": (
        "Face unclear",
        "Face isn't clear — look straight at the camera, both eyes visible.",
    ),
    "blurry": (
        "Blurry",
        "Photo would be blurry — hold still and pause for a moment.",
    ),
    "too_dark": (
        "Too dark",
        "Not enough light on the face — add more light or face a lamp.",
    ),
    "too_bright": (
        "Too bright",
        "Too much light on the face — reduce the light shining on it.",
    ),
}

# Blocker priority for the headline message (the checklist shows all of
# them; the banner shows the first). Framing problems first; lighting
# before blur because low light also crushes the sharpness metric, and
# adding light is usually the fix for both.
_BLOCKER_ORDER = [
    "no_face",
    "multiple_faces",
    "clipped",
    "too_small",
    "too_dark",
    "too_bright",
    "blurry",
    "low_det_score",
]


def _check(state: str, message: str) -> dict:
    return {"state": state, "message": message}


def _dedupe_faces(faces) -> list:
    """Overlapping detections of the same face removed (IoU > .5), best first."""
    import dashboard_bridge

    ordered = sorted(faces, key=lambda f: -float(f.det_score))
    unique = []
    for face in ordered:
        box = [float(v) for v in face.bbox]
        if any(dashboard_bridge._iou(box, [float(v) for v in kept.bbox]) > 0.5 for kept in unique):
            continue
        unique.append(face)
    return unique


def summarize_faces(faces, frame, cfg) -> dict:
    """Live verdict for one frame's detections (pure: no model needed).

    ``faces`` are InsightFace-like objects with ``bbox`` and ``det_score``;
    ``frame`` is the BGR image they were detected in. Returns the JSON
    payload the dashboard forwards to the browser.
    """
    import common
    import dashboard_bridge

    h, w = frame.shape[:2]
    unique = _dedupe_faces(faces)
    main = dashboard_bridge._main_face(faces, frame.shape) if faces else None

    face_rows = []
    main_metrics = None
    for face in unique:
        metrics = common.quality_metrics(face, frame, cfg)
        is_main = face is main
        if is_main:
            main_metrics = metrics
        codes = list(metrics["issues"])
        if metrics["clipped"]:
            codes = ["clipped"] + [c for c in codes if c != "clipped"]
        if is_main:
            label = "Ready" if (metrics["ok"] and not metrics["clipped"]) else (
                ISSUE_MESSAGES[codes[0]][0] if codes else "Face"
            )
        else:
            label = "Other face"
        face_rows.append(
            {
                "box": metrics["box"],
                "det_score": round(metrics["det_score"], 3),
                "is_main": is_main,
                "clipped": metrics["clipped"],
                "blur": round(metrics["blur"], 1),
                "brightness": round(metrics["brightness"], 1),
                "face_px": metrics["face_px"],
                "issues": codes,
                "label": label,
            }
        )

    blockers: list[str] = []
    if not unique:
        blockers.append("no_face")
    elif main is None:
        blockers.append("multiple_faces")
    if main_metrics is not None:
        if main_metrics["clipped"]:
            blockers.append("clipped")
        blockers.extend(main_metrics["issues"])
    # De-dupe, priority order.
    blockers = [code for code in _BLOCKER_ORDER if code in blockers]
    ready = main is not None and not blockers

    def main_issue(*codes):
        return any(code in blockers for code in codes)

    if not unique:
        checks = {
            "face": _check("fail", "No face — look at the camera"),
            "single_main": _check("unknown", "One main face"),
            "sharpness": _check("unknown", "Sharp — not blurry"),
            "distance": _check("unknown", "Face large enough, fully in frame"),
            "lighting": _check("unknown", "Enough light on the face"),
        }
    else:
        if main is None:
            single = _check(
                "fail",
                "Several people, none clearly main — move closer",
            )
        elif len(unique) == 1:
            single = _check("pass", "One face in frame")
        else:
            single = _check("pass", "Main face dominant — others in background")
        main_unknown = _check("unknown", "Waiting for one main face")
        checks = {
            "face": _check("pass", "Face detected"),
            "single_main": single,
            "sharpness": main_unknown if main is None else _check(
                "fail" if main_issue("blurry") else "pass",
                "Blurry — hold still" if main_issue("blurry") else "Sharp enough",
            ),
            "distance": main_unknown if main is None else _check(
                "fail" if main_issue("too_small", "clipped") else "pass",
                ISSUE_MESSAGES["too_small"][1] if main_issue("too_small")
                else ISSUE_MESSAGES["clipped"][1] if main_issue("clipped")
                else "Good distance",
            ),
            "lighting": main_unknown if main is None else _check(
                "fail" if main_issue("too_dark", "too_bright") else "pass",
                ISSUE_MESSAGES["too_dark"][1] if main_issue("too_dark")
                else ISSUE_MESSAGES["too_bright"][1] if main_issue("too_bright")
                else "Lighting good",
            ),
        }

    main_index = next(
        (i for i, row in enumerate(face_rows) if row["is_main"]), None
    )
    return {
        "width": w,
        "height": h,
        "face_count": len(unique),
        "faces": face_rows,
        "main_face_index": main_index,
        "ready": ready,
        "checks": checks,
        "issues": [
            {"code": code, "message": ISSUE_MESSAGES[code][1]} for code in blockers
        ],
    }


def analyze_frame(app, cfg, frame) -> dict:
    faces = app.get(frame)
    return summarize_faces(faces, frame, cfg)


def _decode_frame(image_b64: str):
    import cv2
    import numpy as np

    raw = base64.b64decode(image_b64, validate=False)
    if not raw:
        return None
    frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    return frame


def main() -> int:
    proto = _reserve_stdout()

    def emit(payload: dict) -> None:
        proto.write(json.dumps(payload, separators=(",", ":")) + "\n")
        proto.flush()

    # Imports that can print (insightface/onnxruntime) happen only after
    # stdout has been reserved for the protocol.
    import common

    cfg = common.load_config()
    try:
        # Detection only: the quality verdict needs boxes + scores, and
        # live frames should never compute a face embedding.
        app = common.load_face_app(allowed_modules=("detection",))
    except Exception as error:  # missing model/deps: report, then exit
        emit({"ready": False, "error": f"Could not load the face model ({error})."})
        return 1
    emit({"ready": True, "model": common.MODEL_NAME})

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        request_id = None
        try:
            request = json.loads(line)
            request_id = request.get("id")
            frame = _decode_frame(str(request.get("image_b64") or ""))
            if frame is None:
                emit({"id": request_id, "ok": False, "error": "unreadable frame"})
                continue
            result = analyze_frame(app, cfg, frame)
            emit({"id": request_id, "ok": True, **result})
        except Exception as error:  # one bad frame must not kill the worker
            emit({"id": request_id, "ok": False, "error": f"could not be checked ({error})"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
