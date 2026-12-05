"""Live demo: webcam -> recognise -> Life Card cue. Silent when unsure.

Keys:  q = quit   p = pause / resume reminders (quiet mode)
"""
import argparse
import queue
import shutil
import subprocess
import threading
import time

import cv2

import common


class Speaker(threading.Thread):
    """Speech runs off the main loop so the camera never freezes."""

    def __init__(self, volume=80):
        super().__init__(daemon=True)
        self.q = queue.Queue()
        self.volume = volume          # espeak amplitude 0-200; kept below default on purpose

    def say(self, text):
        self.q.put(("say", text))

    def play_clip(self, path):
        self.q.put(("clip", path))

    def run(self):
        espeak = shutil.which("espeak-ng") or shutil.which("espeak")
        engine = None
        if not espeak:
            try:
                import pyttsx3
                engine = pyttsx3.init()
                engine.setProperty("rate", 150)
                engine.setProperty("volume", 0.8)
            except Exception as e:
                print("No speech engine, visual cues only:", e)
        while True:
            kind, payload = self.q.get()
            try:
                if kind == "clip":
                    ffplay = shutil.which("ffplay")
                    mpg123 = shutil.which("mpg123")
                    if ffplay:
                        subprocess.run(
                            [ffplay, "-nodisp", "-autoexit", "-loglevel", "quiet",
                             "-volume", "70", payload],
                            check=False,
                        )
                    elif mpg123:
                        subprocess.run([mpg123, "-q", payload], check=False)
                    else:
                        print("No audio player found to play greeting clip:", payload)
                elif espeak:
                    subprocess.run([espeak, "-s", "150", "-a", str(self.volume), payload], check=False)
                elif engine:
                    engine.say(payload)
                    engine.runAndWait()
            except Exception as e:
                print("speech failed:", e)


class Recognizer(threading.Thread):
    """Always works on the newest frame; the display loop never waits for it."""

    def __init__(self, app, gallery, cfg):
        super().__init__(daemon=True)
        self.app, self.gallery, self.cfg = app, gallery, cfg
        self.lock = threading.Lock()
        self.frame = None
        self.result = {"status": "none", "ts": 0}
        self.seq = 0
        self.last_ms = 0.0
        self.halt = threading.Event()

    def submit(self, frame):
        with self.lock:
            self.frame = frame

    def process(self, frame):
        faces = self.app.get(frame)
        face = common.pick_face(faces, frame.shape)
        if face is None:
            return {"status": "none"}
        bbox = face.bbox.astype(int).tolist()
        ok, reason = common.quality_check(face, frame, self.cfg)
        if not ok:
            return {"status": "uncertain", "bbox": bbox, "reason": reason}
        m = common.match(face.normed_embedding, self.gallery, self.cfg)
        return {"status": m.status, "person_id": m.person_id, "bbox": bbox,
                "best": m.best, "second": m.second}

    def run(self):
        while not self.halt.is_set():
            with self.lock:
                frame, self.frame = self.frame, None
            if frame is None:
                time.sleep(0.01)
                continue
            t0 = time.perf_counter()
            try:
                res = self.process(frame)
            except Exception as e:                 # on any failure: no identity, ever
                res = {"status": "error", "reason": str(e)}
            self.last_ms = (time.perf_counter() - t0) * 1000
            res["ts"] = time.time()
            self.result = res
            self.seq += 1
            wait = self.cfg["recog_interval_sec"] - (time.perf_counter() - t0)
            if wait > 0:
                time.sleep(wait)


_FONT = cv2.FONT_HERSHEY_SIMPLEX
_PANEL_BG = (47, 48, 23)       # BGR for #17302F (live-view dark teal)
_PANEL_BORDER = (107, 111, 31)  # BGR for #1F6F6B (primary teal)
_HIGHLIGHT = (197, 209, 79)    # BGR for #4FD1C5 (live-view highlight)
_WHITE = (255, 255, 255)
_MUTED = (201, 209, 197)
_AMBER = (120, 210, 255)


def _rounded_panel(frame, x1, y1, x2, y2, radius=12, alpha=0.85):
    """Translucent dark-teal rounded panel with a teal outline."""
    r = max(1, radius)
    overlay = frame.copy()
    cv2.rectangle(overlay, (x1 + r, y1), (x2 - r, y2), _PANEL_BG, -1)
    cv2.rectangle(overlay, (x1, y1 + r), (x2, y2 - r), _PANEL_BG, -1)
    for cx, cy in ((x1 + r, y1 + r), (x2 - r, y1 + r), (x1 + r, y2 - r), (x2 - r, y2 - r)):
        cv2.circle(overlay, (cx, cy), r, _PANEL_BG, -1)
    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
    for (cx, cy), start in (
        ((x1 + r, y1 + r), 180), ((x2 - r, y1 + r), 270),
        ((x2 - r, y2 - r), 0), ((x1 + r, y2 - r), 90),
    ):
        cv2.ellipse(frame, (cx, cy), (r, r), 0, start, start + 90, _PANEL_BORDER, 2, cv2.LINE_AA)
    cv2.line(frame, (x1 + r, y1), (x2 - r, y1), _PANEL_BORDER, 2, cv2.LINE_AA)
    cv2.line(frame, (x1 + r, y2), (x2 - r, y2), _PANEL_BORDER, 2, cv2.LINE_AA)
    cv2.line(frame, (x1, y1 + r), (x1, y2 - r), _PANEL_BORDER, 2, cv2.LINE_AA)
    cv2.line(frame, (x2, y1 + r), (x2, y2 - r), _PANEL_BORDER, 2, cv2.LINE_AA)


def _draw_chip(frame, lines):
    """Small translucent info chip, top-right. lines = [(text, BGR), ...]."""
    scale, th, lh, pad = 0.5, 1, 22, 10
    tw = max(cv2.getTextSize(text, _FONT, scale, th)[0][0] for text, _ in lines)
    pw, ph = tw + 2 * pad, len(lines) * lh + 2 * pad - 6
    _, w = frame.shape[:2]
    x1, y1 = w - 12 - pw, 12
    _rounded_panel(frame, x1, y1, x1 + pw, y1 + ph, radius=10, alpha=0.72)
    for i, (text, color) in enumerate(lines):
        cv2.putText(frame, text, (x1 + pad, y1 + pad + 16 + i * lh), _FONT,
                    scale, color, th, cv2.LINE_AA)


def _draw_tag(frame, text, x, y):
    """Small name tag just above a face box."""
    scale, th, pad = 0.55, 1, 8
    tw, th_text = cv2.getTextSize(text, _FONT, scale, th)[0][:2]
    pw, ph = tw + 2 * pad, th_text + 2 * pad
    x1 = max(6, min(x, frame.shape[1] - pw - 6))
    y1 = max(6, y)
    _rounded_panel(frame, x1, y1, x1 + pw, y1 + ph, radius=8, alpha=0.9)
    cv2.putText(frame, text, (x1 + pad, y1 + pad + th_text), _FONT,
                scale, _WHITE, th, cv2.LINE_AA)


def draw_cue(frame, cue):
    """Compact centred cue panel at the bottom (never full-width).

    ``cue`` is a list of display lines (name / relationship / memory cue,
    from common.build_cue_lines) or a plain string, which is wrapped.
    The first line is emphasised; later lines wrap at their own size.
    """
    h, w = frame.shape[:2]
    pad_x, pad_y = 18, 12
    max_text_w = max(180, min(w - 48, 540) - 2 * pad_x)

    raw = [cue] if isinstance(cue, str) else list(cue)
    styled: list[tuple[str, float, int, tuple, int]] = []  # text, scale, th, colour, line_h
    for index, raw_line in enumerate(raw):
        if index == 0:
            scale, th, color, lh = 0.85, 2, _WHITE, 36
        elif index == 1:
            scale, th, color, lh = 0.64, 1, _MUTED, 26
        else:
            scale, th, color, lh = 0.64, 1, _WHITE, 26
        current = ""
        for word in raw_line.split():
            trial = f"{current} {word}".strip()
            if not current or cv2.getTextSize(trial, _FONT, scale, th)[0][0] <= max_text_w:
                current = trial
            else:
                styled.append((current, scale, th, color, lh))
                current = word
        if current:
            styled.append((current, scale, th, color, lh))

    text_w = max(
        cv2.getTextSize(line, _FONT, scale, th)[0][0]
        for line, scale, th, _, _ in styled
    )
    pw = text_w + 2 * pad_x
    ph = sum(lh for *_, lh in styled) + 2 * pad_y - 6
    x1 = (w - pw) // 2
    y2 = h - 14
    _rounded_panel(frame, x1, y2 - ph, x1 + pw, y2, radius=14, alpha=0.85)
    y = y2 - ph + pad_y
    for line, scale, th, color, lh in styled:
        y += lh - 6
        cv2.putText(frame, line, (x1 + pad_x, y), _FONT, scale, color, th, cv2.LINE_AA)
        y += 6


def _load_dashboard_gallery():
    """(dashdb, people, gallery) from the shared dashboard DB.

    Gallery = active people with granted consent who have embeddings.
    Embeddings are created automatically by the dashboard, so this is
    simply the current state of the DB — reload it whenever it changes.
    """
    import dashboard_bridge as bridge

    dashdb = bridge._dashdb()
    dashdb.init_db()
    rows = {row["id"]: row for row in dashdb.list_people()}
    people = {
        pid: {
            "name": row["preferred_name"],
            "relationship": row["relationship"] or "",
            "memory_cue": row["memory_cue"] or "",
            "cue_level": row["cue_level"],
            "voice_enabled": bool(row["voice_enabled"]),
            "voice_clip": (
                str(dashdb.DATA_DIR / row["voice_path"])
                if row["voice_path"]
                and (dashdb.DATA_DIR / row["voice_path"]).is_file()
                else None
            ),
        }
        for pid, row in rows.items()
    }
    gallery = {
        pid: arr
        for pid, arr in bridge.load_dashboard_gallery().items()
        if pid in rows and rows[pid]["active"] and rows[pid]["consent_status"] == "granted"
    }
    return dashdb, people, gallery


def _dashboard_signature(dashdb):
    """Cheap change-detection for the dashboard DB (checked every 5s)."""
    con = dashdb.get_connection()
    try:
        emb_count, emb_max = con.execute(
            "SELECT COUNT(*), COALESCE(MAX(id), 0) FROM embeddings WHERE model_name = ?",
            (common.MODEL_NAME,),
        ).fetchone()
        people_sig = tuple(
            con.execute(
                "SELECT id, preferred_name, relationship, memory_cue, cue_level,"
                " voice_enabled, voice_path, active, consent_status"
                " FROM people ORDER BY id"
            ).fetchall()
        )
        # sqlite3.Row tuples compare by values; normalise to plain tuples.
        people_sig = tuple(tuple(row) for row in people_sig)
    finally:
        con.close()
    return (emb_count, emb_max, people_sig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--debug", action="store_true", help="show status and scores")
    ap.add_argument("--dashboard", action="store_true",
                    help="use the dashboard gallery (shared data/ DB; embeddings are created automatically by the dashboard and reloaded live)")
    ap.add_argument("--no-window", action="store_true",
                    help="no OpenCV window; print recognitions instead (headless)")
    args = ap.parse_args()

    cfg = common.load_config()
    dashdb = None
    gallery_signature = None
    if args.dashboard:
        dashdb, people, gallery = _load_dashboard_gallery()
        gallery_signature = _dashboard_signature(dashdb)
        if not gallery:
            raise SystemExit(
                "Dashboard gallery is empty. Add a person with photos and "
                "granted consent in the dashboard first — embeddings are "
                "created automatically."
            )
        source = "dashboard gallery (auto-reloads when the dashboard changes)"
    else:
        con = common.connect()
        people = common.load_people(con)
        gallery = common.load_gallery(con)
        if not gallery:
            raise SystemExit("Nobody enrolled yet. Run enroll.py first.")
        source = "CLI enrolment DB"
    print(f"{len(gallery)} enrolled ({source}) | threshold {cfg['match_threshold']} | margin {cfg['margin']}")

    app = common.load_face_app()
    recognizer = Recognizer(app, gallery, cfg)
    recognizer.start()
    speaker = None
    if not args.no_voice:
        speaker = Speaker()
        speaker.start()

    cam = cv2.VideoCapture(args.camera)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not cam.isOpened():
        raise SystemExit("Could not open camera")

    confirmer = common.Confirmer(cfg)
    paused, seen_seq = False, 0
    cue_text, cue_lines, cue_until, cue_pid = "", [], 0.0, None
    last_gallery_check = time.time()

    try:
        while True:
            ok, frame = cam.read()
            if not ok:
                print("Camera read failed")
                break
            frame = cv2.flip(frame, 1)  # mirrored selfie view, like the dashboard
            now = time.time()

            # Live gallery reload (dashboard mode): pick up people added,
            # paused, deleted, or re-consented in the dashboard without
            # restarting this program.
            if args.dashboard and dashdb is not None and now - last_gallery_check >= 5.0:
                last_gallery_check = now
                try:
                    new_signature = _dashboard_signature(dashdb)
                except Exception as error:
                    print(f"[dashboard] gallery check failed: {error}", flush=True)
                    new_signature = None
                if new_signature is not None and new_signature != gallery_signature:
                    try:
                        _, people, gallery = _load_dashboard_gallery()
                    except Exception as error:
                        print(f"[dashboard] gallery reload failed: {error}", flush=True)
                    else:
                        gallery_signature = new_signature
                        recognizer.gallery = gallery
                        print(
                            f"[dashboard] gallery reloaded: {len(gallery)} enrolled",
                            flush=True,
                        )

            recognizer.submit(frame)
            res = recognizer.result

            if recognizer.seq != seen_seq:
                seen_seq = recognizer.seq
                if args.no_window and args.debug and res.get("status") not in (None, "none"):
                    print(f"[{res.get('status')}] best={res.get('best', 0):.2f} "
                          f"second={res.get('second', 0):.2f} {recognizer.last_ms:.0f}ms "
                          f"{res.get('reason', '')}", flush=True)
                pid = confirmer.update(res, now, paused)
                person = people.get(pid) if pid is not None else None
                if person is not None:
                    cue_text, cue_until, cue_pid = common.build_message(person), now + cfg["show_sec"], pid
                    cue_lines = common.build_cue_lines(person)
                    print(f"[cue] {cue_text}", flush=True)
                    if speaker is not None and person["voice_enabled"]:
                        clip = person.get("voice_clip")
                        if clip:
                            speaker.play_clip(clip)
                        else:
                            speaker.say(cue_text)

            view = frame.copy()
            fresh = now - res.get("ts", 0) < 1.0 and "bbox" in res
            if fresh:
                x1, y1, x2, y2 = res["bbox"]
                announced = now < cue_until and res.get("person_id") == cue_pid
                cv2.rectangle(view, (x1, y1), (x2, y2),
                              _HIGHLIGHT if announced else (170, 170, 170),
                              3 if announced else 2, cv2.LINE_AA)
                if announced:
                    name = people.get(cue_pid, {}).get("name")
                    if name:
                        _draw_tag(view, name, x1, y1 - 38)
            if now < cue_until:
                draw_cue(view, cue_lines or cue_text)
            chip_lines = []
            if paused:
                chip_lines.append(("QUIET MODE", _AMBER))
            if args.debug:
                chip_lines.append((f"{res.get('status')}", _WHITE))
                chip_lines.append((
                    f"best {res.get('best', 0):.2f} · 2nd {res.get('second', 0):.2f} · {recognizer.last_ms:.0f}ms",
                    _MUTED,
                ))
                if res.get("reason"):
                    chip_lines.append((f"({res['reason'][:28]})", _MUTED))
            if chip_lines:
                _draw_chip(view, chip_lines)

            if not args.no_window:
                cv2.imshow("Smaran", view)
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                if key == ord("p"):
                    paused = not paused
    finally:
        recognizer.halt.set()
        cam.release()
        if not args.no_window:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
