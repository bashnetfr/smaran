# Memory Cue Glasses — Caregiver Dashboard

A local-only website for caregivers to manage **Life Cards** for the Personal
Memory Cue Glasses project. It is designed for people in the early stages of
Alzheimer's: when a familiar person is recognised, the wearer sees a calm,
simple reminder — a name, a relationship, and an optional shared memory.

This repository contains the caregiver dashboard. Face recognition is
intentionally **out of scope**; enrolment photos are collected and stored
locally so a face model can be trained later.

## Features

- **People / Life Cards** — add, edit, pause, and delete people.
- **Camera tab** — a dedicated live camera page using the browser webcam via
  `getUserMedia` (with permission prompt). Captures are written to the local
  database and stored under `data/enrolment/`.
- **Enrolment photos** — capture frames from the camera tab or upload multiple
  photos, stored in `data/enrolment/` for future model training; pick any photo
  as the profile picture.
- **Voice greetings** — record a short message with the microphone or upload audio,
  stored in `data/voices/`.
- **Cue levels** — level 1 (name only), level 2 (name + relationship),
  level 3 (name + relationship + memory cue), with a live preview.
- **Reminders** — default cue level, text size, speech rate, volume, cooldown,
  quiet mode, language, and data retention.
- **Privacy & consent** — consent status/date/recorded-by, local-only storage
  notice, and a delete-all control.
- No accounts, no cloud, no telemetry. Everything stays on this computer.

## Requirements

- Python 3.10+
- A webcam and microphone (optional, for live view, photo capture, and voice
  recordings)

## Setup

```bash
cd accessibility-glasses        # or wherever this repo is checked out
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Run

```bash
./run.sh
# or
python main.py
# or
.venv/bin/python dashboard.py
```

Open **http://127.0.0.1:5000**.

The launcher re-executes itself with `.venv/bin/python` if the system Python
does not have Flask installed, so `python main.py` is safe.

### Configuration

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `DASHBOARD_HOST` | `127.0.0.1` | Bind address |
| `DASHBOARD_PORT` | `5000` | Port |
| `DASHBOARD_DEBUG` | `0` | Set to `1` for the Flask debugger |
| `DASHBOARD_SECRET` | dev value | Flask session secret |
| `CAMERA_INDEX` | `0` | Server-side camera index (legacy stream) |

### Camera permissions

Browsers only allow camera/microphone access on secure origins. `localhost` and
`127.0.0.1` count as secure, so use **http://127.0.0.1:5000** — not a LAN IP.
If access was blocked earlier, click the camera icon in the address bar, allow
access, then press **Enable camera**.

## Project structure

```
main.py            Launcher (bootstraps into .venv if needed)
bootstrap.py       Re-exec helper for virtualenv
dashboard.py       Flask app, routes, webcam/photo/audio endpoints
database.py        SQLite schema and CRUD
run.sh             One-command launcher
templates/         Jinja pages (people, add person, reminders, privacy)
static/            style.css and dashboard.js
data/              Local SQLite DB, photos, enrolment images, voice clips
uidesign.md        UI specification
```

`data/` is created on first run. Its contents are ignored by git because they
contain personal data.

## Privacy

- All photos, voice clips, and Life Cards are stored locally in `data/`.
- Deleting a person removes their profile photo, enrolment photos, and voice
  greeting. **Delete all people** on the Privacy page removes everything.
- Nothing is sent to a server or third party.
