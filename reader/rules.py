"""Gate 2: finds the details with rules. Every value keeps the text, position and rule it came from."""
import json, re
from datetime import date
from pathlib import Path

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
SPECIMEN = re.compile(r"test specimen|not a real (certificate|document)", re.I)

# ---------- text helpers
def words(s):
    """Lowercase words in which look-alike characters are the same: I, l and 1 match, so do O and 0."""
    return re.findall(r"[a-z0-9]+", s.lower().replace("|", "l").translate(str.maketrans("i10", "llo")))


ENTRIES = sorted(((words(n), c) for c in CATALOG for n in [c["name"], *c.get("codes", [])]), key=lambda e: -len("".join(e[0])))


def find_certifications(lines):
    """Known certifications in order of appearance, longest name first so that 'Pro II' isn't also 'Pro I'."""
    toks = [(w, i) for i, l in enumerate(lines) for w in words(l["text"])]
    used, found = set(), []
    for want, cert in ENTRIES:
        n = len(want)
        for k in range(len(toks) - n + 1):
            if [t for t, _ in toks[k:k + n]] == want and not used & set(range(k, k + n)):
                used |= set(range(k, k + n))
                found.append((toks[k][1], cert))
    if not found:  # words stuck together by OCR
        joined = [("".join(words(l["text"])), i) for i, l in enumerate(lines)]
        for want, cert in ENTRIES:
            hit = next((i for t, i in joined if len("".join(want)) >= 10 and t == "".join(want)), None)
            if hit is not None:
                found.append((hit, cert)); break
    seen, out = set(), []
    for i, cert in sorted(found, key=lambda f: f[0]):
        if cert["name"] not in seen:
            seen.add(cert["name"]); out.append((i, cert))
    return out


def catalog_name(s):
    """The official name and provider for something a reader returned, or None."""
    hits = find_certifications([dict(text=s or "")])
    return hits[0][1] if hits else None

# ---------- dates
MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
DATE = re.compile(rf"(?P<y1>\d{{4}})-(?P<m1>\d\d)-(?P<d1>\d\d)|(?P<d2>\d{{1,2}})\s*{MON.replace('(', '(?P<n2>', 1)}\s*,?\s*(?P<y2>\d{{4}})"
                  rf"|{MON.replace('(', '(?P<n3>', 1)}\s*(?P<d3>\d{{1,2}})\s*,?\s*(?P<y3>\d{{4}})|(?P<a>\d{{1,2}})[/.](?P<b>\d{{1,2}})[/.](?P<y4>\d{{4}})", re.I)


def parse_date(s):
    """(ISO date or None, is it ambiguous). 03/04/2026 is ambiguous; 25/04/2026 is not."""
    m = DATE.search(s)
    if not m:
        return None, False
    g = m.groupdict()
    if g["y1"]: y, mo, d = g["y1"], g["m1"], g["d1"]
    elif g["y2"]: y, mo, d = g["y2"], MONTHS[g["n2"].lower()[:3]], g["d2"]
    elif g["y3"]: y, mo, d = g["y3"], MONTHS[g["n3"].lower()[:3]], g["d3"]
    else:
        a, b, y = int(g["a"]), int(g["b"]), g["y4"]
        if a <= 12 and b <= 12 and a != b:
            return None, True
        d, mo = (a, b) if a > 12 or a == b else (b, a)
    try:
        return date(int(y), int(mo), int(d)).isoformat(), False
    except ValueError:
        return None, False


def add_months(iso, n):
    y, m, d = map(int, iso.split("-"))
    m += n; y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    while True:
        try:
            return date(y, m, d).isoformat()
        except ValueError:
            d -= 1

# ---------- fields on a certificate page
ISSUED = r"(issued(\s*on)?|issue\s*date|date\s*issued|certification\s*date|earned(\s*on)?|awarded\s*on|date\s*earned)"
EXPIRES = r"(expires(\s*on)?|expiry(\s*date)?|expiration\s*date|valid\s*(until|through|thru|to)|current\s*through)"
ID = r"(credential\s*id|certificate\s*(no\.?|number|id)|certification\s*(id|number)|verification\s*(code|number)|credential|ref(erence)?\.?|id)"
AWARD_BEFORE = re.compile(r"^(this\s*(is\s*to\s*)?certif(y|ies)\s*that|(is\s*)?(awarded|presented|granted)\s*to|is\s*awarded\s*to)\W*(?P<rest>.*)$", re.I)
AWARD_AFTER = re.compile(r"^has\s*(successfully\s*)?(achieved|completed|earned|passed|met)", re.I)
UUID = re.compile(r"^[0-9a-f]{8}-([0-9a-f]{4}-){3}[0-9a-f]{12}$")
ID_FORMATS = {"Red Hat": re.compile(r"^\d{3}-\d{3}-\d{3}$"), "Workato": UUID, "CloudBees": UUID}


def labelled(lines, label):
    """Text after a label. The label must start a line or a part of it, so a label inside a sentence is ignored."""
    for i, l in enumerate(lines):
        for part in re.split(r"\s*[|•·]\s*", l["text"]):
            m = re.match(rf"\s*{label}\s*[:#.]?\s*(?P<value>.*)$", part, re.I)
            if m:
                value = m["value"].strip()
                yield l, value or (lines[i + 1]["text"] if i + 1 < len(lines) else "")


def person_like(s):
    return bool(re.fullmatch(r"[^\W\d_][\w.'’/@-]*(\s+[^\W\d_][\w.'’/@-]*){0,7}", s.strip())) and not re.search(r"certif|credential|award|academy|inc\b", s, re.I)


def tidy_name(s):
    s = s.strip(" .,")
    return s if " " in s else re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)


def evidence(line, rule):
    return dict(text=line["text"], box=[round(line[k]) for k in "xywh"], rule=rule)


def certificate(lines, hidden=""):
    """Reads one certificate page. Returns name, item, flags and evidence."""
    flags, ev, name = set(), {}, None
    item = dict(certification=None, provider=None, issued=None, expires=None, credential_id=None)
    for i, l in enumerate(lines):
        m = AWARD_BEFORE.match(l["text"].strip())
        near = m and next(((c, l2) for c, l2 in [(m["rest"], l)] + ([(lines[i + 1]["text"], lines[i + 1])] if i + 1 < len(lines) else []) if person_like(c)), None)
        if not near and AWARD_AFTER.match(l["text"].strip()) and i and person_like(lines[i - 1]["text"]):
            near = (lines[i - 1]["text"], lines[i - 1])
        if near:
            name = tidy_name(near[0]); ev["name"] = evidence(near[1], "next to the award wording"); break

    known = find_certifications(lines)
    if known:
        i, cert = known[0]
        item.update(certification=cert["name"], provider=cert["provider"]); ev["certification"] = evidence(lines[i], "known certification")
        if "".join(words(cert["provider"])) not in "".join(words(" ".join(l["text"] for l in lines))):
            flags.add("provider_not_on_page")
    else:
        at = next((i for i, l in enumerate(lines) if AWARD_AFTER.match(l["text"].strip())), None)
        if at is not None and at + 1 < len(lines):
            item["certification"] = lines[at + 1]["text"].strip(); ev["certification"] = evidence(lines[at + 1], "line after the award wording")
            if at + 2 < len(lines):
                item["provider"] = re.sub(r"^(awarded|issued)\s*by\s*", "", lines[at + 2]["text"], flags=re.I).strip(); ev["provider"] = evidence(lines[at + 2], "line after the certification")
            flags.add("new_certification")

    for field, label in (("issued", ISSUED), ("expires", EXPIRES)):
        for l, value in labelled(lines, label):
            iso, unclear = parse_date(value)
            if unclear: flags.add("ambiguous_date")
            if iso or unclear:
                item[field] = iso; ev[field] = evidence(l, "date after its label"); break
    if not item["expires"]:
        for l in lines:
            m = re.search(r"valid\s*for\s*(\d+)\s*(month|year)s?", l["text"], re.I)
            if m and item["issued"]:
                item["expires"] = add_months(item["issued"], int(m[1]) * (12 if m[2].lower() == "year" else 1)); ev["expires"] = evidence(l, "issue date plus the stated period"); break
    if not item["expires"]: flags.add("confirm_expiry")
    if item["issued"] and item["expires"] and item["expires"] <= item["issued"]: flags.add("dates_out_of_order")

    for l, value in labelled(lines, ID):
        raw = re.sub(r"\s+", "", value)
        if not re.fullmatch(r"[A-Za-z0-9-]{5,}", raw) or not re.search(r"\d", raw): continue
        fmt = ID_FORMATS.get(item["provider"])
        fixed = raw.lower().translate(str.maketrans("loi", "101")) if fmt is UUID else raw.translate(str.maketrans("OolI", "0011")) if fmt else raw
        ok = bool(fmt and fmt.match(fixed))
        item["credential_id"] = fixed if ok else raw; ev["credential_id"] = evidence(l, "ID after its label" + (", matches the provider's format" if ok else ""))
        if not ok and re.search(r"[IlO]", raw): flags.add("check_id")
        break
    if hidden.strip() and item["credential_id"] and item["credential_id"].lower() not in re.sub(r"\s+", "", hidden).lower():
        flags.add("hidden_text_differs")
    return name, item, flags, ev

# ---------- resumes
HEADINGS = {"experience", "work experience", "education", "skills", "certifications", "certified", "contact", "summary", "projects", "referee", "references", "employment"}
NOT_YET = re.compile(r"studying|preparing|in progress|planned|planning|pursuing|expected|working towards", re.I)


def is_resume(lines):
    return len({l["text"].strip().lower().rstrip(":") for l in lines} & HEADINGS) >= 2


def resume(lines):
    held = [(i, c) for i, c in find_certifications([l if not NOT_YET.search(l["text"]) else {**l, "text": ""} for l in lines])]
    top = max((l for l in lines if person_like(l["text"]) and " " in l["text"].strip() and l["text"].strip().lower() not in HEADINGS), key=lambda l: l["h"], default=None)
    items = [dict(certification=c["name"], provider=c["provider"], issued=None, expires=None, credential_id=None) for _, c in held]
    ev = {f"certification {n + 1}": evidence(lines[i], "known certification") for n, (i, _) in enumerate(held)}
    if top: ev["name"] = evidence(top, "largest name on the resume")
    return top and tidy_name(top["text"]), items, {"no_certificate_yet", "confirm_expiry"} if items else set(), ev

# ---------- whole file
def extract(doc, kind=None):
    """kind is 'certificate' or 'resume' when another gate already decided it."""
    pages = [[l for l in p["lines"] if not SPECIMEN.search(l["text"])] for p in doc["pages"]]
    everything = [l for p in pages for l in p]
    if kind == "resume" or (kind is None and is_resume(everything)):
        name, items, flags, ev = resume(everything)
        return dict(name=name, items=items, flags=sorted(flags), evidence=[ev], kind="resume")
    name, items, flags, evs = None, [], set(), []
    for lines in pages:
        n, item, f, ev = certificate(lines, doc["hidden_text"])
        if n or item["certification"]:
            name = name or n; items.append(item); flags |= f; evs.append(ev)
            if n and name != n: flags.add("different_names")
    return dict(name=name, items=items, flags=sorted(flags), evidence=evs, kind="certificate")


def finish(result):
    """Read when every must-have was found, otherwise it needs a person."""
    complete = result["name"] and result["items"] and all(i["certification"] and i["provider"] for i in result["items"])
    return "read" if complete and not {"new_certification", "different_names"} & set(result["flags"]) else "help"


# The block layer of the rules-only setup: fixed wording, and nothing smarter.
BLOCK = {"failed exam": r"\bno\s*pass\b|did not pass|not awarded|no certification was awarded|\bfailed\b", "invoice": r"\binvoice\b|\breceipt\b|payment due",
         "booking": r"exam is (booked|confirmed)|booking|your .*exam.*(booked|confirmed)", "attendance": r"attendance|participation|took part"}


def decide(doc):
    text = "\n".join(l["text"] for p in doc["pages"] for l in p["lines"] if not SPECIMEN.search(l["text"]))
    lines = text.split("\n")
    result = extract(doc)
    reason = next((k for k, v in BLOCK.items() if re.search(v, text, re.I)), None)
    awarded = any(AWARD_BEFORE.match(l.strip()) or AWARD_AFTER.match(l.strip()) for l in lines) or re.search(r"certificate of", text, re.I)
    if reason:
        outcome = "block"
    elif result["kind"] == "resume":
        outcome, reason = (finish(result), None) if result["items"] else ("block", "resume without certifications")
    elif awarded:
        outcome = finish(result)
    else:
        outcome, reason = ("help", None) if result["items"] and result["items"][0]["certification"] else ("block", "nothing says a certification was awarded")
    return dict(outcome=outcome, reason=reason, **result)
