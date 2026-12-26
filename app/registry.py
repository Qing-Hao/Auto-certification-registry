"""Who holds which certification, kept in one SQLite file."""
import sqlite3, threading
from datetime import date

FIELDS = ["person", "certification", "provider", "category", "issued", "expires", "credential_id", "proof", "file"]


def same(a, b):
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


class Registry:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE IF NOT EXISTS held (id INTEGER PRIMARY KEY, person TEXT, certification TEXT, provider TEXT, category TEXT, issued TEXT, expires TEXT, credential_id TEXT, proof INTEGER, file TEXT, added TEXT)")
        self.db.commit()

    def close(self): self.db.close()

    def all(self):
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM held ORDER BY person, certification")]

    def add(self, person, items, proof, file):
        """Saves what the person confirmed. Returns their name as listed, what happened to each item, and files no longer needed."""
        with self.lock, self.db:
            rows = [dict(r) for r in self.db.execute("SELECT * FROM held")]
            person = next((r["person"] for r in rows if same(r["person"], person)), " ".join(person.split()))
            out = []
            for i in items:
                new = dict(i, person=person, proof=int(proof), file=file if proof else None)
                old = next((r for r in rows if same(r["person"], person) and same(r["certification"], i["certification"]) and same(r["provider"], i["provider"])), None)
                if not old:
                    self.db.execute(f"INSERT INTO held ({', '.join(FIELDS)}, added) VALUES ({', '.join('?' * len(FIELDS))}, ?)", [new[f] for f in FIELDS] + [date.today().isoformat()])
                    out.append("Added with its certificate" if proof else "Added, no certificate yet")
                elif not proof:
                    out.append("Already listed, so nothing changed")
                elif old["proof"] and old["expires"] and new["expires"] and new["expires"] < old["expires"]:
                    out.append("Already listed with a later expiry date, so nothing changed")
                else:
                    self.db.execute(f"UPDATE held SET {', '.join(f'{f} = ?' for f in FIELDS)} WHERE id = ?", [new[f] for f in FIELDS] + [old["id"]])
                    out.append("Updated with the newer certificate" if old["proof"] else "Certificate is now on file")
            in_use = {r["file"] for r in self.db.execute("SELECT file FROM held") if r["file"]}
        return person, out, ({r["file"] for r in rows if r["file"]} | {file}) - in_use
