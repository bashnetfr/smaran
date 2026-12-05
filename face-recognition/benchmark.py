"""Milestone 1: does the model run fast enough on this laptop?

    python benchmark.py                 # webcam, 40 frames
    python benchmark.py --image me.jpg  # no webcam needed
"""
import argparse
import resource
import statistics
import time

import cv2
import numpy as np

import common


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", type=int, default=0)
    ap.add_argument("--image", help="benchmark on a still image instead of the webcam")
    ap.add_argument("--frames", type=int, default=40)
    ap.add_argument("--no-window", action="store_true")
    args = ap.parse_args()

    import onnxruntime as ort
    print("ONNX providers:", ort.get_available_providers())

    t0 = time.perf_counter()
    app = common.load_face_app()
    print(f"Model '{common.MODEL_NAME}' loaded in {time.perf_counter() - t0:.1f}s")

    cam = still = None
    if args.image:
        still = cv2.imread(args.image)
        if still is None:
            raise SystemExit(f"Could not read {args.image}")
    else:
        cam = cv2.VideoCapture(args.camera)
        cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        if not cam.isOpened():
            raise SystemExit("Could not open camera")

    times, face_counts = [], []
    try:
        for i in range(args.frames):
            if cam:
                ok, frame = cam.read()
                if not ok:
                    continue
            else:
                frame = still
            t = time.perf_counter()
            faces = app.get(frame)
            ms = (time.perf_counter() - t) * 1000
            if i >= 5:                      # skip warm-up
                times.append(ms)
                face_counts.append(len(faces))
            if not args.no_window and cam:
                for f in faces:
                    x1, y1, x2, y2 = f.bbox.astype(int)
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(frame, f"{ms:.0f} ms", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                cv2.imshow("benchmark (q to stop)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        if cam:
            cam.release()
        cv2.destroyAllWindows()

    if not times:
        raise SystemExit("No frames measured")
    mean = statistics.mean(times)
    print(f"Frames measured : {len(times)}  (faces/frame avg {np.mean(face_counts):.1f})")
    print(f"Detect+embed ms : mean {mean:.0f} | median {statistics.median(times):.0f} | max {max(times):.0f}")
    print(f"Approx checks/s : {1000 / mean:.1f}")
    print(f"Peak RAM (RSS)  : {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB")
    print("Note: model time only, not full camera-to-cue latency.")


if __name__ == "__main__":
    main()
