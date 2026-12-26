"""One row for every file that was read: how long it took, what it cost, and what a person had to correct."""
import json, sqlite3, threading
from datetime import datetime, timezone

from reader.prices import usd

from .registry import label, same

DETAILS = {"certification": "Certification", "provider": "Provider", "issued": "Issue date", "expires": "Expiry date", "credential_id": "Credential ID"}


def corrections(result, person, items):
    """Which details differ between what was read and what the person confirmed."""
    alike = lambda k, a, b: (a or "") == (b or "") if k in ("issued", "expires", "credential_id") else same(a or "", b or "") if k == "name" else label(a or "") == label(b or "")
    out = [] if alike("name", result["name"], person) else ["Name"]
    left = list(result["items"])
    for i in items:
        found = next((x for x in left if label(x["certification"] or "") == label(i["certification"])), left[0] if left else None)
        if found in left: left.remove(found)
        out += [title for k, title in DETAILS.items() if not alike(k, (found or {}).get(k), i[k])]
    return out + ["Left out"] * len(left)


class Usage:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE IF NOT EXISTS used (job TEXT, route TEXT, compared INTEGER, at TEXT, file TEXT, pages INTEGER, outcome TEXT, times TEXT, calls TEXT, usd REAL, person TEXT, corrected TEXT, PRIMARY KEY (job, route))")
        self.db.commit()

    def close(self): self.db.close()

    def record(self, job, route, result):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO used (job, route, compared, at, file, pages, outcome, times, calls, usd) VALUES (?,?,?,?,?,?,?,?,?,?)",
                [job["id"], route, job["route"] == "both", datetime.now(timezone.utc).isoformat(timespec="seconds"), job["name"], len(job["pages"]), result["outcome"], json.dumps(result["times"]), json.dumps(result["calls"]), usd(result["calls"])])

    def confirm(self, job, person, items):
        """Adds the person's name only now, so a file that is thrown away leaves no name here."""
        with self.lock, self.db:
            for route, result in job["results"].items():
                self.db.execute("UPDATE used SET person = ?, corrected = ? WHERE job = ? AND route = ?", [person, json.dumps(corrections(result, person, items)), job["id"], route])

    def all(self):
        with self.lock: rows = [dict(r) for r in self.db.execute("SELECT * FROM used ORDER BY at DESC, route")]
        for r in rows:
            for k in ("times", "calls", "corrected"): r[k] = json.loads(r[k]) if r[k] else None
        return rows
