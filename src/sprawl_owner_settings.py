"""Private node maintenance policy, independent of group and plugin grants."""

from contextlib import closing
import sqlite3


def settings(home, owner, action="read"):
    if not owner or action not in ("read", "manual", "automatic", "update", "complete"):
        raise ValueError("Invalid owner setting")
    with closing(sqlite3.connect(home / "owner-settings.sqlite")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS policy (
            singleton INTEGER PRIMARY KEY CHECK(singleton=1), owner TEXT NOT NULL,
            mode TEXT NOT NULL, pending INTEGER NOT NULL)""")
        row = db.execute("SELECT mode, pending FROM policy WHERE owner=?", (owner,)).fetchone()
        mode, pending = row or ("manual", 0)
        if action in ("manual", "automatic"):
            mode, pending = action, 0
        elif action == "update":
            if mode != "manual":
                raise ValueError("Manual mode required")
            pending = 1
        elif action == "complete":
            pending = 0
        if action != "read" or row is None:
            db.execute("INSERT OR REPLACE INTO policy VALUES (1, ?, ?, ?)", (owner, mode, pending))
        return {"mode": mode, "pending": bool(pending)}
