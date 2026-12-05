"""Enrol one consenting person. Photos are never saved - only embeddings.

    python enroll.py Sarah --relationship "your daughter" \
        --cue "You enjoy cooking together" --level 3 --consent-by Sarah
"""
import argparse
import time

import cv2

import common


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--relationship", default="")
    ap.add_argument("--cue", default="", help="short, positive, factual memory cue")
    ap.add_argument("--level", type=int, default=2, choices=[1, 2, 3])
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--consent-by", required=True,
                    help="name of the person who gave consent to be enrolled")
    ap.add_argument("--camera", type=int, default=0)
    args = ap.parse_args()

    cfg = common.load_config()
    con = common.connect()
    if any(p["name"].lower() == args.name.lower() for p in common.load_people(con).values()):
        raise SystemExit(f"'{args.name}' already enrolled. Delete first: python people.py delete <id>")

    app = common.load_face_app()
    cam = cv2.VideoCapture(args.camera)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not cam.isOpened():
        raise SystemExit("Could not open camera")

    embeddings, last_capture = [], 0.0
    try:
        while len(embeddings) < args.samples:
            ok, frame = cam.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)  # mirrored selfie view, like the dashboard
            faces = app.get(frame)
            good, reason, face = False, "no face", None
            if len(faces) > 1:
                reason = "more than one face"
            elif len(faces) == 1:
                face = faces[0]
                good, reason = common.quality_check(face, frame, cfg)

            view = frame.copy()
            if face is not None:
                x1, y1, x2, y2 = face.bbox.astype(int)
                cv2.rectangle(view, (x1, y1), (x2, y2), (0, 200, 0) if good else (0, 0, 255), 2)
            cv2.putText(view, f"{args.name}: {len(embeddings)}/{args.samples}  [{reason}]",
                        (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(view, "SPACE = capture (vary angle + light)   q = cancel",
                        (10, 460), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            cv2.imshow("enroll", view)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                raise SystemExit("Cancelled - nothing saved.")
            if key == ord(" ") and good and time.time() - last_capture > 0.5:
                embeddings.append(face.normed_embedding.copy())
                last_capture = time.time()
                print(f"captured {len(embeddings)}/{args.samples}")
    finally:
        cam.release()
        cv2.destroyAllWindows()

    if len(embeddings) < args.samples:
        raise SystemExit("Not enough samples - nothing saved.")

    pid = common.add_person(con, args.name, args.relationship, args.cue, args.level, args.consent_by)
    common.add_embeddings(con, pid, embeddings)
    con.commit()
    print(f"Enrolled {args.name} (id {pid}) with {len(embeddings)} embeddings. No photos stored.")
    print("Next: python run.py   (and calibrate.py once you have separate test photos)")


if __name__ == "__main__":
    main()
