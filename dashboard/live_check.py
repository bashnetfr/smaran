from __future__ import annotations

import atexit
import base64
import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path

import face_embedding

_HERE = Path(__file__).resolve().parent
BASE_DIR = _HERE.parent if _HERE.name == "dashboard" else _HERE
ANALYZER_PATH = BASE_DIR / "face-recognition" / "live_analyzer.py"

_START_TIMEOUT_SEC = float(os.environ.get("SMARAN_LIVE_START_TIMEOUT", "90"))
_FRAME_TIMEOUT_SEC = float(os.environ.get("SMARAN_LIVE_TIMEOUT", "5"))
_RETRY_BACKOFF_SEC = 30.0


class LiveAnalyzer:
    """Owns the live_analyzer subprocess (injectable for tests)."""

    def __init__(
        self,
        *,
        popen_factory=subprocess.Popen,
        python_resolver=None,
        script_path: Path | None = None,
    ):
        self._popen = popen_factory
        self._resolve_python = python_resolver or face_embedding.resolve_python
        self._script = script_path or ANALYZER_PATH
        self._state_lock = threading.Lock()
        self._request_lock = threading.Lock()
        self._proc = None
        self._lines: queue.Queue = queue.Queue()
        self._ready = False
        self._starting = False
        self._error: str | None = None
        self._next_attempt_at = 0.0
        self._request_id = 0
        atexit.register(self.shutdown)

    # -- status ------------------------------------------------------------
    def status(self) -> dict:
        with self._state_lock:
            return {
                "available": self._ready and self._alive_locked(),
                "starting": self._starting,
                "error": self._error,
            }

    def _alive_locked(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    # -- lifecycle ---------------------------------------------------------
    def ensure_starting(self) -> None:
        """Kick off the worker if needed; never blocks the caller."""
        with self._state_lock:
            if self._ready and self._alive_locked():
                return
            if self._starting or time.monotonic() < self._next_attempt_at:
                return
            self._starting = True
            self._error = None
        thread = threading.Thread(
            target=self._start_guarded, name="live-face-check-start", daemon=True
        )
        thread.start()

    def _start_guarded(self) -> None:
        try:
            self._start_worker()
        except Exception as error:  # never leave `starting` stuck on
            self._fail_start(f"Live face check could not start ({error}).")

    def _fail_start(self, message: str) -> None:
        with self._state_lock:
            self._starting = False
            self._ready = False
            self._error = message
            self._next_attempt_at = time.monotonic() + _RETRY_BACKOFF_SEC

    def _start_worker(self) -> None:
        python = self._resolve_python()
        if python is None:
            self._fail_start(face_embedding.INSTALL_HINT)
            return
        if not Path(self._script).is_file():
            self._fail_start(f"Live face-check worker not found at {self._script}.")
            return
        env = dict(os.environ)
        try:
            proc = self._popen(
                [str(python), str(self._script)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                cwd=str(BASE_DIR),
                env=env,
            )
        except OSError as error:
            self._fail_start(f"Could not start the live face check ({error}).")
            return
        lines: queue.Queue = queue.Queue()
        reader = threading.Thread(
            target=self._reader_loop,
            args=(proc, lines),
            name="live-face-check-reader",
            daemon=True,
        )
        reader.start()
        # Handshake: {"ready": true/false, ...}. Skip anything else the
        # child might print before the protocol takes over.
        deadline = time.monotonic() + _START_TIMEOUT_SEC
        while time.monotonic() < deadline:
            try:
                payload = self._next_json(lines, remaining(deadline))
            except queue.Empty:
                break
            if payload is None:  # EOF: child died during startup
                break
            if "ready" not in payload:
                continue
            if payload.get("ready"):
                with self._state_lock:
                    self._proc = proc
                    self._lines = lines
                    self._ready = True
                    self._starting = False
                    self._error = None
                return
            self._fail_start(
                str(payload.get("error") or "Live face check failed to start.")
            )
            self._stop_proc(proc)
            return
        self._fail_start("Live face check took too long to start.")
        self._stop_proc(proc)

    @staticmethod
    def _reader_loop(proc, lines: queue.Queue) -> None:
        try:
            while True:
                raw = proc.stdout.readline()
                if not raw:
                    break
                lines.put(raw)
        except Exception:
            pass
        lines.put(None)  # EOF sentinel

    @staticmethod
    def _next_json(lines: queue.Queue, timeout: float) -> dict | None:
        """Next JSON-object line (None on EOF); unrelated lines are skipped."""
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise queue.Empty
            raw = lines.get(timeout=remaining)
            if raw is None:
                return None
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            raw = raw.strip()
            if not raw:
                continue
            try:
                payload = json.loads(raw)
            except ValueError:
                continue
            if isinstance(payload, dict):
                return payload

    def _invalidate(self, message: str) -> None:
        """Worker misbehaved: kill it and arm the restart backoff."""
        with self._state_lock:
            proc, self._proc = self._proc, None
            self._ready = False
            self._error = message
            self._next_attempt_at = time.monotonic() + _RETRY_BACKOFF_SEC
        if proc is not None:
            self._stop_proc(proc)

    @staticmethod
    def _stop_proc(proc) -> None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    proc.kill()
        except Exception:
            pass

    def shutdown(self) -> None:
        with self._state_lock:
            proc, self._proc = self._proc, None
            self._ready = False
        if proc is not None:
            self._stop_proc(proc)

    # -- analysing ------------------------------------------------------------
    def analyze(self, image_bytes: bytes) -> dict | None:
        """Check one JPEG frame. None means 'no verdict right now'.

        The returned dict is the analyzer's payload (``ok`` false for an
        unreadable frame). ``status()`` explains an unavailable verdict.
        """
        if not image_bytes:
            return None
        self.ensure_starting()
        with self._state_lock:
            ready = self._ready and self._alive_locked()
            proc = self._proc if ready else None
            lines = self._lines if ready else None
        if proc is None:
            return None
        with self._request_lock:
            # Re-check under the lock: another thread may have replaced
            # or killed the worker while we waited.
            with self._state_lock:
                if self._proc is not proc or not self._alive_locked():
                    return None
            self._request_id += 1
            request_id = self._request_id
            request = json.dumps(
                {
                    "id": request_id,
                    "image_b64": base64.b64encode(image_bytes).decode("ascii"),
                }
            )
            try:
                proc.stdin.write((request + "\n").encode("utf-8"))
                proc.stdin.flush()
            except (BrokenPipeError, OSError, ValueError):
                self._invalidate("Live face check stopped responding.")
                return None
            deadline = time.monotonic() + _FRAME_TIMEOUT_SEC
            while True:
                try:
                    payload = self._next_json(lines, remaining(deadline))
                except queue.Empty:
                    self._invalidate(
                        "Live face check took too long to analyse a frame."
                    )
                    return None
                if payload is None:
                    self._invalidate("Live face check stopped unexpectedly.")
                    return None
                if payload.get("id") != request_id:
                    continue  # stale/desynced line; keep waiting for ours
                payload.pop("id", None)
                return payload


def remaining(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())


# ---------------------------------------------------------------------------
# Module singleton used by the dashboard routes.
# ---------------------------------------------------------------------------
_analyzer = LiveAnalyzer()


def analyze(image_bytes: bytes) -> dict | None:
    return _analyzer.analyze(image_bytes)


def status() -> dict:
    return _analyzer.status()


def ensure_starting() -> None:
    _analyzer.ensure_starting()


def shutdown() -> None:
    _analyzer.shutdown()
