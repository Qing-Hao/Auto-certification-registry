"""The certification registry. Start it from the main folder with: python -m app.server"""
import asyncio, hashlib, io, json, os, re, threading
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from reader import ocr, prices, rules
from reader.config import KEYS, ROOT, load_env

from .jobs import ROUTES, Jobs
from .registry import Registry
from .usage import Usage

DATA = ROOT / "data"
MAX_BYTES = 20 * 1024 * 1024
STARTS = {"pdf": b"%PDF", "png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff"}
CATEGORIES = ["Cloud", "Security", "Data & AI", "Networking", "Project Management", "Other"]


class Live:
    """Server-Sent Events: one queue for every open page."""
    def __init__(self): self.pages, self.loop = set(), None

    def tell(self, message):  # called from any thread
        if self.loop: self.loop.call_soon_threadsafe(lambda: [q.put_nowait(message) for q in self.pages])

    async def stream(self, request):
        q = asyncio.Queue(); self.pages.add(q)
        try:
            yield "event: hello\ndata: {}\n\n"
            while not await request.is_disconnected():
                try: yield f"data: {json.dumps(await asyncio.wait_for(q.get(), 15))}\n\n"
                except asyncio.TimeoutError: yield ": still here\n\n"
        finally: self.pages.discard(q)


@asynccontextmanager
async def start(app):
    load_env(); (DATA / "files").mkdir(parents=True, exist_ok=True)
    app.state.live = live = Live(); live.loop = asyncio.get_running_loop()
    app.state.registry, app.state.usage = Registry(DATA / "registry.db"), Usage(DATA / "usage.db")
    app.state.jobs = Jobs(DATA / "incoming", live.tell, app.state.usage.record)
    threading.Thread(target=app.state.jobs.warm_up, daemon=True).start()
    yield
    app.state.registry.close(); app.state.usage.close()


app = FastAPI(lifespan=start, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def only_our_own_pages(request: Request, call_next):
    """There is no login, so at least stop other websites from sending files or changes through someone's browser."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD") and origin and origin.split("://")[-1] != request.headers.get("host"):
        return JSONResponse({"detail": "This page isn't allowed to do that."}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def job_or_404(id):
    if id not in app.state.jobs.jobs: raise HTTPException(404, "This upload is no longer here. Drop the file again.")
    return app.state.jobs.jobs[id]


@app.get("/api/config")
def config():
    """Which routes can be used, and which keys are missing."""
    return {route: [KEYS[k] for k in keys if not os.environ.get(k)] for route, keys in ROUTES.items()}


@app.post("/api/files")
async def upload(file: UploadFile, route: Literal["gates", "llm", "both"]):
    name = re.sub(r"[\x00-\x1f/\\]", "", file.filename or "file")[-120:]
    kind = name.rsplit(".", 1)[-1].lower()
    data = await file.read(MAX_BYTES + 1)
    if kind not in STARTS or not data.startswith(STARTS[kind]): raise HTTPException(422, "Only PDF, PNG and JPEG files are accepted.")
    if len(data) > MAX_BYTES: raise HTTPException(422, "This file is larger than 20 MB.")
    if missing := config()[route]: raise HTTPException(422, f"The {' and '.join(missing)} key is missing. Add it to the .env file and restart the server.")
    return {"id": app.state.jobs.add(name, data, route)}


@app.get("/api/jobs/{id}")
def job(id: str):
    job_or_404(id); return app.state.jobs.view(id)


@app.delete("/api/jobs/{id}")
def discard(id: str):
    app.state.jobs.remove(id); return {}


@app.get("/api/jobs/{id}/pages/{n}")
def page(id: str, n: int):
    """A picture of one page, turned upright once its direction is known."""
    j = job_or_404(id)
    try: image = ocr.pages(j["path"])[n]
    except Exception: raise HTTPException(404, "This page can't be shown.")
    if len(j["pages"]) > n and j["pages"][n]: image = image.rotate(j["pages"][n], expand=True)
    out = io.BytesIO(); image.save(out, "JPEG", quality=85)
    return Response(out.getvalue(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


class Tidy(BaseModel):
    @field_validator("certification", "provider", "person", check_fields=False)
    @classmethod
    def tidy(cls, v):
        if not v.strip(): raise ValueError("empty")
        return " ".join(v.split())

    @field_validator("issued", "expires", check_fields=False)
    @classmethod
    def real_date(cls, v): return date.fromisoformat(v).isoformat() if v else None


class Certification(Tidy):
    certification: str = Field(min_length=1, max_length=200)
    provider: str = Field(min_length=1, max_length=200)
    category: Literal[tuple(CATEGORIES)]


class Details(Tidy):
    issued: str | None = None
    expires: str | None = None
    credential_id: str | None = Field(None, max_length=200)


class Item(Certification, Details): pass


class Entry(Details):
    person: str = Field(min_length=1, max_length=200)


class Confirmed(BaseModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    kind: Literal["certificate", "resume"]
    items: list[Item] = Field(min_length=1, max_length=50)


@app.post("/api/jobs/{id}/confirm")
def confirm(id: str, c: Confirmed):
    j = job_or_404(id)
    if j["status"] not in ("done", "error"): raise HTTPException(409, "This file is still being read.")
    proof, file = c.kind == "certificate", f"{id}.pdf"
    if proof: store(j, DATA / "files" / file)
    items = [i.model_dump() for i in c.items]
    person, out, unused = app.state.registry.add(c.name, items, proof, file)
    app.state.usage.confirm(j, person, items)
    app.state.jobs.remove(id); changed(unused)
    return {"person": person, "items": out}


def changed(unused):
    """After every change to the list: delete files that no entry uses, and tell every open page."""
    for f in unused: (DATA / "files" / f).unlink(missing_ok=True)
    app.state.live.tell(dict(type="registry"))


def edited(result):
    if result is None: raise HTTPException(404, "This entry is no longer here. Someone may have changed or removed it.")
    joined, unused = result; changed(unused)
    return {"joined": joined}


@app.put("/api/held/{id}")
def edit_entry(id: int, e: Entry): return edited(app.state.registry.edit(id, e.model_dump()))


@app.delete("/api/held/{id}")
def remove_entry(id: int):
    changed(app.state.registry.remove(id)); return {}


@app.put("/api/certifications")
def edit_certification(key: str, c: Certification): return edited(app.state.registry.edit_certification(key, c.model_dump()))


def store(j, target):
    """Everything is kept as PDF."""
    if j["path"].suffix == ".pdf": return target.write_bytes(j["path"].read_bytes())
    image = ocr.pages(j["path"])[0]
    if j["pages"] and j["pages"][0]: image = image.rotate(j["pages"][0], expand=True)
    image.save(target, "PDF", resolution=150, quality=92)


@app.get("/api/registry")
def registry():
    known = [{k: c[k] for k in ("name", "provider", "category", "about")} for c in rules.CATALOG]
    return {"held": app.state.registry.all(), "known": known, "categories": CATEGORIES}


@app.get("/api/files/{name}")
def stored(name: str):
    path = DATA / "files" / name
    if not re.fullmatch(r"[0-9a-f]{32}\.pdf", name) or not path.exists(): raise HTTPException(404, "This file isn't here.")
    return FileResponse(path, media_type="application/pdf", headers={"Content-Disposition": "inline", "Cache-Control": "no-store"})


@app.get("/cost")
def cost_page():
    """Not linked from anywhere. It is hidden, not protected: anyone who knows the address can open it."""
    return FileResponse(ROOT / "app" / "static" / "cost.html", headers={"X-Robots-Tag": "noindex", "Cache-Control": "no-cache"})


@app.get("/api/cost")
def cost():
    return {"used": app.state.usage.all(), "prices": prices.LIST}


@app.get("/api/events")
async def events(request: Request):
    return StreamingResponse(app.state.live.stream(request), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


app.mount("/", StaticFiles(directory=ROOT / "app" / "static", html=True))

if __name__ == "__main__":
    import uvicorn
    load_env()
    # Only this computer can open it. To let the office in, set HOST=0.0.0.0 and keep it on an internal network: there is no login.
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)), timeout_graceful_shutdown=2)
