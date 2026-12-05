# Smaran

Smaran is a local-only prototype that helps someone in the early stages of Alzheimer's recognise familiar people. When the camera confidently recognises an enrolled person, it shows a short caregiver-written reminder called a **Life Card**.

> **Sarah**<br>
> Your daughter<br>
> You enjoy cooking together.

If the camera is unsure, Smaran stays silent rather than guessing.

> Smaran is a research prototype, not a medical device, and it has not been clinically tested on people with Alzheimer's.

## Features

- Caregiver dashboard for creating and editing Life Cards
- Consent records for every enrolled person
- Camera guidance for taking clear enrolment photos
- Automatic face enrolment from dashboard photos after consent is granted
- Three reminder levels:
  - **Level 1:** name only
  - **Level 2:** name and relationship
  - **Level 3:** name, relationship, and memory cue
- Optional recorded voice greetings
- Live recognition demo using the dashboard gallery
- Local storage only — no account, cloud service, or telemetry

## Quick start

### Requirements

- Python 3.10+
- Webcam
- Microphone (optional, for voice greetings)
- `ffmpeg` (optional, for converting browser voice recordings)
- Linux speech package such as `espeak-ng` (optional, for the spoken demo on Arch)

### One-time setup

From the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r dashboard/requirements.txt
.venv/bin/pip install -r face-recognition/requirements.txt

# Arch Linux only:
sudo pacman -S espeak-ng
```

### Run the dashboard

```bash
./run.sh
```

Then open:

**http://127.0.0.1:5000**

Add a person, record consent, and add enrolment photos. When their card says **Ready to recognise**, they are ready for the camera demo below.

See the [dashboard guide](dashboard/README.md) for a full walkthrough.

## Try face recognition

After preparing at least one person in the dashboard:

```bash
cd face-recognition
../.venv/bin/python run.py --dashboard --debug
```

Sit in front of the webcam and look at the camera for a few seconds. A recognised person’s Life Card appears at the bottom of the window.

| Key | Action |
|---|---|
| `q` | Quit |
| `p` | Pause or resume reminders |

See the [face-recognition guide](face-recognition/README.md) for details.

## Project layout

| Folder | Purpose |
|---|---|
| `dashboard/` | Flask caregiver dashboard |
| `face-recognition/` | Face detection, matching, enrolment, calibration, and live demo |
| `data/` | Local database, photos, voice greetings, and face measurements |
| `Personal_Memory_Cue_Glasses_Master_Context.md` | Full project background and design context |

The `data/` folder contains personal information, is ignored by Git, and should not be shared.

## How recognition works

1. The camera finds a face.
2. Smaran checks size, sharpness, and lighting.
3. It compares the face with enrolled people who gave consent.
4. It requires a strong match, a clear lead over the runner-up, and several consistent checks.
5. It shows or speaks the person’s Life Card — or stays silent if unsure.

## Current status

- ✅ Caregiver dashboard
- ✅ Automatic enrolment from dashboard photos
- ✅ Live camera quality check while taking enrolment photos
- ✅ Recognition demo using the dashboard gallery
- ⏳ Recognition inside the dashboard browser view
- ⏳ Proper threshold calibration using separate test photos

On the development laptop, the `buffalo_m` model took about **255 ms** to detect and embed a face in a still photo and used about **670 MB** of RAM. The current matching threshold of `0.45` is temporary and still needs proper calibration.

## Privacy and safety

- Everything stays on this computer.
- Unknown faces are not identified or stored by the recognition demo.
- Face measurements are only created after consent is granted.
- Withdrawing consent removes a person’s measurements.
- Deleting a person removes their card, photos, recordings, and measurements.
- Face measurements are sensitive biometric data and should be protected like photos.

## Documentation

- [Caregiver dashboard guide](dashboard/README.md)
- [Face-recognition guide](face-recognition/README.md)
- [Full project context](Personal_Memory_Cue_Glasses_Master_Context.md)

## Licence note

InsightFace’s pretrained `buffalo_m` model weights are for non-commercial research use. Check the licence carefully before any commercial use.
