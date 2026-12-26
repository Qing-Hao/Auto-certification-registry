"""Who holds which certification, kept in one SQLite file."""
import re, sqlite3, threading
from datetime import date

FIELDS = ["person", "certification", "provider", "category", "issued", "expires", "credential_id", "proof", "file"]


def same(a, b):
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def label(s):
    """A certification or provider name without capitals, spacing and punctuation. The page does the same in shared.js."""
    return " ".join(re.sub(r"[^\w+#]|_", " ", s.casefold()).split())


def key(r):
    """Two entries are about the same certification when both its name and its provider match."""
    return f"{label(r['certification'])}|{label(r['provider'])}"


class Registry:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE IF NOT EXISTS held (id INTEGER PRIMARY KEY, person TEXT, certification TEXT, provider TEXT, category TEXT, issued TEXT, expires TEXT, credential_id TEXT, proof INTEGER, file TEXT, added TEXT)")
        self.db.commit()

    def close(self): self.db.close()

    def _rows(self): return [dict(r) for r in self.db.execute("SELECT * FROM held ORDER BY person, certification")]

    def _set(self, id, values):
        self.db.execute(f"UPDATE held SET {', '.join(f'{f} = ?' for f in values)} WHERE id = ?", [*values.values(), id])

    def all(self):
        with self.lock: return [r | {"key": key(r)} for r in self._rows()]

    def add(self, person, items, proof, file):
        """Saves what the person confirmed. Returns their name as listed, what happened to each item, and files no longer needed."""
        with self.lock, self.db:
            rows, out = self._rows(), []
            person = next((r["person"] for r in rows if same(r["person"], person)), " ".join(person.split()))
            for i in items:
                new = {f: (i | {"person": person, "proof": int(proof), "file": file if proof else None})[f] for f in FIELDS}
                old = next((r for r in rows if same(r["person"], person) and key(r) == key(i)), None)
                if not old:
                    self.db.execute(f"INSERT INTO held ({', '.join(FIELDS)}, added) VALUES ({', '.join('?' * len(FIELDS))}, ?)", [*new.values(), date.today().isoformat()])
                    out.append("Added with its certificate" if proof else "Added, no certificate yet")
                elif not proof:
                    out.append("Already listed, so nothing changed")
                elif old["proof"] and old["expires"] and new["expires"] and new["expires"] < old["expires"]:
                    out.append("Already listed with a later expiry date, so nothing changed")
                else:
                    self._set(old["id"], new)
                    out.append("Updated with the newer certificate" if old["proof"] else "Certificate is now on file")
            return person, out, self._unused(rows, {file})

    def edit(self, id, values):
        """Changes one person's entry. None when it is gone, else how many entries were joined and the files no longer needed."""
        with self.lock, self.db:
            rows = self._rows()
            if not any(r["id"] == id for r in rows): return None
            self._set(id, values)
            return self._join(), self._unused(rows)

    def edit_certification(self, old_key, values):
        """Changes the name, provider or category for everyone who holds it. A name that is already listed joins the two."""
        with self.lock, self.db:
            rows = self._rows(); mine = [r for r in rows if key(r) == old_key]
            if not mine: return None
            for r in rows:
                if r in mine or key(r) == key(values): self._set(r["id"], values)
            return self._join(), self._unused(rows)

    def remove(self, id):
        with self.lock, self.db:
            rows = self._rows(); self.db.execute("DELETE FROM held WHERE id = ?", [id])
            return self._unused(rows)

    def _join(self):
        """Leaves one entry per person and certification: one with a certificate before one without, then the latest expiry."""
        best, joined = {}, 0
        for r in sorted(self._rows(), key=lambda r: (r["proof"], r["expires"] or "9999", r["id"]), reverse=True):
            if best.setdefault((" ".join(r["person"].split()).casefold(), key(r)), r) is not r:
                self.db.execute("DELETE FROM held WHERE id = ?", [r["id"]]); joined += 1
        return joined

    def _unused(self, before, more=frozenset()):
        return ({r["file"] for r in before if r["file"]} | more) - {r["file"] for r in self._rows()}
