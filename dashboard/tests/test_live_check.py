"""LiveAnalyzer manager: startup handshake, framing, failure fallback.

Run with the dashboard venv (stdlib only — the manager spawns the real
worker only in production, via face_embedding.resolve_python):
    .venv/bin/python -m unittest discover -s dashboard/tests
"""
import json
import os
import queue
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import live_check  # noqa: E402


class FakeStdout:
    def __init__(self):
        self._queue = queue.Queue()

    def put(self, data: bytes):
        self._queue.put(data)

    def readline(self):
        return self._queue.get()


class FakeStdin:
    def __init__(self, proc):
        self._proc = proc

    def write(self, data: bytes):
        self._proc.on_write(data)

    def flush(self):
        pass


class FakeProc:
    """Speaks just enough of the live_analyzer pipe protocol."""

    def __init__(self, ready=True, die_on_write=False):
        self.stdout = FakeStdout()
        self.stdin = FakeStdin(self)
        self._dead = False
        self._die_on_write = die_on_write
        self.stdout.put(b"some library chatter\n")
        payload = {"ready": True} if ready else {"ready": False, "error": "no model"}
        if not ready:
            payload["error"] = "no model"
        self.stdout.put((json.dumps(payload) + "\n").encode())

    def on_write(self, data):
        if self._dead or self._die_on_write:
            self._dead = True
            raise BrokenPipeError
        request = json.loads(data.decode())
        self.stdout.put(b"more chatter\n")
        reply = {"id": request["id"], "ok": True, "ready": True, "face_count": 1}
        self.stdout.put((json.dumps(reply) + "\n").encode())

    def poll(self):
        return -9 if self._dead else None

    def terminate(self):
        self._dead = True
        self.stdout.put(b"")

    def kill(self):
        self.terminate()

    def wait(self, timeout=None):
        return -9


def wait_for(predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


class LiveAnalyzerTests(unittest.TestCase):
    def make_analyzer(self, proc):
        fd, script = tempfile.mkstemp(suffix=".py")
        os.close(fd)
        return live_check.LiveAnalyzer(
            popen_factory=lambda *a, **k: proc,
            python_resolver=lambda: Path("python"),
            script_path=Path(script),
        )

    def test_startup_and_analyze(self):
        proc = FakeProc()
        analyzer = self.make_analyzer(proc)
        try:
            self.assertIsNone(analyzer.analyze(b""))  # empty never starts work
            analyzer.ensure_starting()
            self.assertTrue(wait_for(lambda: analyzer.status()["available"]))
            result = analyzer.analyze(b"\xff\xd8jpeg")
            self.assertIsNotNone(result)
            self.assertTrue(result["ok"])
            self.assertTrue(result["ready"])
            self.assertNotIn("id", result)
        finally:
            analyzer.shutdown()

    def test_failed_startup_reports_error(self):
        proc = FakeProc(ready=False)
        analyzer = self.make_analyzer(proc)
        analyzer.ensure_starting()
        self.assertTrue(wait_for(
            lambda: analyzer.status()["error"] == "no model"))
        self.assertFalse(analyzer.status()["available"])
        self.assertIsNone(analyzer.analyze(b"\xff\xd8jpeg"))

    def test_broken_pipe_makes_worker_unavailable(self):
        proc = FakeProc(die_on_write=True)
        analyzer = self.make_analyzer(proc)
        try:
            analyzer.ensure_starting()
            self.assertTrue(wait_for(lambda: analyzer.status()["available"]))
            self.assertIsNone(analyzer.analyze(b"\xff\xd8jpeg"))
            self.assertFalse(analyzer.status()["available"])
            self.assertIn("stopped", analyzer.status()["error"])
        finally:
            analyzer.shutdown()


if __name__ == "__main__":
    unittest.main()
