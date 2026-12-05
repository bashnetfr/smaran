"""SQLite storage for Smaran.

Stores enrolled people (Life Cards), reminder settings, and consent records.
Face embeddings live in the same database; they are generated automatically
from enrolment photos by ``face-recognition/dashboard_bridge.py`` (run as a
subprocess by ``face_embedding``) once consent is granted.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
# Repo root when running from dashboard/; data/ is shared at the root.
BASE_DIR = _HERE.parent if _HERE.name == "dashboard" else _HERE
DATA_DIR = Path(os.environ.get("DASHBOARD_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "memory_cues.db"


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Return a connection with row access by column name."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _ensure_column(connection: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    """Add a column to an existing table if it is missing (simple migration)."""
    existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_db(db_path: Path | str = DB_PATH) -> None:
    """Create tables and default settings if they do not exist."""
    with get_connection(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS people (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                preferred_name TEXT NOT NULL,
                full_name TEXT,
                relationship TEXT,
                memory_cue TEXT,
                last_visit_note TEXT,
                cue_level INTEGER NOT NULL DEFAULT 1,
                voice_enabled INTEGER NOT NULL DEFAULT 0,
                voice_path TEXT,
                language TEXT NOT NULL DEFAULT 'English',
                cooldown_override INTEGER,
                active INTEGER NOT NULL DEFAULT 1,
                consent_status TEXT NOT NULL DEFAULT 'pending',
                consent_recorded_by TEXT,
                consent_date TEXT,
                photo_path TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                default_cue_level INTEGER NOT NULL DEFAULT 1,
                text_size TEXT NOT NULL DEFAULT 'large',
                speech_rate INTEGER NOT NULL DEFAULT 160,
                volume INTEGER NOT NULL DEFAULT 70,
                cooldown_seconds INTEGER NOT NULL DEFAULT 60,
                quiet_mode INTEGER NOT NULL DEFAULT 0,
                language TEXT NOT NULL DEFAULT 'English',
                data_retention_days INTEGER NOT NULL DEFAULT 30,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS enrolment_photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (person_id) REFERENCES people(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER NOT NULL,
                embedding BLOB NOT NULL,
                model_name TEXT NOT NULL,
                FOREIGN KEY (person_id) REFERENCES people(id) ON DELETE CASCADE
            );

            INSERT OR IGNORE INTO settings (id) VALUES (1);
            """
        )
        existing_people_cols = {
            row[1] for row in connection.execute("PRAGMA table_info(people)")
        }
        _ensure_column(connection, "people", "photo_path", "TEXT")
        _ensure_column(connection, "people", "caregiver_consent", "INTEGER NOT NULL DEFAULT 0")
        _ensure_column(connection, "people", "photo_consent", "INTEGER NOT NULL DEFAULT 0")
        if (
            "caregiver_consent" not in existing_people_cols
            or "photo_consent" not in existing_people_cols
        ):
            # Legacy rows already marked granted keep their ticks.
            connection.execute(
                "UPDATE people SET caregiver_consent = 1, photo_consent = 1 "
                "WHERE consent_status = 'granted'"
            )
        connection.commit()


# ---------------------------------------------------------------------------
# People / Life Cards
# ---------------------------------------------------------------------------

PERSON_FIELDS = (
    "preferred_name",
    "full_name",
    "relationship",
    "memory_cue",
    "last_visit_note",
    "cue_level",
    "voice_enabled",
    "voice_path",
    "language",
    "cooldown_override",
    "consent_status",
    "consent_recorded_by",
    "consent_date",
    "caregiver_consent",
    "photo_consent",
    "photo_path",
    "active",
)


def list_people(include_inactive: bool = True) -> list[sqlite3.Row]:
    query = "SELECT * FROM people"
    params: tuple[Any, ...] = ()
    if not include_inactive:
        query += " WHERE active = 1"
    query += " ORDER BY preferred_name COLLATE NOCASE"
    with get_connection() as connection:
        return connection.execute(query, params).fetchall()


def get_person(person_id: int) -> sqlite3.Row | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM people WHERE id = ?", (person_id,)
        ).fetchone()


def _clean_person(data: dict[str, Any]) -> dict[str, Any]:
    """Normalise a person payload before writing to the database."""
    cleaned = {field: data.get(field) for field in PERSON_FIELDS}

    cleaned["preferred_name"] = (cleaned.get("preferred_name") or "").strip()
    if not cleaned["preferred_name"]:
        raise ValueError("Preferred name is required.")

    for field in (
        "full_name",
        "relationship",
        "memory_cue",
        "last_visit_note",
        "voice_path",
        "photo_path",
    ):
        value = cleaned.get(field)
        cleaned[field] = value.strip() if isinstance(value, str) and value.strip() else None

    try:
        cue_level = int(cleaned.get("cue_level") or 1)
    except (TypeError, ValueError):
        cue_level = 1
    cleaned["cue_level"] = min(3, max(1, cue_level))

    # Voice greetings only apply at cue level 2 and above, and are enabled
    # automatically whenever a clip exists (there is no manual toggle).
    cleaned["voice_enabled"] = (
        1 if cleaned.get("voice_path") and cleaned["cue_level"] >= 2 else 0
    )
    cleaned["language"] = (cleaned.get("language") or "English").strip() or "English"

    cooldown = cleaned.get("cooldown_override")
    try:
        cleaned["cooldown_override"] = int(cooldown) if cooldown not in (None, "") else None
    except (TypeError, ValueError):
        cleaned["cooldown_override"] = None

    status = (cleaned.get("consent_status") or "pending").strip().lower()
    cleaned["consent_status"] = status if status in {"pending", "granted", "declined", "withdrawn"} else "pending"
    cleaned["caregiver_consent"] = 1 if cleaned.get("caregiver_consent") else 0
    cleaned["photo_consent"] = 1 if cleaned.get("photo_consent") else 0
    # Granted requires both tickboxes (caregiver + photo consent).
    if cleaned["caregiver_consent"] and cleaned["photo_consent"]:
        cleaned["consent_status"] = "granted"
    elif cleaned["consent_status"] == "granted":
        cleaned["consent_status"] = "pending"
    # The consent date is always the current date.
    cleaned["consent_date"] = date.today().isoformat()

    cleaned["consent_recorded_by"] = (cleaned.get("consent_recorded_by") or "").strip() or None
    cleaned["consent_date"] = (cleaned.get("consent_date") or "").strip() or None

    cleaned["active"] = 1 if cleaned.get("active") else 0

    return cleaned


def create_person(data: dict[str, Any]) -> int:
    cleaned = _clean_person(data)
    columns = ", ".join(cleaned.keys())
    placeholders = ", ".join("?" for _ in cleaned)
    with get_connection() as connection:
        cursor = connection.execute(
            f"INSERT INTO people ({columns}) VALUES ({placeholders})",
            tuple(cleaned.values()),
        )
        connection.commit()
        return int(cursor.lastrowid)


def update_person(person_id: int, data: dict[str, Any]) -> None:
    cleaned = _clean_person(data)
    assignments = ", ".join(f"{field} = ?" for field in cleaned)
    values = tuple(cleaned.values()) + (person_id,)
    with get_connection() as connection:
        connection.execute(
            f"UPDATE people SET {assignments}, updated_at = datetime('now') WHERE id = ?",
            values,
        )
        connection.commit()


def set_person_active(person_id: int, active: bool) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE people SET active = ?, updated_at = datetime('now') WHERE id = ?",
            (1 if active else 0, person_id),
        )
        connection.commit()


def delete_person(person_id: int) -> None:
    """Remove the person and their related local data.

    Embeddings and voice clips live outside this dashboard (face recognition is
    out of scope), but the photo file is removed by the caller using the row's
    photo_path. The caller may also remove the voice clip if present.
    """
    with get_connection() as connection:
        connection.execute("DELETE FROM people WHERE id = ?", (person_id,))
        connection.commit()


def delete_all_people() -> list[str]:
    """Delete every person and return their profile photo paths for cleanup."""
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT photo_path FROM people WHERE photo_path IS NOT NULL AND photo_path != ''"
        ).fetchall()
        connection.execute("DELETE FROM people")
        connection.commit()
    return [row["photo_path"] for row in rows]


def set_person_photo(person_id: int, filename: str | None) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE people SET photo_path = ?, updated_at = datetime('now') WHERE id = ?",
            (filename, person_id),
        )
        connection.commit()


def set_person_voice(person_id: int, filename: str | None, enabled: bool) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE people SET voice_path = ?, voice_enabled = ?, updated_at = datetime('now') WHERE id = ?",
            (filename, 1 if enabled else 0, person_id),
        )
        connection.commit()


# ---------------------------------------------------------------------------
# Enrolment photos (for future face-model training)
# ---------------------------------------------------------------------------

def add_enrolment_photo(person_id: int, filename: str) -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO enrolment_photos (person_id, filename) VALUES (?, ?)",
            (person_id, filename),
        )
        connection.commit()
        return int(cursor.lastrowid)


def list_enrolment_photos(person_id: int) -> list[sqlite3.Row]:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM enrolment_photos WHERE person_id = ? ORDER BY id",
            (person_id,),
        ).fetchall()


def get_enrolment_photo(photo_id: int) -> sqlite3.Row | None:
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM enrolment_photos WHERE id = ?", (photo_id,)
        ).fetchone()


def delete_enrolment_photo(photo_id: int) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM enrolment_photos WHERE id = ?", (photo_id,))
        connection.commit()


def update_enrolment_photo_filename(photo_id: int, filename: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE enrolment_photos SET filename = ? WHERE id = ?",
            (filename, photo_id),
        )
        connection.commit()


def add_embeddings(person_id: int, embeddings: list[bytes], model_name: str = "buffalo_m") -> int:
    """Store unit-vector embeddings (float32 bytes) for a person."""
    with get_connection() as connection:
        connection.executemany(
            "INSERT INTO embeddings (person_id, embedding, model_name) VALUES (?, ?, ?)",
            [(person_id, embedding, model_name) for embedding in embeddings],
        )
        connection.commit()
    return len(embeddings)


def replace_embeddings(
    person_id: int, embeddings: list[bytes], model_name: str = "buffalo_m"
) -> int:
    """Atomically replace a person's embeddings (single transaction).

    The recogniser reloads the gallery live from this table, so it must
    never observe the momentarily-empty state between a delete and an
    insert.
    """
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM embeddings WHERE person_id = ? AND model_name = ?",
            (person_id, model_name),
        )
        connection.executemany(
            "INSERT INTO embeddings (person_id, embedding, model_name) VALUES (?, ?, ?)",
            [(person_id, embedding, model_name) for embedding in embeddings],
        )
        connection.commit()
    return len(embeddings)


def delete_embeddings(person_id: int, model_name: str = "buffalo_m") -> None:
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM embeddings WHERE person_id = ? AND model_name = ?",
            (person_id, model_name),
        )
        connection.commit()


def list_embeddings(
    person_id: int | None = None, model_name: str = "buffalo_m"
) -> list[sqlite3.Row]:
    query = "SELECT * FROM embeddings WHERE model_name = ?"
    params: tuple[Any, ...] = (model_name,)
    if person_id is not None:
        query += " AND person_id = ? ORDER BY id"
        params = (model_name, person_id)
    else:
        query += " ORDER BY person_id, id"
    with get_connection() as connection:
        return connection.execute(query, params).fetchall()


def count_embeddings(
    person_id: int | None = None, model_name: str = "buffalo_m"
) -> int:
    """Number of stored embeddings, for one person or overall."""
    with get_connection() as connection:
        if person_id is None:
            row = connection.execute(
                "SELECT COUNT(*) FROM embeddings WHERE model_name = ?", (model_name,)
            ).fetchone()
        else:
            row = connection.execute(
                "SELECT COUNT(*) FROM embeddings WHERE model_name = ? AND person_id = ?",
                (model_name, person_id),
            ).fetchone()
        return int(row[0]) if row else 0


def embedding_counts(model_name: str = "buffalo_m") -> dict[int, int]:
    """{person_id: embedding count} for every person with >= 1 embedding."""
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT person_id, COUNT(*) AS n FROM embeddings WHERE model_name = ?"
            " GROUP BY person_id",
            (model_name,),
        ).fetchall()
        return {int(row["person_id"]): int(row["n"]) for row in rows}


def enrolment_filename_exists(filename: str) -> bool:
    """True if any enrolment row references this file (exact path or basename)."""
    basename = filename.rsplit("/", 1)[-1]
    with get_connection() as connection:
        row = connection.execute(
            "SELECT 1 FROM enrolment_photos WHERE filename = ? OR filename LIKE ? LIMIT 1",
            (filename, "%/" + basename),
        ).fetchone()
    return row is not None


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

SETTINGS_FIELDS = (
    "default_cue_level",
    "text_size",
    "speech_rate",
    "volume",
    "cooldown_seconds",
    "quiet_mode",
    "language",
    "data_retention_days",
)


def get_settings() -> sqlite3.Row:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        if row is None:
            connection.execute("INSERT OR IGNORE INTO settings (id) VALUES (1)")
            connection.commit()
            row = connection.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        return row


def update_settings(data: dict[str, Any]) -> None:
    def as_int(field: str, default: int, low: int | None = None, high: int | None = None) -> int:
        try:
            value = int(data.get(field, default))
        except (TypeError, ValueError):
            value = default
        if low is not None:
            value = max(low, value)
        if high is not None:
            value = min(high, value)
        return value

    default_cue_level = as_int("default_cue_level", 1, 1, 3)
    speech_rate = as_int("speech_rate", 160, 60, 320)
    volume = as_int("volume", 70, 0, 100)
    cooldown_seconds = as_int("cooldown_seconds", 60, 5, 3600)
    data_retention_days = as_int("data_retention_days", 30, 1, 3650)

    text_size = (data.get("text_size") or "large").strip().lower()
    if text_size not in {"normal", "large", "extra-large"}:
        text_size = "large"

    language = (data.get("language") or "English").strip() or "English"
    quiet_mode = 1 if data.get("quiet_mode") else 0

    with get_connection() as connection:
        connection.execute(
            """
            UPDATE settings
               SET default_cue_level = ?,
                   text_size = ?,
                   speech_rate = ?,
                   volume = ?,
                   cooldown_seconds = ?,
                   quiet_mode = ?,
                   language = ?,
                   data_retention_days = ?,
                   updated_at = datetime('now')
             WHERE id = 1
            """,
            (
                default_cue_level,
                text_size,
                speech_rate,
                volume,
                cooldown_seconds,
                quiet_mode,
                language,
                data_retention_days,
            ),
        )
        connection.commit()


# ---------------------------------------------------------------------------
# Summary helpers for the overview page
# ---------------------------------------------------------------------------

def get_stats() -> dict[str, int]:
    with get_connection() as connection:
        total = connection.execute("SELECT COUNT(*) FROM people").fetchone()[0]
        active = connection.execute("SELECT COUNT(*) FROM people WHERE active = 1").fetchone()[0]
        paused = total - active
        consent_granted = connection.execute(
            "SELECT COUNT(*) FROM people WHERE consent_status = 'granted'"
        ).fetchone()[0]
        consent_pending = connection.execute(
            "SELECT COUNT(*) FROM people WHERE consent_status = 'pending'"
        ).fetchone()[0]
        voice_enabled = connection.execute(
            "SELECT COUNT(*) FROM people WHERE voice_enabled = 1"
        ).fetchone()[0]
        # People the live recogniser can actually show: active, consented,
        # and with at least one embedding in the current model.
        recognised = connection.execute(
            "SELECT COUNT(DISTINCT p.id) FROM people p"
            " JOIN embeddings e ON e.person_id = p.id AND e.model_name = 'buffalo_m'"
            " WHERE p.active = 1 AND p.consent_status = 'granted'"
        ).fetchone()[0]
    return {
        "total": total,
        "active": active,
        "paused": paused,
        "consent_granted": consent_granted,
        "consent_pending": consent_pending,
        "voice_enabled": voice_enabled,
        "recognised": recognised,
    }
