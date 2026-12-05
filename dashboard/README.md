# Smaran — Caregiver Dashboard

The dashboard is where caregivers prepare the people Smaran can recognise. It runs locally in your browser and stores everything on this computer.

Use it to:

- Add familiar people
- Write their **Life Card** name, relationship, and memory cue
- Record consent
- Capture or upload enrolment photos
- Add an optional voice greeting
- Change reminder behaviour
- Pause, withdraw consent for, or delete people

> The dashboard camera helps you take good enrolment photos. It does not recognise the person in front of it — recognition happens in the separate demo described in [`../face-recognition/README.md`](../face-recognition/README.md).

## Quick start

### One-time setup

From the repository root, create the Python environment if it does not already exist:

```bash
python3 -m venv .venv
.venv/bin/pip install -r dashboard/requirements.txt
```

For spoken recognition demos on Arch Linux, also install:

```bash
sudo pacman -S espeak-ng
```

### Run it

```bash
./run.sh
```

Open **http://127.0.0.1:5000** in your browser.

Leave the terminal running while you use Smaran. Press `Ctrl+C` there when you are finished.

## Basic workflow

### 1. Add a person

Go to **People → Add a person**.

Before adding someone, explain the system and get their agreement to be enrolled.

Fill in:

- **Preferred name** — the name the wearer normally uses
- **Relationship** — for example, “your daughter”
- **Memory cue** — one short, positive, factual sentence, or leave it blank
- **Profile photo** — optional; more photos can be added later
- **Cue level**
  - Level 1: name only
  - Level 2: name and relationship
  - Level 3: name, relationship, and memory cue

The **What the wearer will see** box previews the reminder as you type.

### 2. Record consent

On the person’s Life Card page, open the **Consent** tab.

Tick both boxes:

- Caregiver consent
- Photo consent

Then press **Save consent**.

Consent is only considered granted when both boxes are ticked. The recorded date is always today.

Face measurements are created automatically only after consent is granted. Withdrawing consent removes them.

### 3. Add enrolment photos

Open the **Camera** or **Photos** tab on the Life Card page.

Aim for **5–10 clear photos** with some variety:

- Straight on
- Slightly turned left
- Slightly turned right
- Smiling and neutral expressions
- With and without glasses, if applicable
- In more than one lighting condition, if possible

You can capture photos with the webcam or upload PNG, JPG, JPEG, or WEBP images.

### 4. Check that they are ready

Look for the **Ready to recognise** badge.

If it instead says **Not in face model yet**, open the **Photos** tab. It explains whether the issue is consent, missing photos, blur, lighting, face size, or multiple faces with no clear main subject.

### 5. Optional: add a voice greeting

The **Voice greeting** tab appears at cue level 2 or 3.

You can:

- Record a greeting such as “Hi Mum, it’s Sarah”
- Upload an existing MP3
- Remove an old greeting

Browser recordings are converted to MP3 using `ffmpeg`. If `ffmpeg` is not installed, upload an MP3 instead.

## Life Card tabs

| Tab | What it is for |
|---|---|
| **Life Card** | Edit the name, relationship, memory cue, cue level, photo, language, and active/paused status |
| **Consent** | Record or withdraw consent |
| **Camera** | Capture enrolment photos with live guidance |
| **Photos** | Upload, view, delete, or select enrolment photos |
| **Voice greeting** | Record, upload, or remove a greeting; visible at level 2 and above |

## Using the camera

Click **Enable camera** and allow browser camera access.

While the camera is on, Smaran checks:

- A face is in frame
- There is one main face
- The image is sharp
- The face is large enough and fully visible
- The lighting is suitable

A **green box** means the current view should be usable for enrolment. An amber box means something needs fixing; the checklist underneath says what.

**Capture photo** becomes available when the check passes. **Capture anyway** lets you save a photo even when it fails, but the face model may still reject it afterwards.

The live-check frames are analysed on this computer and are not stored. Only photos you actually capture are saved.

## Photos

On the **Photos** tab, the status panel tells you whether the person is in the face model and how many measurements were stored.

- Click the **★** button to make a photo the profile picture.
- Click **×** to delete a photo.
- Deleting or replacing photos updates the face measurements automatically.
- Photos with other people behind the subject can still work if the intended person is clearly dominant. Ambiguous group photos are rejected.

Uploaded photos are checked when they are added. Camera captures are checked in the background, so the status may take a few seconds to update.

## Reminders page

The **Reminders** page controls general reminder preferences:

| Setting | Purpose |
|---|---|
| Default cue level | Default amount of information shown |
| Language | Preferred reminder language |
| Text size | Normal, large, or extra-large |
| Speech rate | How fast spoken reminders are read |
| Volume | Reminder volume from 0–100 |
| Quiet mode | Show reminders without spoken audio |
| Cooldown | Wait time before reminding about the same person again |
| Retention | How long non-essential records should be kept |

> Some of these are saved preferences for the future reminder display. Today’s separate recognition window still uses its own speech and timing settings, so changing speech rate here may not yet change that window’s voice.

## Privacy page

The **Privacy & consent** page shows:

- Consent status for every person
- Who recorded each consent decision
- Consent dates
- How many face measurements each person has
- Current retention setting

You can delete one person from their Life Card, or use **Delete all people** on the Privacy page to remove everyone. Deletions cannot be undone.

## Storage

All data stays under the repository’s `data/` folder:

```text
data/
├── memory_cues.db
└── <person name>/
    ├── photos/
    ├── pfp/
    └── voices/
```

That folder contains personal photos, recordings, and biometric face measurements. It is ignored by Git and should not be shared.

## Configuration

These environment variables are only needed occasionally:

| Variable | Default | Purpose |
|---|---|---|
| `DASHBOARD_HOST` | `127.0.0.1` | Address the dashboard binds to |
| `DASHBOARD_PORT` | `5000` | Port |
| `DASHBOARD_DEBUG` | `0` | Set to `1` for the Flask debugger |
| `DASHBOARD_SECRET` | built-in dev value | Flask session secret |
| `CAMERA_INDEX` | `0` | Server-side camera index |
| `SMARAN_FACE_PYTHON` | auto-detected | Python used for face enrolment |
| `SMARAN_EMBED_TIMEOUT` | `300` | Maximum enrolment time in seconds |
| `SMARAN_LIVE_START_TIMEOUT` | `90` | Time allowed for the live camera check to start |
| `SMARAN_LIVE_TIMEOUT` | `5` | Time allowed for one live camera check |

The default data location can be changed with `DASHBOARD_DATA_DIR`.

## Troubleshooting

**The page will not load**
Make sure `./run.sh` is still running and open the exact address printed in the terminal.

**The camera does not work**
Open the `127.0.0.1` address, allow camera access from the browser address bar, then click **Enable camera** again.

**Someone stays “Not in face model yet”**
Check that both consent boxes are ticked, usable photos exist, and the face-recognition packages were installed.

**A photo was skipped**
The Photos tab gives the reason — usually blur, darkness, distance, no face, or no single main face. Retake it closer, sharper, and better lit.

**Voice recording fails**
Install `ffmpeg`, or upload an MP3 greeting instead.

## Project structure

```text
dashboard/
├── main.py
├── dashboard.py
├── database.py
├── face_embedding.py
├── live_check.py
├── templates/
├── static/
├── tests/
└── uidesign.md
```

For recognition itself, see [`../face-recognition/README.md`](../face-recognition/README.md).
