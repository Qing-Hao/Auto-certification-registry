"""Reads uploaded files in the background, by one or both routes, and times every part."""
import logging, os, shutil, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from reader import gated, llm, logo, ocr

ROUTES = {"gates": ["TYPESAFE_API_KEY", "OPENAI_API_KEY"], "llm": ["OPENAI_API_KEY"], "both": ["TYPESAFE_API_KEY", "OPENAI_API_KEY"]}
MAX_PAGES = 10
CORES = os.cpu_count() or 1
PAGES_AT_ONCE = min(4, CORES)  # each page needs an engine of about 150 MB
log = logging.getLogger("uvicorn.error")


class CantRead(Exception):
    """A problem with the file that the person can be told about."""


def problem(error):
    """What to tell the person. The details go to the server's log only."""
    if isinstance(error, CantRead): return str(error)
    status = getattr(error, "status_code", None)
    service = "OpenAI" if "openai" in type(error).__module__ else "Jev" if "typesafe" in type(error).__module__ else None
    if service and status in (401, 403): return f"{service} refused the key. Check it in the .env file."
    if service and status == 429: return f"{service} is busy, or the account has no credit left. Try again in a moment."
    if service: return f"{service} couldn't be reached. Check the internet connection and try again."
    if isinstance(error, OSError): return "This file couldn't be opened. It may be damaged."
    return "Something went wrong while reading this file. The server's window shows the details."


def boxes(result, doc):
    """Where each picked value is printed, as fractions of its page, so that the screen can point at it."""
    out = []
    for n, found in enumerate(result.get("evidence") or [], 1):
        for field, e in found.items():
            x, y, w, h = e["box"]
            on = lambda p: any(abs(l["y"] - y) < 3 and abs(l["x"] - x) < 3 for l in p["lines"])
            page = next((i for i, p in enumerate(doc["pages"]) if on(p)), None)
            if page is not None:
                W, H = doc["pages"][page]["size"]
                out.append(dict(field=field, item=n, page=page, box=[x / W, y / H, w / W, h / H]))
    return out


class Jobs:
    def __init__(self, folder, tell, record=lambda job, route, result: None):
        shutil.rmtree(folder, ignore_errors=True)  # unconfirmed files of an earlier run
        folder.mkdir(parents=True)
        self.folder, self.tell, self.record, self.jobs = folder, tell, record, {}
        # More files than pages at once, because Jev and the LLM only need waiting for.
        self.pool, self.ocr, self.setup = ThreadPoolExecutor(PAGES_AT_ONCE * 2), threading.Semaphore(PAGES_AT_ONCE), threading.Lock()
        self.readers, self.unread = {}, set()
        ocr.THREADS = CORES

    def reader(self, name):
        with self.setup:
            if name not in self.readers:
                # TESTING=1 is for the sample files, which say that they aren't real certificates.
                testing = os.environ.get("TESTING") == "1"
                self.readers[name] = gated.Reader(testing) if name == "gates" else llm.Reader(testing)
            return self.readers[name]

    def warm_up(self):
        """Does the slow first loading at start, so that the first upload isn't slower than the rest."""
        try: logo.check()
        except FileNotFoundError:
            log.info("Downloading the reference logos. This happens once and can take a minute.")
            logo.fetch()
        blank = Image.new("RGB", (400, 300), "white")
        ocr._run(blank)
        for name, route in (("gates", "gates"), ("llm", "llm")):
            if all(os.environ.get(k) for k in ROUTES[route]): self.reader(name)
        with ThreadPoolExecutor(PAGES_AT_ONCE) as pool: list(pool.map(lambda _: ocr._run(blank, lambda: self.threads(2)), range(PAGES_AT_ONCE)))

    @staticmethod
    def threads(files):
        """Cores for one page. Alone, a page is read fastest with all of them. Several files are done sooner side by side."""
        return CORES if files < 2 else max(1, CORES // PAGES_AT_ONCE)

    def add(self, name, data, route):
        id = uuid.uuid4().hex
        path = self.folder / f"{id}.{name.rsplit('.', 1)[-1].lower()}"
        path.write_bytes(data)
        self.jobs[id] = dict(id=id, name=name, route=route, status="waiting", step=None, path=path, results={}, pages=[], cancelled=False)
        self.unread.add(id)
        self.pool.submit(self.run, self.jobs[id])
        return id

    def view(self, id):
        j = self.jobs[id]
        return {k: j[k] for k in ("id", "name", "route", "status", "step", "results", "pages")} | {"error": j.get("error")}

    def remove(self, id):
        j = self.jobs.pop(id, None)
        if j:
            j["cancelled"] = True
            j["path"].unlink(missing_ok=True)

    def step(self, job, name):
        if job["cancelled"]: raise CantRead("Cancelled.")
        job["step"] = name
        self.tell(dict(type="step", job=job["id"], step=name))

    def run(self, job):
        try:
            for route in (["gates", "llm"] if job["route"] == "both" else [job["route"]]):
                job["status"] = "reading"
                job["results"][route] = result = self.read(job, route)
                self.record(job, route, result)
            job["status"] = "done"
        except Exception as e:
            if job["cancelled"]: return
            job.update(status="error", error=problem(e))
            if not isinstance(e, CantRead): log.exception("Reading a file failed")
        finally: self.unread.discard(job["id"])
        self.tell(dict(type="done", job=job["id"]))

    def read(self, job, route):
        """One route from start to finish. The clock covers everything after the upload, except waiting for a turn."""
        reader, times = self.reader(route), {}
        if route == "gates":
            with self.ocr:
                start = time.perf_counter(); self.step(job, "ocr")
                self.check(job)
                doc = ocr.read(job["path"], cache=False, threads=lambda: self.threads(len(self.unread)))
                self.unread.discard(job["id"])
                times["ocr"] = round(time.perf_counter() - start, 3)
            job["pages"] = [p["turn"] for p in doc["pages"]]
            result = reader(doc, job["path"], step=lambda name: self.step(job, name))
            times |= result.pop("times")
            result["boxes"] = [] if "read_by_llm" in result["flags"] else boxes(result, doc)
        else:
            start = time.perf_counter(); self.step(job, "llm_only")
            self.check(job)
            result = reader(None, job["path"])
            times["llm"] = round(time.perf_counter() - start, 3); result["boxes"] = []
        times["total"] = round(time.perf_counter() - start, 3)
        keep = ("outcome", "reason", "name", "items", "flags", "kind", "hint", "llm_said", "boxes")
        calls = result.get("calls") or [[result["model"], result["tokens"]]]
        out = {k: result.get(k) for k in keep} | {"times": times, "calls": calls}
        out["kind"] = out["kind"] or ("resume" if "no_certificate_yet" in out["flags"] else "certificate")
        return out

    def check(self, job):
        if job["pages"]: return
        try: n = ocr.count(job["path"])
        except Exception: raise CantRead("This file couldn't be opened. It may be damaged or protected with a password.")
        if n > MAX_PAGES: raise CantRead(f"This file has {n} pages. The most that can be read is {MAX_PAGES}.")
        job["pages"] = [0] * n
