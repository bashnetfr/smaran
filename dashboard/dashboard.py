from __future__ import annotations

import html
import mimetypes
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from datetime import date
from pathlib import Path

from bootstrap import ensure_venv

ensure_venv(Path(__file__))

from flask import (
    Flask,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

import database as db
import face_embedding
import live_check

_HERE = Path(__file__).resolve().parent
# Repo root when running from dashboard/; data/ is shared at the root.
BASE_DIR = _HERE.parent if _HERE.name == "dashboard" else _HERE
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", BASE_DIR / "data"))
# Legacy flat locations, kept only as migration/serving fallbacks. They are
# intentionally not created any more: every file now lives directly inside
# data/<person name>/.
PHOTO_DIR = DATA_DIR / "photos"
ENROLMENT_DIR = DATA_DIR / "enrolment"
VOICE_DIR = DATA_DIR / "voices"

ALLOWED_PHOTO_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
ALLOWED_AUDIO_EXTENSIONS = {"webm", "ogg", "oga", "wav", "mp3", "m4a", "mp4", "aac"}
CAMERA_INDEX = int(os.environ.get("CAMERA_INDEX", "0"))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "DASHBOARD_SECRET", "local-dev-only-change-me"
)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB uploads

LANGUAGES = ["English", "Spanish", "French", "German", "Arabic", "Mandarin", "Hindi"]
CUE_LEVELS = {
    1: "Level 1",
    2: "Level 2",
    3: "Level 3",
}
CUE_DESCRIPTIONS = {
    1: "Name only",
    2: "Name and relationship",
    3: "Name, relationship and memory cue",
}
CONSENT_STATUSES = ["pending", "granted", "declined", "withdrawn"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def person_photo_filename(person) -> str | None:
    value = person["photo_path"] if "photo_path" in person.keys() else None
    return value or None


def avatar_svg(name: str) -> str:
    """Fallback avatar with the person's initial, so images never break."""
    initial = html.escape((name or "?").strip()[:1].upper() or "?")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<rect width="128" height="128" rx="64" fill="#DDEFEC"/>
<text x="50%" y="50%" dy=".35em" text-anchor="middle" fill="#1F6F6B"
 font-family="Inter, Arial, sans-serif" font-size="52" font-weight="700">{initial}</text>
</svg>"""


def _save_upload(
    upload, directory: Path, allowed: set[str], error_message: str
) -> str | None:
    if upload is None or not upload.filename:
        return None
    filename = secure_filename(upload.filename)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in allowed:
        raise ValueError(error_message)
    new_name = f"{uuid.uuid4().hex}.{extension}"
    upload.save(directory / new_name)
    return new_name


def save_photo(upload, directory: Path = PHOTO_DIR) -> str | None:
    """Save a validated image upload and return the generated filename."""
    return _save_upload(
        upload,
        directory,
        ALLOWED_PHOTO_EXTENSIONS,
        "Photo must be a PNG, JPG, JPEG, or WEBP file.",
    )


def _transcode_to_mp3(source: Path, destination: Path) -> bool:
    """Convert an audio file to MP3 with ffmpeg. False if unavailable/fails."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    try:
        result = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(source),
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "128k",
                str(destination),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return (
        result.returncode == 0
        and destination.is_file()
        and destination.stat().st_size > 0
    )


def save_audio(upload, directory: Path = VOICE_DIR) -> str:
    """Save a voice greeting as an .mp3 file and return its filename.

    Browser recordings arrive as WebM/MP4 (MediaRecorder cannot encode MP3),
    so they are transcoded with ffmpeg. MP3 uploads are stored directly.
    Raises ValueError when no usable audio was received.
    """
    if upload is None or not upload.filename:
        raise ValueError("No audio was received.")
    filename = secure_filename(upload.filename)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError("Audio must be a WEBM, OGG, WAV, MP3, M4A, or MP4 file.")
    directory.mkdir(parents=True, exist_ok=True)
    mp3_name = f"{uuid.uuid4().hex}.mp3"
    destination = directory / mp3_name
    if extension == "mp3":
        upload.save(destination)
        return mp3_name
    fd, temp_name = tempfile.mkstemp(dir=directory, suffix=f".{extension}")
    try:
        with os.fdopen(fd, "wb") as handle:
            upload.save(handle)
        if not _transcode_to_mp3(Path(temp_name), destination):
            destination.unlink(missing_ok=True)
            raise ValueError(
                "Could not convert the audio to MP3. Install ffmpeg on this "
                "computer, or upload an .mp3 file."
            )
    finally:
        Path(temp_name).unlink(missing_ok=True)
    return mp3_name


# ---------------------------------------------------------------------------
# Per-person folders under data/
#
# Layout:  data/<Preferred Name>/photos/   enrolment + camera captures
#          data/<Preferred Name>/pfp/      Life Card profile picture
#          data/<Preferred Name>/voices/   voice greeting (always .mp3)
#
# The database stores paths relative to data/, e.g. "hardik/photos/<uuid>.png".
# Earlier layouts (flat data/enrolment|photos|voices/, and files directly in
# data/<name>/) are still found as serving fallbacks and are migrated into
# the categorized subfolders on startup.
# ---------------------------------------------------------------------------

RESERVED_DATA_NAMES = {"photos", "enrolment", "voices"}


def _sanitize_person_folder(name: str | None, person_id: int | None = None) -> str:
    """Folder segment for a preferred name, kept readable and path-safe."""
    raw = (name or "").strip().replace("\\", "/")
    parts = [
        part.strip() for part in raw.split("/") if part.strip() not in ("", ".", "..")
    ]
    raw = "-".join(parts)
    raw = "".join(character for character in raw if ord(character) >= 32).strip()
    raw = raw.strip(" .")
    if not raw or raw.lower() in RESERVED_DATA_NAMES or raw.lower() == "memory_cues.db":
        raw = f"person-{person_id}" if person_id else "person"
    return raw[:80].rstrip(" .") or (f"person-{person_id}" if person_id else "person")


def _folder_from_rel(relative: str | None) -> str | None:
    if relative and "/" in relative:
        segment = relative.split("/", 1)[0]
        if segment and segment not in (".", ".."):
            return segment
    return None


def _person_segment_from_refs(person) -> str | None:
    """Actual on-disk folder segment implied by a person's stored paths."""
    if person is None:
        return None
    keys = person.keys()
    for field in ("photo_path", "voice_path"):
        if field in keys:
            segment = _folder_from_rel(person[field])
            if segment:
                return segment
    if "id" in keys:
        for enrolment in db.list_enrolment_photos(person["id"]):
            segment = _folder_from_rel(enrolment["filename"])
            if segment:
                return segment
    return None


def unique_person_folder(
    name: str | None,
    person_id: int | None = None,
    own_segment: str | None = None,
) -> str:
    """Preferred-name folder, suffixed only when another person/folder uses it."""
    base = _sanitize_person_folder(name, person_id)
    taken: set[str] = set()
    for other in db.list_people():
        if person_id is not None and other["id"] == person_id:
            continue
        segment = _person_segment_from_refs(other) or _sanitize_person_folder(
            other["preferred_name"], other["id"]
        )
        taken.add(segment.lower())

    def _free(candidate: str) -> bool:
        if candidate.lower() in taken:
            return False
        if candidate != own_segment:
            existing = DATA_DIR / candidate
            # An existing folder with files belongs to somebody else; an
            # empty one (e.g. just created for this person) may be adopted.
            if existing.is_dir() and any(
                path.is_file() for path in existing.rglob("*")
            ):
                return False
            if existing.exists() and not existing.is_dir():
                return False
        return True

    if _free(base):
        return base
    candidate = f"{base}-{person_id}" if person_id else base
    counter = 2
    while not _free(candidate):
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


def person_folder_segment(person) -> str:
    """The folder segment belonging to this person (existing refs win)."""
    actual = _person_segment_from_refs(person)
    if actual:
        return actual
    return unique_person_folder(person["preferred_name"], person["id"])


def person_dir(person) -> Path:
    """The person's data/<name>/ folder, created if it does not exist yet."""
    directory = DATA_DIR / person_folder_segment(person)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def person_subdir(person, subfolder: str) -> Path:
    """A categorized subfolder (photos/pfp/voices) inside the person's folder."""
    directory = DATA_DIR / person_folder_segment(person) / subfolder
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def ensure_person_folders(person) -> None:
    """Make sure the person's folder and categorized subfolders exist."""
    person_dir(person)
    for subfolder in ("photos", "pfp", "voices"):
        person_subdir(person, subfolder)


def _data_candidates(
    relative: str | None, person=None, subfolder: str | None = None
) -> list[Path]:
    """Possible on-disk locations for a stored path, newest layout first."""
    if not relative:
        return []
    basename = relative.rsplit("/", 1)[-1]
    candidates = [DATA_DIR / relative]
    if person is not None and subfolder:
        candidates.append(
            DATA_DIR / person_folder_segment(person) / subfolder / basename
        )
    if person is not None:
        candidates.append(DATA_DIR / person_folder_segment(person) / basename)
    if "/" not in relative:
        candidates.extend(
            [ENROLMENT_DIR / relative, PHOTO_DIR / relative, VOICE_DIR / relative]
        )
    unique: list[Path] = []
    for candidate in candidates:
        if candidate not in unique:
            unique.append(candidate)
    return unique


def _resolve_data_path(
    relative: str | None, person=None, subfolder: str | None = None
) -> Path | None:
    for candidate in _data_candidates(relative, person, subfolder):
        if candidate.is_file():
            return candidate
    return None


def _prune_empty_parents(path: Path) -> None:
    parent = path.parent
    while parent != DATA_DIR and DATA_DIR in parent.parents:
        try:
            parent.rmdir()
        except OSError:
            break
        parent = parent.parent


def remove_data_file(relative: str | None) -> None:
    """Delete a file referenced by a data-relative path (or legacy basename)."""
    if not relative:
        return
    target = _resolve_data_path(relative) or (DATA_DIR / relative)
    try:
        if target.is_file() and DATA_DIR in target.resolve().parents:
            target.unlink()
            _prune_empty_parents(target)
    except OSError:
        pass


def remove_photo(filename: str | None) -> None:
    """Remove a standalone profile-picture file.

    A profile picture promoted from the enrolment gallery is referenced by an
    enrolment row, so it is kept here and only deleted with that gallery photo
    (or when the whole person/folder is deleted).
    """
    if not filename or "/photos/" in filename:
        return
    if db.enrolment_filename_exists(filename):
        return
    remove_data_file(filename)


def remove_enrolment_photo(filename: str | None) -> None:
    remove_data_file(filename)


def remove_voice(filename: str | None) -> None:
    remove_data_file(filename)


def remove_person_folder(person) -> None:
    """Delete the person's whole data/<name>/ folder tree."""
    segment = _person_segment_from_refs(person) or _sanitize_person_folder(
        person["preferred_name"], person["id"]
    )
    if segment.lower() in RESERVED_DATA_NAMES:
        return
    target = DATA_DIR / segment
    if target.parent == DATA_DIR and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)


def existing_enrolment_photos(person_id: int) -> list:
    """Enrolment rows whose image file still exists on disk."""
    person = db.get_person(person_id)
    photos = []
    for row in db.list_enrolment_photos(person_id):
        candidates = _data_candidates(row["filename"], person, "photos")
        if any(candidate.is_file() for candidate in candidates):
            photos.append(row)
    return photos


def _migrate_legacy_layout() -> None:
    """Categorize every file into data/<name>/photos|pfp|voices/.

    Handles both earlier layouts: flat data/photos|enrolment|voices/ files and
    files directly inside data/<name>/. Voice greetings are also converted
    to .mp3. Idempotent: paths already categorized (and already .mp3 for
    voice) are untouched.
    """
    people = sorted(db.list_people(), key=lambda row: row["id"])
    for person in people:
        segment = _person_segment_from_refs(person) or unique_person_folder(
            person["preferred_name"], person["id"]
        )
        mapping: dict[str, str] = {}

        def _categorize(
            stored: str, subfolder: str, legacy_dirs: tuple[Path, ...]
        ) -> str:
            """Move one stored file into its categorized subfolder; return new path."""
            basename = stored.rsplit("/", 1)[-1]
            new_relative = f"{segment}/{subfolder}/{basename}"
            if stored == new_relative:
                return new_relative
            source = DATA_DIR / stored
            if not source.is_file():
                for legacy_dir in legacy_dirs:
                    candidate = legacy_dir / basename
                    if candidate.is_file():
                        source = candidate
                        break
            if source.is_file():
                destination = DATA_DIR / new_relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                if source.resolve() != destination.resolve():
                    source.rename(destination)
            return new_relative

        for enrolment in db.list_enrolment_photos(person["id"]):
            new_relative = _categorize(
                enrolment["filename"], "photos", (ENROLMENT_DIR,)
            )
            if new_relative != enrolment["filename"]:
                db.update_enrolment_photo_filename(enrolment["id"], new_relative)
            mapping[enrolment["filename"]] = new_relative
            mapping[enrolment["filename"].rsplit("/", 1)[-1]] = new_relative

        photo = person_photo_filename(person)
        if photo:
            new_photo = mapping.get(photo) or _categorize(
                photo, "pfp", (PHOTO_DIR, ENROLMENT_DIR)
            )
            if new_photo != photo:
                db.set_person_photo(person["id"], new_photo)

        fresh = db.get_person(person["id"])
        voice = _person_voice_filename(fresh) if fresh is not None else None
        if voice:
            new_voice = _categorize(voice, "voices", (VOICE_DIR,))
            if not new_voice.lower().endswith(".mp3"):
                source = DATA_DIR / new_voice
                if source.is_file():
                    stem = new_voice.rsplit("/", 1)[-1].rsplit(".", 1)[0]
                    destination = DATA_DIR / segment / "voices" / f"{stem}.mp3"
                    if _transcode_to_mp3(source, destination):
                        source.unlink(missing_ok=True)
                        new_voice = f"{segment}/voices/{stem}.mp3"
            if new_voice != voice:
                db.set_person_voice(
                    person["id"],
                    new_voice,
                    bool(fresh["voice_enabled"]) if fresh else False,
                )


def rename_person_folder(old_person, new_name: str) -> None:
    """Rename data/<old name>/ to the new preferred name and rewrite DB paths."""
    person_id = old_person["id"]
    old_segment = _person_segment_from_refs(old_person) or _sanitize_person_folder(
        old_person["preferred_name"], person_id
    )
    new_segment = unique_person_folder(new_name, person_id, own_segment=old_segment)
    if new_segment == old_segment:
        return

    old_dir = DATA_DIR / old_segment
    new_dir = DATA_DIR / new_segment
    counter = 2
    while new_dir.exists() and new_dir != old_dir:
        new_segment = f"{new_segment}-{counter}"
        new_dir = DATA_DIR / new_segment
        counter += 1
    if old_dir.is_dir():
        old_dir.rename(new_dir)

    current = db.get_person(person_id)
    if current is None:
        return
    prefix = old_segment + "/"
    photo = person_photo_filename(current)
    if photo and photo.startswith(prefix):
        db.set_person_photo(person_id, new_segment + photo[len(old_segment) :])
    voice = _person_voice_filename(current)
    if voice and voice.startswith(prefix):
        db.set_person_voice(
            person_id,
            new_segment + voice[len(old_segment) :],
            bool(current["voice_enabled"]),
        )
    for enrolment in db.list_enrolment_photos(person_id):
        filename = enrolment["filename"]
        if filename.startswith(prefix):
            db.update_enrolment_photo_filename(
                enrolment["id"], new_segment + filename[len(old_segment) :]
            )


def _flash_recognition(status: dict) -> None:
    """One caregiver-friendly flash line about face-model enrolment."""
    if not status or status.get("state") == "missing":
        return
    state = status.get("state")
    message = status.get("message") or face_embedding.message_for_state(
        state or "not_enrolled"
    )
    category = (
        "success"
        if state == "ready"
        else "error" if state in ("failed", "no_usable_faces") else "info"
    )
    flash(message, category)


def _embed_and_flash(person_id: int) -> dict:
    """Re-embed one person now (sync) and flash the outcome."""
    status = face_embedding.embed_now(person_id)
    _flash_recognition(status)
    return status


@app.context_processor
def inject_globals():
    return {
        "languages": LANGUAGES,
        "cue_levels": CUE_LEVELS,
        "cue_descriptions": CUE_DESCRIPTIONS,
        "consent_statuses": CONSENT_STATUSES,
        "today": date.today().isoformat(),
    }


def _person_form_payload(
    existing_photo: str | None = None, person=None
) -> tuple[dict, str | None, str | None]:
    """Build a person payload and work out photo add/remove actions.

    A newly uploaded profile picture is saved under
    data/<person folder>/pfp/; the payload then stores that data-relative
    path (e.g. "hardik/pfp/<uuid>.png").
    """
    payload = {
        "preferred_name": request.form.get("preferred_name", ""),
        "full_name": request.form.get("full_name", ""),
        "relationship": request.form.get("relationship", ""),
        "memory_cue": request.form.get("memory_cue", ""),
        "last_visit_note": request.form.get("last_visit_note", ""),
        "cue_level": request.form.get("cue_level", 1),
        "voice_enabled": request.form.get("voice_enabled") == "on",
        "voice_path": request.form.get("voice_path", ""),
        "language": request.form.get("language", "English"),
        "cooldown_override": request.form.get("cooldown_override", ""),
        "consent_status": request.form.get("consent_status", "pending"),
        "consent_recorded_by": request.form.get("consent_recorded_by", ""),
        "consent_date": request.form.get("consent_date", ""),
        "caregiver_consent": request.form.get("caregiver_consent") == "on",
        "photo_consent": request.form.get("photo_consent") == "on",
        "photo_path": existing_photo,
        "active": request.form.get("active") == "on",
    }
    # The Life Card form no longer edits the voice clip path: preserve the
    # stored clip on save instead of erasing it.
    if "voice_path" not in request.form and person is not None:
        payload["voice_path"] = (
            person["voice_path"] if "voice_path" in person.keys() else ""
        )
    # Consent lives on its own tab/form: preserve it when the Life Card
    # editor (which no longer carries those fields) is saved.
    if "consent_status" not in request.form and person is not None:
        for field in (
            "consent_status",
            "consent_recorded_by",
            "caregiver_consent",
            "photo_consent",
        ):
            if field in person.keys():
                payload[field] = person[field]

    upload = request.files.get("photo")
    new_photo = None
    if upload is not None and upload.filename:
        if person is not None:
            segment = person_folder_segment(person)
        else:
            segment = unique_person_folder(payload["preferred_name"])
        pfp_dir = DATA_DIR / segment / "pfp"
        pfp_dir.mkdir(parents=True, exist_ok=True)
        saved_name = save_photo(upload, pfp_dir)
        if saved_name:
            new_photo = f"{segment}/pfp/{saved_name}"
    old_photo_to_remove = None
    if new_photo:
        payload["photo_path"] = new_photo
        old_photo_to_remove = existing_photo
    elif request.form.get("remove_photo") == "on":
        payload["photo_path"] = None
        old_photo_to_remove = existing_photo

    return payload, new_photo, old_photo_to_remove


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return redirect(url_for("people"))


@app.route("/people")
def people():
    """People list only; a person's Life Card lives on its own page."""
    return render_template(
        "people.html",
        active_page="people",
        people=db.list_people(),
        stats=db.get_stats(),
        settings=db.get_settings(),
        embedding_counts=db.embedding_counts(),
    )


@app.route("/people/<int:person_id>/life-card")
def life_card(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
        return redirect(url_for("people"))
    ensure_person_folders(person)
    recognition = face_embedding.status_for(person_id)
    return render_template(
        "life_card.html",
        active_page="people",
        people=db.list_people(),
        selected=person,
        enrolment_photos=existing_enrolment_photos(person_id),
        stats=db.get_stats(),
        settings=db.get_settings(),
        embedding_count=recognition["embeddings_count"],
        recognition_status=recognition,
    )


@app.route("/people/new", methods=["GET", "POST"])
def add_person():
    if request.method == "POST":
        new_photo = None
        try:
            payload, new_photo, _ = _person_form_payload()
            person_id = db.create_person(payload)
        except ValueError as error:
            remove_photo(new_photo)
            flash(str(error), "error")
        else:
            created = db.get_person(person_id)
            if created is not None:
                ensure_person_folders(created)
            flash(f"{payload['preferred_name']} was added.", "success")
            # Automatic face-model enrolment: embed the profile photo now
            # when consent was granted; otherwise explain what is waiting.
            _embed_and_flash(person_id)
            # Land on the people list only; the profile opens on card click.
            return redirect(url_for("people"))
    return render_template(
        "person_new.html",
        active_page="people",
        settings=db.get_settings(),
    )


def _next_section_anchor(cue_level, current: str) -> str:
    """Next vertical tab after `current` (wraps around at the end)."""
    order = ["life-card", "consent", "camera", "photos"]
    if int(cue_level or 1) >= 2:
        order.append("voice")
    try:
        index = order.index(current)
    except ValueError:
        return order[0]
    return order[(index + 1) % len(order)]


def _redirect_next_section(person_id: int, cue_level, current: str):
    return redirect(
        url_for(
            "life_card",
            person_id=person_id,
            _anchor=_next_section_anchor(cue_level, current),
        )
    )


@app.route("/people/<int:person_id>/save", methods=["POST"])
def save_person(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
        return redirect(url_for("people"))

    try:
        new_photo = None
        payload, new_photo, old_photo = _person_form_payload(
            person_photo_filename(person), person
        )
        db.update_person(person_id, payload)
    except ValueError as error:
        remove_photo(new_photo)
        flash(str(error), "error")
    else:
        remove_photo(old_photo)
        rename_person_folder(person, payload["preferred_name"])
        flash(f"{payload['preferred_name']}'s Life Card was saved.", "success")
        # A changed profile photo is a face-model source: re-embed so the
        # model matches the photo now on the Life Card. Name/cue-only
        # edits don't need it (embeddings are keyed by person id).
        if new_photo or old_photo:
            _embed_and_flash(person_id)
        # Saved: advance to the next vertical tab.
        return _redirect_next_section(person_id, payload["cue_level"], "life-card")
    return redirect(url_for("life_card", person_id=person_id, _anchor="life-card"))


@app.route("/people/<int:person_id>/consent", methods=["POST"])
def save_consent(person_id: int):
    """Save only the consent fields from the Consent tab."""
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
        return redirect(url_for("people"))
    data = {key: person[key] for key in person.keys()}
    data.update(
        {
            "consent_status": request.form.get("consent_status", "pending"),
            "consent_recorded_by": request.form.get("consent_recorded_by", ""),
            "caregiver_consent": request.form.get("caregiver_consent") == "on",
            "photo_consent": request.form.get("photo_consent") == "on",
        }
    )
    db.update_person(person_id, data)
    flash("Consent saved.", "success")
    fresh = db.get_person(person_id)
    if fresh is not None and fresh["consent_status"] == "granted":
        # Consent now allows enrolment: embed existing photos right away,
        # no separate embedding step for the caregiver.
        _embed_and_flash(person_id)
    else:
        # Consent withdrawn/pending: face embeddings must not be kept.
        had_embeddings = db.count_embeddings(person_id)
        face_embedding.clear_embeddings(person_id)
        if had_embeddings:
            flash(
                f"Removed {had_embeddings} face-model embedding(s) "
                "because consent is not granted.",
                "info",
            )
    # Saved: advance to the next vertical tab (Camera).
    return _redirect_next_section(person_id, person["cue_level"], "consent")


@app.route("/people/<int:person_id>")
def person_detail(person_id: int):
    return redirect(url_for("life_card", person_id=person_id))


@app.route("/people/<int:person_id>/toggle", methods=["POST"])
def toggle_person(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
    else:
        db.set_person_active(person_id, not bool(person["active"]))
        flash(
            f"{person['preferred_name']} "
            + ("paused." if person["active"] else "resumed."),
            "success",
        )
        # Resuming someone who was never embedded (e.g. photos added while
        # paused/pending): enrol them now so recognition works at once.
        # Pausing needs no embedding change — the recogniser filters
        # inactive people out of its gallery.
        if not person["active"]:
            fresh = db.get_person(person_id)
            if (
                fresh is not None
                and fresh["consent_status"] == "granted"
                and db.count_embeddings(person_id) == 0
                and face_embedding.has_embedding_source(fresh)
            ):
                _embed_and_flash(person_id)
    return redirect(request.referrer or url_for("life_card", person_id=person_id))


@app.route("/people/<int:person_id>/delete", methods=["POST"])
def delete_person(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
        return redirect(url_for("people"))
    for enrolment in db.list_enrolment_photos(person_id):
        remove_enrolment_photo(enrolment["filename"])
    remove_voice(person["voice_path"] if "voice_path" in person.keys() else None)
    remove_photo(person_photo_filename(person))
    remove_person_folder(person)
    db.delete_person(person_id)  # cascades to enrolment photos + embeddings
    face_embedding.forget_person(person_id)
    flash(f"{person['preferred_name']} and their Life Card were deleted.", "success")
    return redirect(url_for("people"))


@app.route("/photo/<int:person_id>")
def photo(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        abort(404)
    filename = person_photo_filename(person)
    if filename:
        for subfolder in ("pfp", "photos"):
            target = _resolve_data_path(filename, person, subfolder)
            if target is not None:
                # URL never changes when the pfp is replaced, so never cache
                # it long: the browser must show the newly uploaded picture.
                return send_from_directory(target.parent, target.name, max_age=0)
    return Response(avatar_svg(person["preferred_name"]), mimetype="image/svg+xml")


@app.route("/avatar/<name>")
def avatar(name: str):
    return Response(avatar_svg(name), mimetype="image/svg+xml")


# ---------------------------------------------------------------------------
# Enrolment photos (kept locally for future face-model training)
# ---------------------------------------------------------------------------


def _store_enrolment_photo(person_id: int, upload) -> int | None:
    person = db.get_person(person_id)
    if person is None:
        return None
    segment = person_folder_segment(person)
    directory = person_subdir(person, "photos")
    filename = save_photo(upload, directory)
    if not filename:
        return None
    relative = f"{segment}/photos/{filename}"
    try:
        return db.add_enrolment_photo(person_id, relative)
    except Exception:
        remove_enrolment_photo(relative)
        raise


@app.route("/people/<int:person_id>/photos", methods=["POST"])
def upload_enrolment_photos(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
        return redirect(url_for("people"))

    destination = url_for("life_card", person_id=person_id, _anchor="photos")
    next_destination = url_for(
        "life_card",
        person_id=person_id,
        _anchor=_next_section_anchor(person["cue_level"], "photos"),
    )
    upload_succeeded = False

    segment = person_folder_segment(person)
    directory = person_subdir(person, "photos")
    saved: list[tuple[int, str]] = []
    try:
        for upload in request.files.getlist("photos"):
            filename = save_photo(upload, directory)
            if filename:
                relative = f"{segment}/photos/{filename}"
                photo_id = db.add_enrolment_photo(person_id, relative)
                saved.append((photo_id, relative))
    except ValueError as error:
        for _, relative in saved:
            remove_enrolment_photo(relative)
        flash(str(error), "error")
    else:
        if saved:
            upload_succeeded = True
            # Enrolment uploads never change the profile picture; that is set
            # only via the Life Card editor upload or the gallery star (★).
            flash(
                f"{len(saved)} photo(s) uploaded to data/{segment}/photos/.", "success"
            )
            # Automatic enrolment: usable photos join the face model now
            # (when consent is granted); unusable ones are reported.
            _embed_and_flash(person_id)
        else:
            flash("Choose at least one image to upload.", "error")
    # Saved uploads advance to the next tab; failures stay on Photos.
    return redirect(next_destination if upload_succeeded else destination)


@app.route("/people/<int:person_id>/photos/capture", methods=["POST"])
def capture_enrolment_photo(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        return jsonify(ok=False, error="Person not found."), 404
    try:
        photo_id = _store_enrolment_photo(person_id, request.files.get("photo"))
    except ValueError as error:
        return jsonify(ok=False, error=str(error)), 400
    if photo_id is None:
        return jsonify(ok=False, error="No image was received."), 400

    photo_row = db.get_enrolment_photo(photo_id)
    filename = photo_row["filename"]
    # Captures are enrolment photos only; they never become the profile
    # picture automatically (use the editor upload or the gallery ★).
    # Face-model embedding runs on the coalescing background worker so a
    # burst of captures triggers one bridge run, not one per photo; the
    # page polls /recognition for the outcome.
    recognition = face_embedding.request_embedding(person_id)
    # Instant verdict on the frame just saved, from the same quality gate
    # the bridge uses, so the page can say right away whether this capture
    # should enrol (the background embedding above remains the final word).
    quality = None
    saved = _resolve_data_path(filename, person, "photos")
    if saved is not None:
        try:
            result = live_check.analyze(saved.read_bytes())
        except OSError:
            result = None
        if result is not None and result.get("ok"):
            quality = {
                "ready": bool(result.get("ready")),
                "face_count": result.get("face_count"),
                "issues": [issue.get("message") for issue in result.get("issues", [])],
            }
    return jsonify(
        ok=True,
        id=photo_id,
        url=url_for("enrolment_photo", photo_id=photo_id),
        path=f"data/{filename}",
        count=len(existing_enrolment_photos(person_id)),
        recognition=recognition,
        quality=quality,
    )


@app.route("/enrolment/<int:photo_id>")
def enrolment_photo(photo_id: int):
    row = db.get_enrolment_photo(photo_id)
    if row is None:
        abort(404)
    person = db.get_person(row["person_id"])
    target = _resolve_data_path(row["filename"], person, "photos")
    if target is None:
        abort(404)
    return send_from_directory(target.parent, target.name, max_age=86400)


def _photo_action_redirect(person_id: int):
    """Return to the Photos section of the person's Life Card page."""
    return redirect(url_for("life_card", person_id=person_id, _anchor="photos"))


@app.route("/people/<int:person_id>/photos/<int:photo_id>/delete", methods=["POST"])
def delete_enrolment_photo_route(person_id: int, photo_id: int):
    row = db.get_enrolment_photo(photo_id)
    if row is None or row["person_id"] != person_id:
        flash("That photo could not be found.", "error")
        return redirect(url_for("life_card", person_id=person_id, _anchor="photos"))

    person = db.get_person(person_id)
    if person is not None and person_photo_filename(person) == row["filename"]:
        db.set_person_photo(person_id, None)
    remove_enrolment_photo(row["filename"])
    db.delete_enrolment_photo(photo_id)
    flash("Enrolment photo removed.", "success")
    # Sync the face model with the remaining photos so the deleted
    # photo's embedding does not linger.
    _embed_and_flash(person_id)
    return _photo_action_redirect(person_id)


@app.route("/people/<int:person_id>/recognition")
def recognition_status(person_id: int):
    """JSON face-model status, polled by the Life Card page after captures."""
    if db.get_person(person_id) is None:
        return jsonify(ok=False, error="Person not found."), 404
    return jsonify(ok=True, **face_embedding.status_for(person_id))


@app.route("/people/<int:person_id>/photos/<int:photo_id>/primary", methods=["POST"])
def set_primary_photo(person_id: int, photo_id: int):
    row = db.get_enrolment_photo(photo_id)
    if row is None or row["person_id"] != person_id:
        flash("That photo could not be found.", "error")
    else:
        person = db.get_person(person_id)
        old = person_photo_filename(person) if person is not None else None
        db.set_person_photo(person_id, row["filename"])
        if old and old != row["filename"]:
            remove_photo(old)
        flash("Profile photo updated.", "success")
    return _photo_action_redirect(person_id)


# ---------------------------------------------------------------------------
# Voice greeting
# ---------------------------------------------------------------------------


def _person_voice_filename(person) -> str | None:
    value = person["voice_path"] if "voice_path" in person.keys() else None
    return value or None


def _replace_voice(person, upload) -> str:
    if int(person["cue_level"] or 1) < 2:
        raise ValueError(
            "Voice greetings are only available at cue level 2 or above. "
            "Raise the cue level first."
        )
    segment = person_folder_segment(person)
    directory = person_subdir(person, "voices")
    filename = save_audio(upload, directory)
    relative = f"{segment}/voices/{filename}"
    old = _person_voice_filename(person)
    db.set_person_voice(person["id"], relative, True)
    remove_voice(old)
    return relative


@app.route("/people/<int:person_id>/voice", methods=["POST"])
def capture_voice(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        return jsonify(ok=False, error="Person not found."), 404
    try:
        filename = _replace_voice(person, request.files.get("audio"))
    except ValueError as error:
        return jsonify(ok=False, error=str(error)), 400
    return jsonify(
        ok=True, url=url_for("voice", person_id=person_id), filename=filename
    )


@app.route("/people/<int:person_id>/voice/upload", methods=["POST"])
def upload_voice(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
        return redirect(url_for("people"))
    try:
        _replace_voice(person, request.files.get("audio"))
    except ValueError as error:
        flash(str(error), "error")
    else:
        flash("Voice greeting saved.", "success")
        # Saved: advance to the next tab (wraps back to Life Card).
        return _redirect_next_section(person_id, person["cue_level"], "voice")
    return redirect(url_for("life_card", person_id=person_id, _anchor="voice"))


@app.route("/people/<int:person_id>/voice/delete", methods=["POST"])
def delete_voice(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        flash("That person could not be found.", "error")
        return redirect(url_for("people"))
    remove_voice(_person_voice_filename(person))
    db.set_person_voice(person_id, None, False)
    flash("Voice greeting removed.", "success")
    return redirect(url_for("life_card", person_id=person_id, _anchor="voice"))


@app.route("/voice/<int:person_id>")
def voice(person_id: int):
    person = db.get_person(person_id)
    if person is None:
        abort(404)
    filename = _person_voice_filename(person)
    target = _resolve_data_path(filename, person, "voices") if filename else None
    if target is None:
        abort(404)
    extension = filename.rsplit(".", 1)[-1].lower()
    mimetype = (
        {
            "webm": "audio/webm",
            "ogg": "audio/ogg",
            "oga": "audio/ogg",
            "wav": "audio/wav",
            "mp3": "audio/mpeg",
            "m4a": "audio/mp4",
            "mp4": "audio/mp4",
            "aac": "audio/aac",
        }.get(extension)
        or mimetypes.guess_type(filename)[0]
        or "application/octet-stream"
    )
    return send_from_directory(
        target.parent, target.name, mimetype=mimetype, max_age=0, conditional=True
    )


@app.route("/reminders", methods=["GET", "POST"])
def reminders():
    if request.method == "POST":
        db.update_settings(request.form.to_dict())
        flash("Reminder settings saved.", "success")
        return redirect(url_for("reminders"))
    return render_template(
        "settings.html",
        active_page="reminders",
        settings=db.get_settings(),
    )


@app.route("/settings")
def settings_redirect():
    return redirect(url_for("reminders"))


@app.route("/privacy")
def privacy():
    rows = db.list_people()
    return render_template(
        "privacy.html",
        active_page="privacy",
        people=rows,
        stats=db.get_stats(),
        settings=db.get_settings(),
        embedding_counts=db.embedding_counts(),
    )


@app.route("/privacy/delete-all", methods=["POST"])
def delete_all():
    people = db.list_people()
    for person in people:
        for enrolment in db.list_enrolment_photos(person["id"]):
            remove_enrolment_photo(enrolment["filename"])
        remove_voice(person["voice_path"] if "voice_path" in person.keys() else None)
        remove_person_folder(person)
    photos = db.delete_all_people()  # cascades to enrolment photos + embeddings
    for filename in photos:
        remove_photo(filename)
    face_embedding.clear_all_statuses()
    flash(
        "All enrolled people, photos, voice greetings, and face-model embeddings were deleted.",
        "success",
    )
    return redirect(url_for("privacy"))


# ---------------------------------------------------------------------------
# Camera
# ---------------------------------------------------------------------------

_camera_cache = {"checked_at": 0.0, "available": False}


def camera_available(max_age: float = 10.0) -> bool:
    now = time.monotonic()
    if now - _camera_cache["checked_at"] < max_age:
        return bool(_camera_cache["available"])
    available = False
    try:
        import cv2

        capture = cv2.VideoCapture(CAMERA_INDEX)
        available = bool(capture.isOpened())
        capture.release()
    except Exception:
        available = False
    _camera_cache["checked_at"] = now
    _camera_cache["available"] = available
    return available


@app.route("/camera/status")
def camera_status():
    return {"available": camera_available(), "index": CAMERA_INDEX}


@app.route("/camera/analyze", methods=["POST"])
def camera_analyze():
    """Live enrolment-quality verdict for one browser camera frame.

    The page sends throttled JPEG frames (field name ``frame``) while the
    camera is on; the persistent worker in live_check.py answers with face
    boxes plus every reason the frame would be rejected for enrolment, so
    the caregiver can fix framing *before* capturing. Frames are checked
    in memory only and never stored. When the worker is still starting
    (or unavailable), this returns 503 with ``starting``/``error`` so the
    page can show that and keep capture usable.
    """
    upload = request.files.get("frame")
    if upload is None:
        return jsonify(ok=False, available=False, error="No frame was received."), 400
    image = upload.read()
    if not image:
        return jsonify(ok=False, available=False, error="No frame was received."), 400
    if len(image) > 3 * 1024 * 1024:
        return jsonify(ok=False, available=False, error="Frame is too large."), 413

    result = live_check.analyze(image)
    if result is None:
        state = live_check.status()
        return (
            jsonify(
                ok=False,
                available=False,
                starting=bool(state.get("starting")),
                error=state.get("error"),
            ),
            503,
        )
    if not result.get("ok"):
        return (
            jsonify(
                ok=False,
                available=True,
                error=result.get("error") or "Frame could not be checked.",
            ),
            400,
        )
    return jsonify(available=True, **result)


def _placeholder_frame(message: str = "Camera unavailable") -> bytes:
    import cv2
    import numpy as np

    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    frame[:] = (47, 48, 23)  # dark teal (BGR)
    cv2.putText(
        frame,
        message,
        (40, 170),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        (197, 209, 79),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "Connect a webcam to see the live view",
        (40, 210),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (190, 200, 200),
        1,
        cv2.LINE_AA,
    )
    ok, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    return buffer.tobytes() if ok else b""


def _jpeg_frames():
    import cv2

    capture = cv2.VideoCapture(CAMERA_INDEX)
    if not capture.isOpened():
        placeholder = _placeholder_frame()
        while True:
            yield (
                b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + placeholder + b"\r\n"
            )
            time.sleep(1.0)
        return

    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                time.sleep(0.2)
                continue
            ok, buffer = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
            )
            if ok:
                yield (
                    b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                    + buffer.tobytes()
                    + b"\r\n"
                )
            time.sleep(1 / 24)
    finally:
        capture.release()


@app.route("/video_feed")
def video_feed():
    return Response(
        _jpeg_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


def main() -> None:
    db.init_db()
    _migrate_legacy_layout()
    # Backfill in the background: anyone who already has consent + photos
    # but no embeddings (added before auto-enrolment existed) is embedded
    # now — no manual bridge run needed. Non-blocking: the worker thread
    # spawns the bridge subprocess, and the dashboard starts immediately.
    try:
        queued = face_embedding.queue_missing_embeddings()
    except Exception:
        queued = []
    if queued:
        print(
            f"  Face model: embedding {len(queued)} existing person(s) in the background."
        )
    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    port = int(os.environ.get("DASHBOARD_PORT", "5000"))
    debug = os.environ.get("DASHBOARD_DEBUG", "0") == "1"

    print()
    print("  Smaran · Caregiver Dashboard")
    print(f"  Running at: http://{host}:{port}")
    print("  Press CTRL+C to stop.")
    print()
    app.run(host=host, port=port, debug=debug, threaded=True, use_reloader=debug)


if __name__ == "__main__":
    main()
