# Smaran — Face Recognition

Webcam → face detection → embedding → closed-set match → Life Card cue. Silent when unsure.
Not a medical device; not validated on people with Alzheimer's.

## Setup (Arch)

```bash
sudo pacman -S espeak-ng            # offline speech
# Use the shared repo-root venv (from the repo root):
.venv/bin/pip install -r face-recognition/requirements.txt
```

## Workflow

```bash
python benchmark.py                                   # 1. speed + RAM on your laptop
python enroll.py Sarah --relationship "your daughter" \
    --cue "You enjoy cooking together" --level 3 --consent-by Sarah   # 2. SPACE x8 (CLI enrolment, own DB)
python dashboard_bridge.py                            # 2b. enrol from DASHBOARD photos into the shared DB
                                                      #     (AUTOMATIC from the dashboard — this is only for manual re-enrolment/backfill)
python run.py --dashboard --debug                     # 3. live demo on the dashboard gallery (reloads live), q quit, p quiet mode
python run.py --debug                                 #    ...or the CLI enrolment DB
python calibrate.py test_images --write               # 4. real threshold from separate photos
python people.py list                                 # caregiver controls: set / delete
python tests/test_logic.py                            # offline logic tests
```

## Safety rules built in

- Recognised only if: quality gate passes, score ≥ threshold, beats 2nd-best person by `margin`,
  same person over `confirm_frames` results, `dwell_sec` elapsed, cooldown passed.
- Otherwise silent. Unknown faces are never stored. Photos are never saved (embeddings only,
  which are still biometric data). Any error → no identity shown.
- Dashboard-sourced enrolment is consent-gated: `dashboard_bridge.py` only embeds people whose
  consent is "granted" (and removes embeddings when it isn't), automatically from the dashboard.
- `match_threshold` default (0.45) is a **placeholder**. Run `calibrate.py` with photos not used
  for enrolment (20+ unknown people) and report the counts it prints.
- Tune everything in `data/config.json` (keys in `common.DEFAULTS`).

## Licence caution

InsightFace pretrained weights (buffalo_*) are for non-commercial research use. Fine for a
hackathon; check before any commercial use.
