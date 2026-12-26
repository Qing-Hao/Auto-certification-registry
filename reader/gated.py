"""The whole pipeline: Jev picks first, and only the files it is unsure about go to the LLM.

The LLM can't approve anything alone. Its values must be printed on the page, and Jev must not think the file is something else."""
import re, time

from . import jev, llm, logo, ocr, pick, rules

MONTHS = list(rules.MONTHS)


def printed(value, text):
    """Is this name or title on the page? Look-alike letters and spacing are ignored."""
    return bool(value) and "".join(rules.words(value)) in "".join(rules.words(text))


def date_printed(iso, lines):
    """Is this date on the page, in any way of writing it? Two lines are read together, because values can wrap."""
    year, month, day = map(int, iso.split("-"))
    for a, b in zip(lines, lines[1:] + [""]):
        parts = re.findall(r"\d+|[a-z]+", f"{a} {b}".lower())
        numbers = [int(p) for p in parts if p.isdigit()]
        named = any(p[:3] == MONTHS[month - 1] for p in parts if p.isalpha())
        if year in numbers and day in numbers and (named or numbers.count(month) > (month == day)):
            return True
    return False


def period_matches(item, text):
    """Is the expiry date the issue date plus a period stated on the page?"""
    if not item["issued"]: return False
    numbers = {w: n for n, w in enumerate("one two three four five".split(), 1)}
    periods = re.findall(rf"\b(\d+|{'|'.join(numbers)})[\s-]*(month|year)", text.lower())
    return any(item["expires"] == rules.add_months(item["issued"], (numbers.get(n) or int(n)) * (12 if unit == "year" else 1)) for n, unit in periods)


def unproven(result, doc):
    """The values that can't be found on the page."""
    text = ocr.text(doc); lines = [l for l in text.split("\n") if l.strip() and not rules.SPECIMEN.search(l)]
    text = "\n".join(lines); known = {c["name"] for _, c in rules.find_certifications([dict(text=text.replace("\n", " "))])}
    bad = [] if printed(result["name"], text) else ["name"]
    for i in result["items"]:
        if i["certification"] not in known: bad.append("certification")
        if i["issued"] and not date_printed(i["issued"], lines): bad.append("issue date")
        if i["expires"] and not date_printed(i["expires"], lines) and not period_matches(i, text): bad.append("expiry date")
        if i["credential_id"] and re.sub(r"\s", "", i["credential_id"]) not in re.sub(r"\s", "", text): bad.append("ID")
    return bad


def combine(first, second, doc):
    """What to do with a file that Jev was unsure about, given what the LLM says."""
    p = first["answers"]
    could_be = max(p["earned"], p["resume"]) >= 0.5
    other = any(p[k] >= 0.5 for k in jev.SETTINGS["questions"] if k not in ("earned", "resume", "course_only"))
    if second["outcome"] == "block" and not could_be and p["course_only"] < 0.5:  # a finished course is for a person
        return dict(first, outcome="block", reason=second["reason"])
    if second["outcome"] == "read" and could_be and not other and second["items"]:
        bad = unproven(second, doc)
        if not bad:
            return dict(first, outcome="read", reason=None, name=second["name"], items=second["items"], flags=sorted(set(second["flags"]) | {"read_by_llm"}))
        return dict(first, outcome="help", reason="not found on the page: " + ", ".join(bad))
    # Still for a person. Fill in what the LLM saw when Jev had nothing to pick from.
    if not any(i["certification"] for i in first["items"]) and second["items"]:
        return dict(first, outcome="help", name=first["name"] or second["name"], items=second["items"], flags=sorted(set(first["flags"]) | set(second["flags"])))
    return dict(first, outcome="help")


def logo_hint(doc, path):
    seen = {}
    for image, page in zip(ocr.pages(path), doc["pages"]):
        for l in logo.find(image.rotate(page["turn"], expand=True) if page["turn"] else image):
            seen.setdefault(l["seen"], l)
    return "; ".join(f"This page shows the {s} logo" + ("" if l["own"] else f", which suggests {l['provider']}") for s, l in seen.items()) or None


class Reader:
    def __init__(self, testing=False):
        logo.check()
        self.pick, self.llm = pick.Reader(), llm.Reader(testing)

    def __call__(self, doc, path, step=lambda name: None):
        """`step` is told which part starts, so that a screen can show it. `times` holds the seconds of each part."""
        times = {}

        def timed(name, work, *args):
            step(name); start = time.perf_counter()
            try: return work(*args)
            finally: times[name] = round(time.perf_counter() - start, 3)

        first = timed("jev", self.pick, doc, path)
        calls = [[first.pop("model"), first.pop("tokens")]]
        if first["outcome"] != "help":
            return dict(first, calls=calls, times=times)
        try:
            second = timed("llm", self.llm, doc, path)
        except Exception:  # the person can still finish it, so a failing LLM doesn't fail the file
            return dict(first, calls=calls, times=times, llm_said="unavailable")
        calls.append([second["model"], second["tokens"]])
        result = combine(first, second, doc)
        known = {c["name"] for c in rules.CATALOG}
        if result["outcome"] == "help" and not any(i["certification"] in known for i in result["items"]):
            result["hint"] = timed("logo", logo_hint, doc, path)
        return dict(result, calls=calls, times=times, llm_said=second["outcome"])
