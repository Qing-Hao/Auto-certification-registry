"""Code collects every possible value on the page, and Jev only picks which one is which.

Values are always copied from the page. Everything sent is built from `safe` text, in which IDs are placeholders."""
import json, re
from datetime import date, timedelta
from pathlib import Path

from . import jev, rules

SETTINGS = json.loads((Path(__file__).parent / "pick_questions.json").read_text(encoding="utf-8"))
NONE, NOTES, FIELDS = SETTINGS["none_option"], SETTINGS["option_notes"], list(SETTINGS["pick_one"])

# ---------- layout: which boxes belong together
def same_row(a, b):
    return abs(a["y"] + a["h"] / 2 - b["y"] - b["h"] / 2) < 0.5 * min(a["h"], b["h"])


def continues(a, b):
    """True when b is right under a, lined up with it and about as tall, like a wrapped line or a value under its label."""
    small, gap = min(a["h"], b["h"]), b["y"] - a["y"] - a["h"]
    lined_up = min(abs(a["x"] - b["x"]), abs(a["x"] + a["w"] / 2 - b["x"] - b["w"] / 2)) < a["h"]
    return lined_up and -0.5 * small < gap < 0.7 * small and max(a["h"], b["h"]) < 1.5 * small


def join(a, b, space):
    x, y = min(a["x"], b["x"]), min(a["y"], b["y"])
    return dict(text=a["text"] + space + b["text"], x=x, y=y, w=max(a["x"] + a["w"], b["x"] + b["w"]) - x, h=max(a["y"] + a["h"], b["y"] + b["h"]) - y)


def arrange(lines):
    """Puts the lines in reading order, so that columns don't interleave. `next` is the line that continues this one."""
    boxes = []
    for l in lines:  # one line that OCR cut into neighbouring boxes
        if boxes and same_row(boxes[-1], l) and abs(l["x"] - boxes[-1]["x"] - boxes[-1]["w"]) < 0.5 * l["h"]:
            boxes[-1] = join(boxes[-1], l, " ")
        else:
            boxes.append(dict(l))
    boxes = [b for b in boxes if not rules.SPECIMEN.search(b["text"])]
    for b in boxes: b["next"] = min((o for o in boxes if o is not b and continues(b, o)), key=lambda o: o["y"], default=None)
    for b in reversed(boxes):  # a value cut at a hyphen
        if b["next"] and re.search(r"[A-Za-z0-9][-/_]$", b["text"]):
            rest = b["next"]
            b.update(join(b, rest, ""), next=rest["next"]); boxes = [o for o in boxes if o is not rest]
            for o in boxes: o["next"] = o["next"] if o["next"] is not rest else None

    def in_table(a, b):  # both have a neighbour on their row, and those two are in one column: read it row by row
        beside = lambda box: [o for o in boxes if o is not box and same_row(o, box)]
        return any(abs(p["x"] - q["x"]) < p["h"] for p in beside(a) for q in beside(b))
    out, done = [], set()
    for b in boxes:
        while b and id(b) not in done:
            out.append(b); done.add(id(b))
            b = b["next"] if b["next"] and not in_table(b, b["next"]) else None
    return out


def notes(lines, line, text, start, end):
    """Where a candidate is printed: the words around it, and what is to its left and above it."""
    before = re.split(r"[|•·]", text[:start])[-1].split()[-8:]
    after = re.split(r"[|•·]", text[end:])[0].split()[:5]
    out = [NOTES["line"].format(text=" ".join([*before, text[start:end], *after]))] if before or after else []
    if not before:
        # Only words help: another date or ID next to it says nothing.
        others = [l for l in lines if l is not line and re.search(r"[^\W\d_]", re.sub(r"\[\w+\]", "", without_dates(l["safe"])))]
        left = [l for l in others if same_row(l, line) and l["x"] < line["x"]]
        above = [l for l in others if 0 < line["y"] - l["y"] < 2 * l["h"] + line["h"] and not same_row(l, line) and l["x"] < line["x"] + line["w"] and line["x"] < l["x"] + l["w"]]
        if left: out.append(NOTES["beside"].format(text=max(left, key=lambda l: l["x"])["safe"]))
        if above: out.append(NOTES["under"].format(text=max(above, key=lambda l: l["y"])["safe"]))
    return ". ".join(out)

# ---------- dates and validity periods
MONTH = (r"(jan(?:uary|uari)?|feb(?:ruary|ruari)?|mar(?:ch)?|mac|apr(?:il)?|may|mei|june?|jul(?:y|ai)?|aug(?:ust)?|ogos|sept?(?:ember)?"
         r"|o[ck]t(?:ober)?|nov(?:ember)?|de[cs](?:ember)?|dis(?:ember)?)")
MALAY = dict(mac="mar", mei="may", ogo="aug", okt="oct", dis="dec", des="dec")
ORDINALS = ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth "
            "twenty-first twenty-second twenty-third twenty-fourth twenty-fifth twenty-sixth twenty-seventh twenty-eighth twenty-ninth thirtieth thirty-first").split()
DAY = rf"(\d{{1,2}}|{'|'.join(sorted(ORDINALS, key=len, reverse=True))})(?:\s?(?:st|nd|rd|th))?"
START, END = r"(?:(?<=/\d{4}-)|(?<![A-Z\d/.-]))", r"(?!\d|/|[A-Z]\b|-(?!\d\d?/\d\d?/\d{4}))"  # not a part of an ID
DAY_FIRST = re.compile(rf"(?i:(?<![\w/]){DAY}|(?<=[a-z]){DAY})(?i:(?:\s*day)?(?:\s*of)?[\s,./-]*{MONTH}[\s,./-]*((?:19|20)\d\d(?!\d)|'?\d\d(?![\d:]|\s*{MONTH})))")
MONTH_FIRST = re.compile(rf"{MONTH}[\s./-]*{DAY}[\s,./-]*((?:19|20)\d\d)(?!\d)", re.I)
YEAR_FIRST = re.compile(START + r"((?:19|20)\d\d)\s?([-/.])\s?(\d{1,2})\s?\2\s?(\d{1,2})" + END)
NUMBERS = re.compile(START + r"(\d{1,2})\s?([-/.])\s?(\d{1,2})\s?\2\s?((?:19|20)?\d\d)" + END)
COUNTS = "one two three four five six seven eight nine ten eleven twelve".split()
PERIOD = re.compile(rf"\b(\d{{1,3}}|{'|'.join(COUNTS)})\s*(?:\(\w+\))?[\s-]*(day|month|year)s?\b", re.I)


def find_dates(text):
    """[(start, end, (ISO date or None, is it unclear))] for every full date, in any common way of writing it."""
    def named(day, month, year):
        day = ORDINALS.index(day.lower()) + 1 if day.lower() in ORDINALS else day
        month = month.lower()[:3]
        return rules.parse_date(f"{day} {MALAY.get(month, month)} {year if len(year) == 4 else '20' + year[-2:]}")
    hits = [(m.start(), m.end(), named(m[1] or m[2], m[3], m[4])) for m in DAY_FIRST.finditer(text)]
    hits += [(m.start(), m.end(), named(m[2], m[1], m[3])) for m in MONTH_FIRST.finditer(text)]
    hits += [(m.start(), m.end(), rules.parse_date(f"{m[1]}-{int(m[3]):02}-{int(m[4]):02}")) for m in YEAR_FIRST.finditer(text)]
    # A two-digit year can't be told from a day, so 25/04/26 is always unclear.
    hits += [(m.start(), m.end(), rules.parse_date(f"{m[1]}/{m[3]}/{m[4]}") if len(m[4]) == 4 else (None, True)) for m in NUMBERS.finditer(text)]
    out = []
    for hit in sorted(hits, key=lambda h: (h[0], -h[1])):
        if not out or hit[0] >= out[-1][1]: out.append(hit)
    return out


def without_dates(text):
    """The same text with every date blanked out, at the same length."""
    for start, end, _ in find_dates(text): text = text[:start] + "|" * (end - start) + text[end:]
    return text


def find_periods(text):
    """'2 years from award' and 'valid for 12 months', as (count, unit). Short spells of days are left out."""
    for m in PERIOD.finditer(text):
        count, unit = int(m[1]) if m[1].isdigit() else COUNTS.index(m[1].lower()) + 1, m[2].lower()
        if unit != "day" or count >= 30: yield m.start(), m.end(), (count, unit)


def add_period(iso, period):
    count, unit = period
    if unit == "day": return (date.fromisoformat(iso) + timedelta(days=count)).isoformat()
    return rules.add_months(iso, count * (12 if unit == "year" else 1))

# ---------- IDs, and the text that may leave this computer
EMAIL = re.compile(r"\S+@\S+")
LINK = re.compile(r"(?:https?:/*|www\.)\S+|(?:[\w-]+\.)+[a-z]{2,}/\S*|(?:[\w-]+\.){2,}[a-z]{2,}\b|[\w-]+\.(?:com|org|net|io|dev|me|my|ai|app|co)\b")
STUCK_LABEL = re.compile(r"\b(certificate|credential|number|reference|code|no\.|ref\.)(?=[A-Z0-9/-]*\d)", re.I)
LABEL_BEFORE = re.compile(rf"\b({rules.ID}|serial|licen[cs]e|number|no\.?|code)\s*[:#.]?\s*$", re.I)
GROUP = r"(?=[A-Z]*\d)[A-Z0-9]{3,6}"
ID_LIKE = re.compile(rf"(?<![\w./-])(?:\+\d|\(?0\d)[\d ()-]{{6,}}\d"  # phone numbers too: a placeholder hides them just as well
                     rf"|\b(?:(?!NO |ID |REF )[A-Z]{{2,4}} )?{GROUP}(?: {GROUP})+(?![\w/-])"
                     rf"|[A-Za-z0-9](?:[A-Za-z0-9._/#–-]|(?<=[0-9a-f]-) (?=[0-9a-f]*\d))*[A-Za-z0-9]")
NOT_ID = re.compile(rf"(?:19|20)\d\d(?:[-–/ ](?:(?:19|20)\d\d|\d\d))*|\d+\.\d\d?|{MONTH}\W?\d{{4}}", re.I)
CODES = [rules.words(c) for cert in rules.CATALOG for c in cert.get("codes", [])]


def is_id(s, labelled):
    digits = sum(c.isdigit() for c in s)
    if not digits or NOT_ID.fullmatch(s) or any(rules.words(part) in CODES for part in s.split()): return False
    return len(s) >= 5 and digits >= 3 or len(s) >= 8 and digits >= 2 and sum(c.isupper() for c in s) >= 2 or labelled and len(s) >= 4


def hide(text, ids):
    """The text without emails, links and IDs. Every ID gets its own placeholder, which is added to `ids`."""
    def swap(m):
        value = m[0].replace("- ", "-")
        if not is_id(value, bool(LABEL_BEFORE.search(m.string[:m.start()]))): return m[0]
        if value not in ids.values(): ids[f"[ID{len(ids) + 1}]"] = value
        return next(tag for tag, v in ids.items() if v == value)

    def swap_link(m):
        last = re.split(r"[/=]", m[0].rstrip("/.,"))[-1]
        tag = ID_LIKE.sub(swap, last) if ID_LIKE.fullmatch(last) else ""
        return f"[link] {tag}" if tag.startswith("[ID") else "[link]"

    def clean(part):
        part = LINK.sub(swap_link, EMAIL.sub("[email]", STUCK_LABEL.sub(r"\1 ", part)))
        return jev.redact("".join(p if p.startswith("[") else ID_LIKE.sub(swap, p) for p in re.split(r"(\[\w+\])", part)))
    out, at = "", 0
    for start, end, _ in find_dates(text):  # dates stay readable
        out += clean(text[at:start]) + text[start:end]; at = end
    return out + clean(text[at:])

# ---------- names
LINKING = re.compile(r"(bin|binti|bte?|b|ibn|anak|ak|a/[lpi1]|[sd]/o|al|el|de|da|dos|del|der|di|la|van|von|ter|@)\.?", re.I)
NAME_WORD = re.compile(r"['‘’]?[^\W\d_]+(?:[.'’/@-][^\W\d_]*)*")
# Words that end a name. Those in COULD_BE_NAMES are also Asian names, so runs are tried both with and without them.
COULD_BE_NAMES = set("to on in an do so my he she".split())
NOT_NAMES = COULD_BE_NAMES | rules.HEADINGS | set("""
a and are as at be been by for from had has have he her his if is it its let not of or she that the their this was we were who whose with you your upon under
mr mrs ms miss mdm dr prof encik puan cik dear hi hello congratulations
achieved admitted attended award awarded awards awarding certificate certificates certification certifications certified certifies certify completed completing completion conferred confirm
confirmed credential credentials earned expires expired expiry expiration granted hereby holder issue issued issuer met passed passing presented recipient recognised recognition recognized
renew satisfied satisfying successfully valid validity verification verified verify fulfilled demonstrated obtained qualified declared proudly attests acknowledges
accreditation achievement assessment associate authority board body candidate chair chairman chairperson chief code council country date department director examination examiner examining exam
executive founder general global head id instructor learner lead learning level manager managing member name no number officer operations participant practitioner president professional program programme
provider qualification recipient ref reference registrar requirement requirements result score secretary senior serial signature signatory signed specialist statement status student title trainer
training type vice
monday tuesday wednesday thursday friday saturday sunday mon tue wed thu fri
academy bhd company corporation foundation inc institute limited llc ltd plt sdn university""".split())
PREFIXES = "Mc Mac Fitz De Del Di Da Du La Le Van Von El Al Jo".split()  # McDonald and DeSouza are one word
GLUED = re.compile(r"(?<=[^\W\d_])(?=(?i:binti|[as]/[lpo]|d/o)\b)|(?<=[a-z])(?=[A-Z])")
KNOWN = [rules.words(n) for c in rules.CATALOG for n in (c["name"], *c.get("codes", []))]
PROVIDER = re.compile(rf"\b({'|'.join({re.escape(c['provider']) for c in rules.CATALOG})})\b", re.I)


def in_catalogue(s):
    w = rules.words(s)
    return any(w == k[i:i + len(w)] for k in KNOWN for i in range(len(k) - len(w) + 1))


def tidy_name(s):
    """The name with single spaces, and with words that OCR stuck together taken apart: SyedOmar becomes Syed Omar."""
    out, *rest = GLUED.split(re.sub(r"\s*,\s*", ", ", " ".join(s.split())).strip(" .,"))
    for part in rest: out += part if re.split(r"\W", out)[-1] in PREFIXES else " " + part
    return re.sub(r"\ba/[I1|](?=\s)", "a/l", out)  # "anak lelaki", in which OCR often misreads the l


def find_names(text):
    """Every run of capitalised words, two runs joined by a comma ("Ooi, Shereen"), and single words that have a line to themselves."""
    text = PROVIDER.sub(lambda m: "|" * len(m[0]), without_dates(text))
    words = list(re.finditer(r"\[\w*\]|[^\s|•·,;:()\[\]\"“”!?*]+|[^\s]", text))
    plain = lambda m: re.sub(r"['’]s$", "", m[0]).strip(".'‘’").lower()
    capital = lambda m: m[0].lstrip("'‘’")[:1].isupper() and bool(NAME_WORD.fullmatch(m[0]))
    runs = set()
    for stops in (NOT_NAMES, NOT_NAMES - COULD_BE_NAMES):
        run = []
        for m in [*words, None]:
            if m and (capital(m) and plain(m) not in stops or run and LINKING.fullmatch(m[0])): run.append(m)
            if not m or not run or run[-1] is not m or re.search(r"['’]s$", m[0]) or m[0].endswith(".") and len(plain(m)) > 4:  # the run ends here
                while run and not capital(run[-1]): run.pop()
                if 1 <= len(run) <= 10: runs.add((run[0].start(), run[-1].end() - (2 if re.search(r"['’]s$", run[-1][0]) else 0)))
                run = []
    spans = {(a, b) for a, b in runs if " " in tidy_name(text[a:b]) or len(words) == 1 and b - a > 2}
    # Letters after a name in ordinary case, such as "Ann Lee, PMP", are a title and not a name.
    spans |= {(a, d) for a, b in runs for c, d in runs if re.fullmatch(r"\s*,\s*", text[b:c]) and text[a:b].isupper() == text[c:d].isupper()}
    for start, end in sorted(spans):
        if not in_catalogue(text[start:end]): yield start, end, tidy_name(text[start:end])

# ---------- candidates
def prepare(doc):
    """Pages of lines in reading order, each with `safe` text, and the IDs behind the placeholders."""
    ids, pages = {}, [arrange(p["lines"]) for p in doc["pages"]]
    for lines in pages:
        for l in lines: l["safe"] = hide(l["text"], ids)
    for lines in pages:  # an ID that was only recognised once, because it had a label there
        for l in lines:
            for tag, value in ids.items(): l["safe"] = re.sub(rf"(?<!\w){re.escape(value)}(?!\w)", tag, l["safe"])
    return pages, ids


def scan(lines, find):
    """Runs a finder on every line, and on every line together with the next one for values that wrap."""
    for l in lines:
        for start, end, value in find(l["safe"]): yield l, l["safe"], start, end, value
        if l["next"]:
            text, cut = f"{l['safe']} {l['next']['safe']}", len(l["safe"])
            for start, end, value in find(text):
                if start < cut < end and l["safe"] != l["next"]["safe"]: yield l, text, start, end, value


def candidates(lines, ids):
    """For every field, the options as {what Jev sees: {value, line, note}}. The same value printed twice is one option."""
    def collect(find, key=lambda shown, value: shown):
        out, same = {}, {}
        for line, text, start, end, value in scan(lines, find):
            shown = key(" ".join(text[start:end].split()), value)
            shown = same.setdefault(shown if str(value).startswith("(None") else str(value).casefold(), shown)  # dates without a clear value stay apart
            note = notes(lines, line, text, start, end)
            if shown not in out: out[shown] = dict(value=value, line=line, note=note)
            elif note not in out[shown]["note"]: out[shown]["note"] = "; ".join(filter(None, [out[shown]["note"], note]))
        return out
    dates = collect(find_dates)
    certs, wrapped = {}, [[l, l["next"], l["next"]["next"]] for l in lines if l["next"]]
    for order in (lines, sorted(lines, key=lambda l: l["y"]), *([l for l in w if l] for w in wrapped)):  # a name may only be whole in one of these orders
        for i, cert in rules.find_certifications([dict(text=l["safe"]) for l in order]):
            line = order[i]
            certs.setdefault(cert["name"], dict(value=cert, line=line, note=NOTES["line"].format(text=line["safe"])))
    return dict(name=collect(find_names, lambda shown, value: value), certification=certs, issued=dates, expires={**dates, **collect(find_periods)},
                credential_id=collect(lambda t: [(m.start(), m.end(), ids[m[0]]) for m in re.finditer(r"\[ID\d+\]", t)]))

# ---------- the request
def document_text(pages):
    out = []
    for n, lines in enumerate(pages, 1):
        if len(pages) > 1: out.append(SETTINGS["page_heading"].format(page=n) + "\n")
        for a, b in zip(lines, [*lines[1:], None]): out.append(a["safe"] + (" | " if b and same_row(a, b) and a["x"] < b["x"] else "\n"))
    return "".join(out).strip()


def held_options(found):
    """Known certifications anywhere in the document, each asked about once."""
    out = {}
    for page in found:
        for name, c in page["certification"].items(): out.setdefault(name, c)
    return list(out.values())


def questions(found):
    from typesafe_sdk import Choice, Noul
    yes_no = lambda q, **fill: Noul(instructions=q["instructions"].format(**fill), criteria={"true": q["true"].format(**fill), "false": q["false"].format(**fill)})
    out = jev.questions()
    for n, page in enumerate(found, 1):
        for field, q in SETTINGS["pick_one"].items():
            if page[field]:
                prefix = SETTINGS["page_prefix"].format(page=n) if len(found) > 1 else ""
                out[f"{field}_{n}"] = Choice(instructions=prefix + q["instructions"] + SETTINGS["added_to_every_pick"], criteria={**{k: c["note"] or None for k, c in page[field].items()}, NONE: q["none"]})
        if n > 1: out[f"new_certificate_{n}"] = yes_no(SETTINGS["yes_or_no"]["new_certificate"], page=n)
    for n, c in enumerate(held_options(found), 1): out[f"held_{n}"] = yes_no(SETTINGS["yes_or_no"]["held"], certification=c["value"]["name"])
    return out

# ---------- from picks to a result
def read_id(raw, provider):
    """The ID, corrected when the provider's format is known, and whether it matches that format. Same as in rules.py."""
    fmt, joined = rules.ID_FORMATS.get(provider), raw.replace(" ", "")
    if not fmt: return raw, False
    fixed = joined.lower().translate(str.maketrans("loi", "101")) if fmt is rules.UUID else joined.translate(str.maketrans("OolI", "0011"))
    return (fixed, True) if fmt.match(fixed) else (raw, False)


def certificate(picked, lines, hidden):
    """One certificate from {field: (candidate or None, probability)}. Returns name, item, flags, evidence and the fields Jev wasn't sure of."""
    value = {f: c and c["value"] for f, (c, _) in picked.items()}
    unsure = {f for f, (_, p) in picked.items() if p < SETTINGS["cutoffs"]["pick"]}
    ev = {f: rules.evidence(c["line"], f"picked by Jev, probability {p:.2f}") for f, (c, p) in picked.items() if c}
    cert, flags = value["certification"] or {}, set()
    item = dict(certification=cert.get("name"), provider=cert.get("provider"), issued=None, expires=None, credential_id=None)
    page = "".join(rules.words(" ".join(l["text"] for l in lines)))
    if not cert: flags.add("new_certification")
    elif "".join(rules.words(cert["provider"])) not in page: flags.add("provider_not_on_page")

    for field in ("issued", "expires"):
        got = value[field]
        if got and isinstance(got[0], int):  # a validity period
            if item["issued"]: item[field] = add_period(item["issued"], got)
        elif got:
            item[field] = got[0]
            if not got[0]: flags.add("ambiguous_date")
    if not item["expires"] or "expires" in unsure: flags.add("confirm_expiry")
    if item["issued"] and item["expires"] and item["expires"] <= item["issued"]: flags.add("dates_out_of_order")

    if value["credential_id"]:
        item["credential_id"], matches = read_id(value["credential_id"], item["provider"])
        if not matches and re.search(r"[IlO]", item["credential_id"]): flags.add("check_id")
        if hidden.strip() and re.sub(r"\s+", "", item["credential_id"]).lower() not in re.sub(r"\s+", "", hidden).lower(): flags.add("hidden_text_differs")
    if "credential_id" in unsure: flags.add("check_id")
    return value["name"], item, flags, ev, unsure - {"expires", "credential_id"}  # those two have a flag of their own


def certificates(pages, picks, p, hidden):
    """Joins pages that belong together, then reads each certificate."""
    cut, groups, unsure = SETTINGS["cutoffs"], [], set()
    for n, (lines, picked) in enumerate(zip(pages, picks), 1):
        new = p.get(f"new_certificate_{n}", 1)
        if cut["no"] < new < cut["yes"]: unsure.add("which pages belong together")
        if new >= 0.5: groups.append((dict(picked), list(lines)))
        else:  # this page only fills what the page before it left open
            groups[-1][0].update({f: pick for f, pick in picked.items() if pick[0] and not groups[-1][0][f][0]}); groups[-1][1].extend(lines)
    name, items, flags, evs = None, [], set(), []
    for picked, lines in groups:
        n, item, f, ev, doubts = certificate(picked, lines, hidden)
        if n or item["certification"]:
            name = name or n; items.append(item); flags |= f; evs.append(ev); unsure |= doubts
            if n and rules.words(n) != rules.words(name): flags.add("different_names")
    return dict(name=name, items=items, flags=sorted(flags), evidence=evs, kind="certificate"), unsure


def resume(found, picks, p):
    """The person, and every known certification that Jev says they hold."""
    cut, unsure = SETTINGS["cutoffs"], set()
    top, sure = next((k["name"] for k in picks if k["name"][0]), (None, 1))
    if sure < cut["pick"]: unsure.add("name")
    ev, items = {"name": rules.evidence(top["line"], f"picked by Jev, probability {sure:.2f}")} if top else {}, []
    for n, c in enumerate(held_options(found), 1):
        held = p[f"held_{n}"]
        if cut["no"] < held < cut["yes"]: unsure.add(c["value"]["name"])
        if held >= 0.5:
            items.append(dict(certification=c["value"]["name"], provider=c["value"]["provider"], issued=None, expires=None, credential_id=None))
            ev[f"certification {len(items)}"] = rules.evidence(c["line"], f"held according to Jev, probability {held:.2f}")
    return dict(name=top and top["value"], items=items, flags=["confirm_expiry", "no_certificate_yet"] if items else [], evidence=[ev], kind="resume"), unsure


class Reader(jev.Reader):
    def __call__(self, doc, path):
        pages, ids = prepare(doc)
        found = [candidates(lines, ids) for lines in pages]
        r = self.ask(document_text(pages), questions(found))
        p = {k: round(a.noul, 4) for k, a in r.nouls.items()}
        chosen = {k: (a.choice, round(a.probabilities[a.choice], 4)) for k, a in r.choices.items()}
        # A field without candidates was not asked about, which counts as a sure "none".
        picks = [{f: (page[f].get(choice), sure) for f in FIELDS for choice, sure in [chosen.get(f"{f}_{n}", (NONE, 1))]} for n, page in enumerate(found, 1)]

        kind, reason = jev.route(p, known=any(page["certification"][0] for page in picks))
        is_resume = kind == "resume" or kind != "certificate" and p["resume"] > p["earned"]
        result, unsure = resume(found, picks, p) if is_resume else certificates(pages, picks, p, doc["hidden_text"])
        outcome = "block" if kind == "block" else "help" if kind == "person" or unsure else rules.finish(result)
        if unsure and not reason: reason = "not sure about: " + ", ".join(sorted(unsure))
        return dict(outcome=outcome, reason=reason, **result, answers={**p, **{k: list(c) for k, c in chosen.items()}}, model=r.model, tokens=[r.usage.input_tokens or 0, r.usage.output_tokens or 0])
