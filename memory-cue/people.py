"""Caregiver controls from the terminal.

    python people.py list
    python people.py set 1 --level 1 --voice off
    python people.py set 1 --cue "You love gardening" --relationship "your daughter"
    python people.py set 1 --active off        # pause recognising this person
    python people.py delete 1                  # removes card + embeddings
"""
import argparse

import common


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    d = sub.add_parser("delete")
    d.add_argument("id", type=int)
    d.add_argument("--yes", action="store_true")
    s = sub.add_parser("set")
    s.add_argument("id", type=int)
    s.add_argument("--level", type=int, choices=[1, 2, 3])
    s.add_argument("--cue")
    s.add_argument("--relationship")
    s.add_argument("--voice", choices=["on", "off"])
    s.add_argument("--active", choices=["on", "off"])
    args = ap.parse_args()

    con = common.connect()
    if args.cmd == "list":
        counts = dict(con.execute("SELECT person_id, COUNT(*) FROM embeddings GROUP BY person_id").fetchall())
        for pid, p in common.load_people(con).items():
            print(f"[{pid}] {p['name']} | {p['relationship']} | level {p['cue_level']} | "
                  f"voice {'on' if p['voice_enabled'] else 'off'} | "
                  f"{'active' if p['active'] else 'PAUSED'} | {counts.get(pid, 0)} embeddings | "
                  f"consent: {p['consent_by']} {p['consent_date']}")
            print(f"     preview: {common.build_message(p)}")
    elif args.cmd == "delete":
        if not args.yes and input(f"Delete person {args.id} and all their data? [y/N] ").lower() != "y":
            raise SystemExit("Cancelled.")
        common.delete_person(con, args.id)
        print("Deleted (Life Card + embeddings; database compacted).")
    else:
        updates = {"cue_level": args.level, "memory_cue": args.cue, "relationship": args.relationship,
                   "voice_enabled": None if args.voice is None else int(args.voice == "on"),
                   "active": None if args.active is None else int(args.active == "on")}
        updates = {k: v for k, v in updates.items() if v is not None}
        if not updates:
            raise SystemExit("Nothing to change.")
        cols = ", ".join(f"{k} = ?" for k in updates)
        con.execute(f"UPDATE people SET {cols} WHERE id = ?", (*updates.values(), args.id))
        con.commit()
        print("Updated.")


if __name__ == "__main__":
    main()
