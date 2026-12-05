# Smaran — Face Recognition

This folder contains the recognition engine and live camera demo.

The normal flow is:

```text
Dashboard photos
      ↓
Face measurements stored locally
      ↓
Webcam demo compares a live face
      ↓
Life Card shown/spoken — or silence if unsure
```

Smaran only recognises a small set of enrolled people who gave consent. It never tries to identify strangers.

> This is a prototype model, not a medical device and not clinically validated.

## Quick start

If this is your first time setting up the project, install the requirements from the repository root first:

```bash
.venv/bin/pip install -r face-recognition/requirements.txt

# Arch Linux only, for spoken reminders:
sudo pacman -S espeak-ng
```

Then prepare at least one person in the dashboard until they show **Ready to recognise**.

## Run the live demo

From this folder:

```bash
../.venv/bin/python run.py --dashboard --debug
```

The volunteer should sit close to the webcam, look at the camera, and stay still for a few seconds.

| Option | What it does |
|---|---|
| `--dashboard` | Use people prepared in the dashboard |
| `--debug` | Show status, scores, and timing in the window |
| `--no-voice` | Disable spoken reminders |
| `--no-window` | Run without a camera window and print results |
| `--camera N` | Use camera number `N` instead of the default |

While the window is focused:

| Key | Action |
|---|---|
| `q` | Quit |
| `p` | Toggle quiet mode |

## How a match is decided

A person is only announced when **all** of these pass:

- The face is large, sharp, and well lit enough
- The best score reaches the matching threshold
- The best person beats the runner-up by the required margin
- The same person is recognised across several checks
- The person stays in view briefly
- The cooldown since their last reminder has elapsed

Otherwise, Smaran stays silent:

- **Recognised** — show the Life Card
- **Uncertain** — possibly someone enrolled, but not confidently enough
- **Unknown** — nobody enrolled matches well enough

Any camera, model, or database error also results in silence rather than a guessed name.

## Dashboard enrolment

You normally do not enrol people from this folder.

When dashboard photos or consent change, the dashboard automatically runs `dashboard_bridge.py` for that person:

- Consent granted → usable photos are measured and stored
- Consent withdrawn or pending → stored measurements are removed
- “Ready to recognise” in the dashboard → the live demo can use that person

You can also re-run enrolment manually:

```bash
../.venv/bin/python dashboard_bridge.py
```

> The dashboard camera’s green/amber guidance comes from `live_analyzer.py`, a worker started by the dashboard. It uses the same quality checks as enrolment. You do not need to run it yourself.

## Benchmark

Check whether the model runs fast enough on your laptop:

```bash
../.venv/bin/python benchmark.py
```

Or benchmark one still image instead of the webcam:

```bash
../.venv/bin/python benchmark.py --image ../data/<person>/photos/<photo>.png
```

On the development laptop (Intel i5-6300U):

| Measure | Result |
|---|---|
| Median detect + embed time | ~255 ms |
| Approximate checks per second | ~3.9 |
| Peak RAM | ~670 MB |

This measures only face detection and embedding, not the full camera-to-reminder time.

## Calibration

The default threshold, `0.45`, is a placeholder. Do not treat it as properly calibrated yet.

To calibrate it:

1. Collect test photos that were **not** used for enrolment.
2. Organise them like this:

```text
test_images/
├── Sarah/
│   └── separate photos of Sarah
└── _unknown/
    └── photos of people who are not enrolled
```

Aim for at least 20 different unknown people.

Then run:

```bash
../.venv/bin/python calibrate.py test_images
```

Add `--write` to save the recommended threshold:

```bash
../.venv/bin/python calibrate.py test_images --write
```

The output shows correct recognitions, rejections, wrong-person matches, and unknown people wrongly accepted at each threshold.

> At the moment, calibration reads the terminal-only enrolment database described below, not the dashboard gallery.

## Terminal-only enrolment

For maintainers, people can also be enrolled without the dashboard. This uses a separate local database in `face-recognition/data/`.

```bash
../.venv/bin/python enroll.py Sarah \
  --relationship "your daughter" \
  --cue "You enjoy cooking together" \
  --level 3 \
  --consent-by Sarah
```

During enrolment:

- Press **Space** to capture a good sample
- Vary the angle and lighting between samples
- Press **q** to cancel without saving anything

Photos are not stored in this workflow — only face measurements.

Run the demo against this separate list with:

```bash
../.venv/bin/python run.py --debug
```

### Managing terminal-enrolled people

```bash
../.venv/bin/python people.py list
../.venv/bin/python people.py set 1 --level 1 --voice off
../.venv/bin/python people.py set 1 --cue "You love gardening"
../.venv/bin/python people.py delete 1
```

## Configuration

Settings live in `face-recognition/data/config.json` when that file exists. Built-in defaults are defined in `common.py`.

| Key | Default | Meaning |
|---|---:|---|
| `match_threshold` | `0.45` | Minimum score needed for a match |
| `uncertain_band` | `0.10` | Score range reported as “uncertain” |
| `margin` | `0.08` | Required lead over the runner-up |
| `min_det_score` | `0.60` | Minimum face-detector confidence |
| `min_face_px` | `60` | Minimum face size in pixels |
| `min_blur` | `40.0` | Minimum sharpness |
| `confirm_frames` | `4` | Matching checks required in a row |
| `max_misses` | `1` | Brief interruptions tolerated |
| `dwell_sec` | `1.0` | Time the person must remain in view |
| `cooldown_sec` | `60.0` | Wait before reminding about the same person again |
| `recog_interval_sec` | `0.25` | Time between recognition checks |
| `show_sec` | `10.0` | How long a reminder stays on screen |

Do not lower the threshold or margin just to make a demo speak faster. Calibrate first.

## Privacy and safety

- Recognition runs locally on this computer.
- The live demo does not store unknown faces.
- Dashboard enrolment requires granted consent.
- Withdrawing consent removes stored face measurements.
- Face measurements are sensitive biometric data, even though they are not photographs.
- Any error means “say nothing”, never “guess a name”.

## Troubleshooting

**“Dashboard gallery is empty”**
Prepare someone in the dashboard until they are **Ready to recognise**, then restart the demo with `--dashboard`.

**“Nobody enrolled yet”**
You opened the terminal-only demo without enrolling anyone there. Use `--dashboard`, or enrol with `enroll.py` first.

**The camera will not open**
Close other apps using the camera, or try another camera with `--camera 1`.

**It stays silent**
That is expected when the face is too far, blurry, dark, turned away, paused in the dashboard, in cooldown, or too close to another enrolled person’s score. Run with `--debug` and read the status panel.

**Reminders show but there is no voice**
Check quiet mode (`p`), system volume, and that `espeak-ng` is installed. Voice clips also need `ffplay` or `mpg123` to play.

## Licence note

InsightFace’s pretrained `buffalo_m` weights are limited to non-commercial research use. Check the licence before commercial use.
