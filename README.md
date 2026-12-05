# Smaran

**Smaran**

Smaran is a local-only assistive prototype for people in the early stages of Alzheimer’s. A camera recognises a small, closed set of consented familiar people and shows a calm reminder (a caregiver-written **Life Card** — name, relationship, memory cue), staying silent when unsure. See `Personal_Memory_Cue_Glasses_Master_Context.md` for the full project context.

### Layout

| Folder | What it is |
|---|---|
| `dashboard/` | Flask caregiver dashboard: People/Life Cards, consent, camera capture, enrolment photos, voice greetings, reminders settings, privacy controls |
| `face-recognition/` | InsightFace (buffalo_m, CPU) engine: quality gate, cosine matching with margin + multi-frame confirmation, enrolment, calibration, live CLI demo |
| `data/` | **Shared local data** (git-ignored): SQLite DB `memory_cues.db`, per-person folders `data/<name>/{photos,pfp,voices}`, settings |

The dashboard’s enrolment photos feed recognition: run the bridge to generate embeddings from them into the shared DB `embeddings` table.

### Run the dashboard

```bash
./run.sh        # from the repo root (uses .venv, bootstraps if needed)
```

Open **http://127.0.0.1:5000**. See `dashboard/README.md` for details.

### Face recognition

```bash
.venv/bin/pip install -r face-recognition/requirements.txt

# 1. Benchmark first (detect+embed latency/RAM on this laptop)
cd face-recognition && ../.venv/bin/python benchmark.py --image ../data/<person>/photos/<photo>.png

# 2. Embeddings from dashboard enrolment photos (shared DB)
../.venv/bin/python dashboard_bridge.py

# 3. Live CLI demo with its own enrolment DB (webcam window)
../.venv/bin/python run.py --debug
```

**Measured on this laptop** (Intel i5-6300U, buffalo_m CPU, still photo):  
~255 ms median detect+embed (≈3.9 checks/sec), ~670 MB peak RAM.  
Bridge enrolment of the current dashboard photos: 3 people × 5 photos → 15 embeddings, all photos usable; held-out matches scored 0.90–0.98 vs 0.13–0.23 for the runner-up (placeholder threshold 0.45 — calibrate with `face-recognition/calibrate.py` on separate test photos before trusting it).

### Status / next steps

- ✅ Dashboard (complete caregiver flow)
- ✅ Model benchmarked; dashboard photos → embeddings bridge working
- ⏳ Live recognition inside the dashboard (browser frames → match → cue/TTS)
- ⏳ Unify the CLI demo `run.py` onto the dashboard gallery/DB
- ⏳ Threshold calibration with separate test photos incl. unknown people

Nothing leaves this computer: no accounts, no cloud, no telemetry. Face recognition is **out of scope for the dashboard itself**; embeddings remain sensitive biometric data — consent and deletion controls live in the dashboard.

Smaran is a local-only assistive prototype for people in the early stages of Alzheimer's:
a camera recognises a small, closed set of consented familiar people and shows
a calm reminder (a caregiver-written **Life Card** — name, relationship, memory
cue), staying silent when unsure. See
`Personal_Memory_Cue_Glasses_Master_Context.md` for the full project context.

## Layout

| Folder | What it is |
|---|---|
| `dashboard/` | Flask caregiver dashboard: People/Life Cards, consent, camera capture, enrolment photos, voice greetings, reminders settings, privacy controls |
| `face-recognition/` | InsightFace (buffalo_m, CPU) engine: quality gate, cosine matching with margin + multi-frame confirmation, enrolment, calibration, live CLI demo |
| `data/` | **Shared local data** (git-ignored): SQLite DB (`memory_cues.db`), per-person folders `data/<name>/{photos,pfp,voices}`, settings |

Enrolment is automatic end-to-end: adding a person in the dashboard (with
consent + photos) embeds them via `dashboard_bridge.py` into the shared DB
(`embeddings` table) — no separate embedding step. `run.py --dashboard`
then recognises them and reloads the gallery live when the dashboard
changes. The bridge command below remains only for manual re-enrolment.

## Run the dashboard

```bash
./run.sh        # from the repo root (uses .venv, bootstraps if needed)
```

Open **http://127.0.0.1:5000**. See `dashboard/README.md` for details.

## Face recognition

```bash
.venv/bin/pip install -r face-recognition/requirements.txt

# 1. Benchmark first (detect+embed latency/RAM on this laptop)
cd face-recognition && ../.venv/bin/python benchmark.py --image ../data/<person>/photos/<photo>.png

# 2. Embeddings: AUTOMATIC from the dashboard (add person + consent + photos).
#    Manual re-enrolment/backfill only:
../.venv/bin/python dashboard_bridge.py

# 3. Live CLI demo on the dashboard gallery (auto-embeddings, live reload)
../.venv/bin/python run.py --dashboard --debug
#    ...or its own enrolment DB (webcam window):
../.venv/bin/python run.py --debug
```

**Measured on this laptop** (Intel i5-6300U, buffalo_m CPU, still photo):
~255 ms median detect+embed (≈3.9 checks/sec), ~670 MB peak RAM.
Bridge enrolment of the current dashboard photos: 3 people × 5 photos → 15
embeddings, all photos usable; held-out matches scored 0.90–0.98 vs 0.13–0.23
for the runner-up (placeholder threshold 0.45 — calibrate with
`face-recognition/calibrate.py` on separate test photos before trusting it).

## Status / next steps

- ✅ Dashboard (complete caregiver flow)
- ✅ Model benchmarked; dashboard photos → embeddings bridge working
- ✅ Automatic enrolment: dashboard add/consent/photos → embeddings, no manual bridge step
- ✅ CLI demo on the dashboard gallery (`run.py --dashboard`, live gallery reload)
- ⏳ Live recognition inside the dashboard (browser frames → match → cue/TTS)
- ⏳ Threshold calibration with separate test photos incl. unknown people

Nothing leaves this computer: no accounts, no cloud, no telemetry. Live
recognition runs in `face-recognition/`; embeddings remain sensitive
biometric data — consent (which gates and revokes enrolment) and deletion
controls live in the dashboard.
