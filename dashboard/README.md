# Smaran — Caregiver Dashboard

A local-only website for caregivers to manage **Life Cards** for the Smaran
project. It is designed for people in the early stages of Alzheimer's: when a
familiar person is recognised, the wearer sees a calm, simple reminder — a
name, a relationship, and an optional shared memory.

This folder contains the caregiver dashboard. Face recognition lives in the
sibling `../face-recognition/` folder. Enrolment is automatic: whenever
photos are added/removed or consent is granted here, the dashboard runs
`face-recognition/dashboard_bridge.py` for that person (see
`face_embedding.py`), which stores embeddings in the shared root `data/`
database — there is no separate embedding step for the caregiver. The
bridge can still be run by hand to re-embed everyone.

## Features

- **People** — a searchable grid of enrolled people with stats; click a card
  to open their page.
- **Life Card page** (`/people/<id>/life-card`) — edit, pause, and delete the
  person; includes the live camera (`getUserMedia`, mirrored), example angles,
  enrolment gallery, and voice greeting. There is no standalone camera tab.
  Captures are written to the local database and stored under
  `data/<person name>/photos/`.
- **Enrolment photos** — capture frames from the profile camera or upload
  multiple photos, stored in `data/<person name>/photos/`; star any photo to
  use it as the profile picture. Deletions ask via an in-page dialog.
- **Automatic face-model enrolment** — with consent granted, usable photos
  (enrolment + profile) are embedded automatically when a person is added,
  photos are uploaded/captured/deleted, the profile photo changes, or
  consent is granted; revoking consent removes the embeddings. A photo with
  bystanders behind the subject still enrols the clearly dominant main face
  (largest/central, ≥4× the next face); genuinely ambiguous multi-face
  photos are rejected. People and the Life Card show a "Ready to recognise"
  / "Not in face model yet" badge, and unusable photos (blurry, no face, no
  single main face) are reported by name and reason. On startup, anyone
  with consent + photos but no embeddings is backfilled in the background.
- **Profile pictures** — uploads from the Life Card editor are stored under
  `data/<person name>/pfp/`.
- **Voice greetings** — recorded/uploaded greetings are always saved as `.mp3`
  in `data/<person name>/voices/` (browser recordings are transcoded with
  `ffmpeg`; uploading an `.mp3` works without it). They only apply at cue
  level 2 or above — enabled automatically when a clip exists at those levels,
  and the Voice tab is hidden entirely at level 1.
- **Cue levels** — level 1 (name only), level 2 (name + relationship),
  level 3 (name + relationship + memory cue), with a live preview.
- **Reminders** — default cue level, text size, speech rate, volume, cooldown,
  quiet mode, language, and data retention.
- **Consent tab** (on each Life Card) — caregiver + photo-consent tickboxes,
  status, and recorded-by; consent is only “granted” when both are ticked, and
  the date is always today. Missing consent is highlighted yellow.
- **Privacy & consent** — consent records table, local-only storage notice,
  and a delete-all control.
- No accounts, no cloud, no telemetry. Everything stays on this computer.

## Requirements

- Python 3.10+
- A webcam and microphone (optional, for live view, photo capture, and voice
  recordings)
- `ffmpeg` on PATH (optional, to convert recorded voice greetings to `.mp3`)
- The face-recognition stack (`insightface`, `onnxruntime`, OpenCV) — included
  in `dashboard/requirements.txt`, or in `face-recognition/.venv` if you use
  the separate face venv. Automatic embedding runs the bridge with whichever
  project Python imports it (see `SMARAN_FACE_PYTHON` below); without it the
  dashboard still works, but nobody gets embedded and the UI says so.

## Setup

```bash
cd accessibility-glasses        # repo root (venv and shared data/ live here)
python3 -m venv .venv
.venv/bin/pip install -r dashboard/requirements.txt
```

## Run

```bash
./run.sh        # from the repo root
# or
.venv/bin/python dashboard/main.py
```

Open **http://127.0.0.1:5000**.

The launcher re-executes itself with `.venv/bin/python` if the system Python
does not have Flask installed, so running via the repo-root venv is safe. This
dashboard lives in `dashboard/`; the shared database and per-person media live
in the repo-root `data/` (override with `DASHBOARD_DATA_DIR`).

Photo uploads are embedded synchronously (~a second per usable photo, model
load on top the first time); camera captures are embedded by a background
worker so bursts trigger one bridge run, with the Photos panel polling for
the result.

### Configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `DASHBOARD_HOST` | `127.0.0.1` | Bind address |
| `DASHBOARD_PORT` | `5000` | Port |
| `DASHBOARD_DEBUG` | `0` | Set to `1` for the Flask debugger |
| `DASHBOARD_SECRET` | dev value | Flask session secret |
| `CAMERA_INDEX` | `0` | Server-side camera index (legacy stream) |
| `SMARAN_FACE_PYTHON` | auto | Python for the embedding bridge subprocess; otherwise the face venv (`face-recognition/.venv`), then this venv, are probed for insightface |
| `SMARAN_EMBED_TIMEOUT` | `300` | Seconds before an embedding bridge run is stopped |

### Camera permissions

Browsers only allow camera/microphone access on secure origins. `localhost` and
`127.0.0.1` count as secure, so use **http://127.0.0.1:5000** — not a LAN IP.
If access was blocked earlier, click the camera icon in the address bar, allow
access, then press **Enable camera**.

## Project structure

```text
dashboard/ (this folder)
main.py            Launcher (bootstraps into the repo-root .venv if needed)
bootstrap.py       Re-exec helper for virtualenv
dashboard.py       Flask app, routes, webcam/photo/audio endpoints
database.py        SQLite schema and CRUD
face_embedding.py  Auto-enrolment: bridge subprocess runner + status worker
tests/             Offline auto-embed tests (fake bridge; no model needed)
run.sh             One-command launcher
templates/         Jinja pages (people list, add person, life card, reminders, privacy)
static/            style.css and dashboard.js
uidesign.md        UI specification
../data/           SHARED with face-recognition/ (repo root): SQLite DB,
                   per-person photos/pfp/voices, embeddings table
```

The shared root `data/` is created on first run. Its contents are ignored by
git because they contain personal data.

## Privacy

- All photos and voice clips are stored locally per person under
  `data/<preferred name>/photos/`, `.../pfp/`, and `.../voices/` (renaming a
  person renames their folder). Life Cards are in the local SQLite database.
- Deleting a person in the dashboard deletes their whole
  `data/<preferred name>/` folder and their embeddings.
  **Delete all people** on the Privacy page removes everything.
- Embeddings are only created while consent is granted; withdrawing
  consent (or deleting the last usable photo) removes them automatically.
- Nothing is sent to a server or third party.
