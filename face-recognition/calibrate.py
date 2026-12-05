"""Measure real error rates and pick a threshold. Use photos that were NOT used for enrolment.

Layout:
    test_images/
        Sarah/      *.jpg   <- separate photos of an enrolled person (folder name = enrolled name)
        _unknown/   *.jpg   <- people who are NOT enrolled (aim for 20+ different people)

    python calibrate.py test_images            # print the table
    python calibrate.py test_images --write    # also save the recommended threshold
"""
import argparse
from pathlib import Path

import cv2
import numpy as np

import common

EXTS = {".jpg", ".jpeg", ".png", ".bmp"}


def collect(app, root, name_to_id, gallery):
    trials, no_face = [], {}
    for folder in sorted(p for p in Path(root).iterdir() if p.is_dir()):
        if folder.name == "_unknown":
            truth = None
        elif folder.name.lower() in name_to_id:
            truth = name_to_id[folder.name.lower()]
        else:
            print(f"skip '{folder.name}': not an enrolled name")
            continue
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in EXTS:
                continue
            img = cv2.imread(str(path))
            face = common.pick_face(app.get(img), img.shape) if img is not None else None
            if face is None:
                no_face[folder.name] = no_face.get(folder.name, 0) + 1
                continue
            ranked = common.score_all(face.normed_embedding, gallery)
            second = ranked[1][1] if len(ranked) > 1 else -1.0
            trials.append((truth, ranked[0][0], ranked[0][1], second))
    return trials, no_face


def evaluate(trials, thr, margin):
    correct = rejected = wrong_person = unknown_accepted = 0
    for truth, best_id, best, second in trials:
        accepted = common.decide(best, second, thr, margin)
        if truth is None:
            unknown_accepted += accepted
        elif not accepted:
            rejected += 1
        elif best_id == truth:
            correct += 1
        else:
            wrong_person += 1
    return correct, rejected, wrong_person, unknown_accepted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    cfg = common.load_config()
    con = common.connect()
    people = common.load_people(con)
    gallery = common.load_gallery(con)
    if not gallery:
        raise SystemExit("Nobody enrolled yet.")
    name_to_id = {p["name"].lower(): pid for pid, p in people.items()}

    trials, no_face = collect(common.load_face_app(), args.folder, name_to_id, gallery)
    genuine = sum(t[0] is not None for t in trials)
    unknown = len(trials) - genuine
    print(f"\nTrials: {genuine} enrolled-person photos, {unknown} unknown-person photos")
    if no_face:
        print("No face detected (excluded):", no_face)
    if unknown < 20:
        print(f"WARNING: only {unknown} unknown-person photos; false-accept estimates will be weak.")
    if not trials:
        raise SystemExit("No usable test photos.")

    margin = cfg["margin"]
    print(f"\nmargin = {margin}\n")
    print(f"{'thr':>5} | {'correct':>7} {'rejected':>8} {'wrong-person':>12} | {'unknown accepted':>16}")
    safe = None
    for thr in np.arange(0.20, 0.801, 0.025):
        c, r, w, u = evaluate(trials, thr, margin)
        print(f"{thr:5.3f} | {c:7d} {r:8d} {w:12d} | {u:16d}")
        if safe is None and w + u == 0:
            safe = float(thr)

    if safe is None:
        print("\nNo threshold in 0.20-0.80 gave zero false matches. Improve enrolment/lighting or add data.")
        return
    rec = round(min(safe + 0.05, 0.90), 3)
    print(f"\nLowest zero-false-match threshold: {safe:.3f}. Recommended (+0.05 safety): {rec}")
    print(f"Based on {len(trials)} trials. Zero errors in a small test is not proof of safety; report the counts.")
    if args.write:
        common.save_config_values(match_threshold=rec)
        print(f"Saved match_threshold={rec} to {common.CONFIG_PATH}")


if __name__ == "__main__":
    main()
