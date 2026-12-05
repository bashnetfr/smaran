"""Offline tests for the decision logic (no camera or model needed)."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["MEMCUE_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

import common

rng = np.random.default_rng(0)
cfg = common.load_config()


def rand_unit():
    return common.unit(rng.normal(size=512))


def noisy(v, amount):
    return common.unit(v + rng.normal(size=512) * amount)


# --- matching: three outcomes
sarah, john = rand_unit(), rand_unit()
gallery = {1: np.stack([noisy(sarah, 0.02) for _ in range(5)]),
           2: np.stack([noisy(john, 0.02) for _ in range(5)])}

r = common.match(noisy(sarah, 0.02), gallery, cfg)
assert r.status == "recognised" and r.person_id == 1, r

r = common.match(rand_unit(), gallery, cfg)
assert r.status == "unknown" and r.person_id is None, r

blend = common.unit(sarah + john)            # equally close to both -> margin must block it
r = common.match(blend, gallery, cfg)
assert r.status != "recognised", r

# --- confirmer: frames, dwell, cooldown, identity switch, misses
c = common.Confirmer(cfg)
rec = lambda pid: {"status": "recognised", "person_id": pid}
t = 100.0
assert c.update(rec(1), t) is None                       # frame 1
assert c.update(rec(1), t + 0.3) is None                 # frame 2
assert c.update(rec(1), t + 0.6) is None                 # frame 3
assert c.update(rec(1), t + 1.1) == 1                    # frame 4 + dwell passed
assert c.update(rec(1), t + 1.4) is None                 # cooldown blocks repeat

c = common.Confirmer(cfg)
c.update(rec(1), t); c.update(rec(1), t + 0.3); c.update(rec(1), t + 0.6)
assert c.update(rec(2), t + 1.2) is None                 # switching identity restarts progress
assert c.cand == 2 and c.count == 1

c = common.Confirmer(cfg)
c.update(rec(1), t); c.update({"status": "uncertain"}, t + 0.3)   # one miss tolerated
c.update(rec(1), t + 0.6); c.update(rec(1), t + 0.9)
assert c.update(rec(1), t + 1.2) == 1
c = common.Confirmer(cfg)
c.update(rec(1), t)
c.update({"status": "none"}, t + 0.3); c.update({"status": "none"}, t + 0.6)  # 2 misses -> reset
assert c.cand is None

c = common.Confirmer(cfg)
for i in range(6):
    assert c.update(rec(1), t + i * 0.3, paused=True) is None   # quiet mode never announces

# --- messages per cue level
p = {"name": "Sarah", "relationship": "your daughter", "memory_cue": "You enjoy cooking together", "cue_level": 1}
assert common.build_message(p) == "This is Sarah."
p["cue_level"] = 2
assert common.build_message(p) == "This is Sarah, your daughter."
p["cue_level"] = 3
assert common.build_message(p) == "This is Sarah, your daughter. You enjoy cooking together."

# --- cue display lines: name / relationship / memory cue per level
p = {"name": "Sarah", "relationship": "your daughter", "memory_cue": "You enjoy cooking together.", "cue_level": 1}
assert common.build_cue_lines(p) == ["Sarah"]
p["cue_level"] = 2
assert common.build_cue_lines(p) == ["Sarah", "your daughter"]
p["cue_level"] = 3
assert common.build_cue_lines(p) == ["Sarah", "your daughter", "You enjoy cooking together"]
p["relationship"], p["memory_cue"] = "", ""
assert common.build_cue_lines(p) == ["Sarah"]

# --- database: store, reload, delete removes everything
con = common.connect()
pid = common.add_person(con, "Sarah", "your daughter", "", 2, "Sarah")
common.add_embeddings(con, pid, [sarah, noisy(sarah, 0.02)])
con.commit()
g = common.load_gallery(con)
assert g[pid].shape == (2, 512)
common.delete_person(con, pid)
assert con.execute("SELECT COUNT(*) FROM embeddings").fetchone()[0] == 0
assert con.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0

print("All logic tests passed.")
