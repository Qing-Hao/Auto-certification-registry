"""Gate 1: asks Jev what kind of document this is. Our own cut-offs make the decision."""
import json, os, re
from pathlib import Path

from . import ocr, rules

SETTINGS = json.loads((Path(__file__).parent / "jev_questions.json").read_text(encoding="utf-8"))


DATE_LIKE = re.compile(r"\d{4}[-/.]\d\d?[-/.]\d\d?|\d\d?[-/.]\d\d?[-/.]\d{4}|\d{4}[-–]\d{4}|\d{0,2}[A-Za-z]{3,9}\d{0,2},?\d{4}")


def _mask(m):
    """Hides anything shaped like an ID, whatever its label says, but keeps dates and years."""
    s = m[0].rstrip(".,")
    if DATE_LIKE.fullmatch(s) or sum(c.isdigit() for c in s) < 4 or len(s) < 5:
        return m[0]
    return "[id]" + m[0][len(s):]


def redact(text):
    """What leaves this computer: the OCR text without emails, phone numbers, links and IDs. Names stay in."""
    text = "\n".join(l for l in text.split("\n") if not rules.SPECIMEN.search(l))
    text = re.sub(r"\S+@\S+\.\S+", "[email]", text)
    text = re.sub(r"https?://\S+", "[link]", text)
    text = re.sub(r"(?<![\w./-])(\+\d|0\d)[\d ()-]{6,}\d", lambda m: m[0] if DATE_LIKE.match(m[0]) or rules.DATE.match(m[0]) else "[number]", text)
    text = re.sub(rf"(?im)(^|[|•·])(\s*{rules.ID}\s*[:#.]?\s*)(?=\S*\d)[A-Z0-9-]{{5,}}", r"\1\2[id]", text)
    return re.sub(r"[A-Za-z0-9][A-Za-z0-9./_–-]{4,}", _mask, text)


def questions():
    from typesafe_sdk import Noul
    return {k: Noul(instructions=q["instructions"], criteria={"true": q["true"], "false": q["false"]}) for k, q in SETTINGS["questions"].items()}


def route(p, cutoffs=None):
    """Turns the five probabilities into certificate, resume, block or person, with a reason."""
    c = cutoffs or SETTINGS["cutoffs"]
    yes, no = (lambda k: p[k] >= c["yes"]), (lambda k: p[k] <= c["no"])
    good = yes("earned") or yes("resume")
    if not good:
        for k, why in (("failed", "the exam was not passed"), ("paperwork", "it is paperwork, not a certification")):
            if yes(k): return "block", why
        if no("earned") and no("resume") and no("course_only"): return "block", "it doesn't show a certification"
        return "person", "not sure what this is"
    if not (no("failed") and no("paperwork")): return "person", "the answers disagree"
    if yes("resume") and not yes("earned"): return "resume", None
    if not no("course_only"): return "person", "it may only be a course"
    return "certificate", None


class Reader:
    def __init__(self):
        from typesafe_sdk import TypeSafeClient
        self.client, self.model = TypeSafeClient(timeout=30), os.environ.get("JEV_MODEL", "jev-latest")

    def __call__(self, doc, path):
        r = self.client.system_one(state={"document_text": redact(ocr.text(doc))}, questions=questions(), model=self.model)
        p = {k: round(a.noul, 4) for k, a in r.nouls.items()}
        kind, reason = route(p)
        result = rules.extract(doc, kind if kind in ("certificate", "resume") else None)
        outcome = "block" if kind == "block" else "help" if kind == "person" else rules.finish(result)
        return dict(outcome=outcome, reason=reason, **result, answers=p, model=r.model, tokens=[r.usage.input_tokens or 0, r.usage.output_tokens or 0])
