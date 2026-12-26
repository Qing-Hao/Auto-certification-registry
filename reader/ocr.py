"""Gate 0 and OCR: turns a file into upright pages and lines of text with positions."""
import hashlib, io, json, threading, time
from pathlib import Path

import numpy as np
import pdfplumber
import pypdfium2
from PIL import Image, ImageOps

CACHE = Path(__file__).parent.parent / ".cache" / "ocr"
VERSION = "3"  # change this when the code below changes, so old results aren't reused
TYPES = {".pdf", ".png", ".jpg", ".jpeg"}
THREADS = 1  # processor cores for one page; the app decides how many
LONGEST = 2400  # pixels; bigger photos are made smaller, because it takes longer and reads no better
_idle, _engines = {}, threading.Lock()  # engines that nobody is using, by number of cores: one engine reads one page at a time
_pdf = threading.Lock()  # the PDF library crashes when two threads use it at once


def count(path):
    """How many pages a file has. Raises an error when it can't be opened."""
    if path.suffix.lower() != ".pdf":
        with Image.open(path) as image: image.verify()
        return 1
    with _pdf:
        pdf = pypdfium2.PdfDocument(path)
        n = len(pdf); pdf.close()
        return n


def pages(path):
    if path.suffix.lower() == ".pdf":
        with _pdf:
            pdf = pypdfium2.PdfDocument(path)
            out = [pdf[i].render(scale=2).to_pil().convert("RGB") for i in range(len(pdf))]
            pdf.close()
    else:  # phones store how the photo was held in a tag, instead of turning the picture
        out = [ImageOps.exif_transpose(Image.open(path)).convert("RGB")]
    for image in out: image.thumbnail((LONGEST, LONGEST))
    return out


def _run(image, threads=None):
    threads = threads() if threads else THREADS
    with _engines:
        free = _idle.setdefault(threads, [])
        engine = free.pop() if free else None
        if engine is None:
            from rapidocr import RapidOCR
            engine = RapidOCR(params={"Global.log_level": "error", "EngineConfig.onnxruntime.intra_op_num_threads": threads})
    # The engine's own upside-down correction is off: it would hide that the page is upside down.
    try: r = engine(np.array(image)[:, :, ::-1].copy(), use_cls=False)
    finally: free.append(engine)
    if r.txts is None:
        return [], 0.0
    lines = [dict(text=t, x=float(b[:, 0].min()), y=float(b[:, 1].min()), w=float(np.ptp(b[:, 0])), h=float(np.ptp(b[:, 1])))
             for t, b in zip(r.txts, r.boxes)]
    weights = [len(t) for t in r.txts]
    return lines, float(np.average(r.scores, weights=weights))


def _upright(image, threads):
    """Reads the page as it is, and only tries other directions when that goes badly."""
    best = None
    for turn in (0, 180, 90, 270):
        lines, score = _run(image.rotate(turn, expand=True) if turn else image, threads)
        # The engine can read sideways lines too, so a good score alone doesn't mean the page is upright.
        if sum(l["h"] > l["w"] * 1.3 for l in lines) > len(lines) / 2:
            score = 0.0
        if best is None or score > best[0]:
            best = (score, lines, turn)
        if best[0] >= 0.9:
            break
    return best[1], best[2]


def read(path, cache=True, threads=None):
    """`cache` keeps the text in .cache/, for the test files. Never use it for real certificates.
    `threads` is asked before every try at a page, because other files can start or finish in between."""
    path = Path(path)
    if path.suffix.lower() not in TYPES:
        raise ValueError("Only PDF, PNG and JPEG files are accepted.")
    data = path.read_bytes()
    cached = CACHE / f"{hashlib.sha256(data).hexdigest()[:24]}-v{VERSION}.json"
    if cache and cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    start, out = time.time(), []
    for image in pages(path):
        lines, turn = _upright(image, threads)
        # Boxes on the same row are read left to right.
        lines.sort(key=lambda l: l["y"] + l["h"] / 2)
        rows = []
        for l in lines:
            if rows and l["y"] + l["h"] / 2 < rows[-1][0]["y"] + rows[-1][0]["h"] * 0.9:
                rows[-1].append(l)
            else:
                rows.append([l])
        size = image.size if turn in (0, 180) else image.size[::-1]
        out.append(dict(turn=turn, size=size, lines=[l for r in rows for l in sorted(r, key=lambda l: l["x"])]))
    hidden = ""
    if path.suffix.lower() == ".pdf":
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            hidden = "\n".join(p.extract_text() or "" for p in pdf.pages)
    result = dict(pages=out, hidden_text=hidden, seconds=round(time.time() - start, 2))
    if cache:
        CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def text(doc):
    return "\n\n".join("\n".join(l["text"] for l in p["lines"]) for p in doc["pages"])
