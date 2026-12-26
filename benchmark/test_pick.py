"""Run with: pytest -q test_pick.py. Add -s to see the recall table. Nothing here contacts Jev: a stub on this computer answers."""
import json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from reader import jev, ocr, pick, rules
from score import FIELDS, same, score_file

HERE = Path(__file__).parent
SETS = [("samples", "answers.json"), ("samples-blind", "answers-blind.json")]
MISREAD = {("T11", "credential_id"), ("T12", "credential_id")}  # OCR confuses I, l and 1 in these two IDs, and check_id warns about it
L = lambda *t: [dict(text=x, x=0, y=i * 60, w=300, h=20) for i, x in enumerate(t)]
D = lambda *pages: dict(pages=[dict(turn=0, lines=L(*p)) for p in pages], hidden_text="", seconds=0)
CERT = ("Dynatrace", "This certifies that", "Farid Hakimi", "has successfully achieved", "Dynatrace Associate", "Issued: 14 May 2026", "Expires: 14 May 2028", "Credential ID: DT-AS-204817")


def cases(folder, answers):
    for case in json.loads((HERE / answers).read_text(encoding="utf-8")): yield case, ocr.read(HERE / folder / case["file"])


def right(field, item, c):
    """Is this candidate the correct answer for the field?"""
    v = c["value"]
    if field == "certification": return v["name"] == item["certification"]
    if field in ("issued", "expires"):
        if isinstance(v[0], int): return bool(item["issued"] and item["expires"]) and pick.add_period(item["issued"], v) == item["expires"]
        return bool(v[0]) and v[0] == item[field]
    return same(field, v, item[field])


def options(doc):
    pages, ids = pick.prepare(doc)
    return [pick.candidates(lines, ids) for lines in pages]


@pytest.fixture
def jev_stub(monkeypatch):
    """A local server that answers with `stub.picks` and `stub.yes`; anything not mentioned is 'none of these' or no. Picks in `stub.unsure` get 0.5."""
    stub = SimpleNamespace(picks={}, yes={"earned": .97}, sure=.97, unsure=set(), bodies=[])
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"])).decode(); stub.bodies.append(raw)
            answers = {}
            for k, q in json.loads(raw)["questions"].items():
                if q["type"] == "noul": answers[k] = dict(type="noul", noul=stub.yes.get(k, .01)); continue
                choice = stub.picks.get(k, pick.NONE); assert choice in q["criteria"] and pick.NONE in q["criteria"]
                sure = .5 if k in stub.unsure else stub.sure
                answers[k] = dict(type="choice", choice=choice, confidence=sure, probabilities={o: sure if o == choice else 0.0 for o in q["criteria"]})
            data = json.dumps(dict(model="jev-test", usage=dict(input_tokens=900, output_tokens=5), answers=answers)).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    s = HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    for k, v in dict(TYPESAFE_BASE_URL=f"http://127.0.0.1:{s.server_port}", TYPESAFE_API_KEY="test", NO_PROXY="127.0.0.1").items(): monkeypatch.setenv(k, v)
    yield stub
    s.shutdown()


FARID = dict(name_1="Farid Hakimi", certification_1="Dynatrace Associate", issued_1="14 May 2026", expires_1="14 May 2028", credential_id_1="[ID1]")


# ---------- the real test files
@pytest.mark.parametrize("folder,answers", SETS)
def test_recall(folder, answers):
    """The correct answer must be among the candidates, or Jev can't pick it."""
    asked, found, missed = dict.fromkeys(FIELDS, 0), dict.fromkeys(FIELDS, 0), set()
    for case, doc in cases(folder, answers):
        pages = options(doc)
        # An unclear date has no right value; it has to be offered so that it can be flagged.
        checks = [("name", any(right("name", case, c) for p in pages for c in p["name"].values()))] if case["name"] else []
        for item in case["items"]:
            unclear = "ambiguous_date" in case["flags"]
            for f in ("certification", "issued", "expires", "credential_id"):
                if f == "certification" and "new_certification" in case["flags"]: continue
                if item[f]: checks.append((f, any(right(f, item, c) for p in pages for c in p[f].values())))
                elif unclear and f in ("issued", "expires"): checks.append((f, any(c["value"] == (None, True) for p in pages for c in p[f].values())))
        for f in {f for f, _ in checks}:  # counted per file: all of its items must be there
            ok = all(o for g, o in checks if g == f); asked[f] += 1; found[f] += ok
            if not ok: missed.add((case["id"], f))
    print(f"\n{folder}: " + ", ".join(f"{f} {found[f]}/{asked[f]}" for f in FIELDS if asked[f]), "missed:", sorted(missed) or "nothing")
    assert missed <= MISREAD


@pytest.mark.parametrize("folder,answers", SETS)
def test_right_picks_give_the_right_result(folder, answers, jev_stub):
    """With perfect answers from Jev, everything else must come out right."""
    read = pick.Reader()
    for case, doc in cases(folder, answers):
        pages = options(doc); held = pick.held_options(pages); is_resume = case["level"] == "resume"
        jev_stub.yes = {"read": {"resume" if is_resume else "earned": .97}, "block": {"paperwork": .97}, "help": {"earned" if case["items"] else "course_only": .97}}[case["outcome"]]
        jev_stub.yes |= {f"new_certificate_{n}": .97 for n in range(2, len(pages) + 1) if not is_resume}
        jev_stub.yes |= {f"held_{n}": .97 for n, c in enumerate(held, 1) if any(right("certification", i, c) for i in case["items"])}
        jev_stub.picks = {}
        for n, page in enumerate(pages, 1):
            item = case["items"][min(n, len(case["items"])) - 1] if case["items"] and not is_resume else {}
            for f in pick.FIELDS:
                want = case if f == "name" else item
                hits = [k for k, c in page[f].items() if want.get(f) and right(f, want, c)]
                if not hits and "ambiguous_date" in case["flags"] and f in ("issued", "expires"): hits = [list(page[f])[f == "expires"]]
                if (case["id"], f) in MISREAD: hits = list(page[f])
                if hits: jev_stub.picks[f"{f}_{n}"] = hits[0]
        got = read(doc, None); score = score_file(case, got)
        assert got["outcome"] == case["outcome"] and not score["missed_flags"], (case["id"], got)
        assert all(ok or (case["id"], f) in MISREAD and warned for f, ok, warned in score["checks"]), (case["id"], got)
        assert len(jev_stub.bodies) == 1; jev_stub.bodies.clear()


@pytest.mark.parametrize("folder,answers", SETS)
def test_nothing_private_in_a_request(folder, answers, jev_stub):
    read = pick.Reader()
    every_id = [i["credential_id"] for _, a in SETS for c in json.loads((HERE / a).read_text(encoding="utf-8")) for i in c["items"] if i["credential_id"]]
    for case, doc in cases(folder, answers):
        read(doc, None); body = jev_stub.bodies.pop()
        assert not [i for i in every_id if i.lower() in body.lower().replace(" ", "")], case["id"]
        assert not [v for v in pick.prepare(doc)[1].values() if v in body], case["id"]
        assert not [x for x in ("@example", "http", "example.com") if x in body], case["id"]


# ---------- finding candidates
@pytest.mark.parametrize("text,want", [
    ("the 7th day of March 2026.", "2026-03-07"), ("March 7th, 2026", "2026-03-07"), ("this Seventh day of March, 2026", "2026-03-07"), ("2026/08/19", "2026-08-19"), ("27-02-2029", "2029-02-27"),
    ("14-Feb-2026", "2026-02-14"), ("Issuedon14May2026", "2026-05-14"), ("12 Ogos 2026", "2026-08-12"), ("05/11/2025", None), ("14/02/26", None)])
def test_dates(text, want): assert [v for _, _, v in pick.find_dates(text)] == [(want, want is None)]


@pytest.mark.parametrize("text", ["DP/2026/07/21", "2026-07-21-4471", "March 2026", "2018-2021"])
def test_not_a_full_date(text): assert not pick.find_dates(text)


@pytest.mark.parametrize("text,want", [
    ("Let it be known that Benedict Ooi Chin Huat, having met", "Benedict Ooi Chin Huat"), ("THIS IS TO CERTIFY THAT LEE CHUN KIT HAS SUCCESSFULLY COMPLETED", "LEE CHUN KIT"),
    ("Mr. Muthu a/l Raman", "Muthu a/l Raman"), ("Learner: KUMAR S/O RAJAN", "KUMAR S/O RAJAN"), ("Awarded to Marcus Anak Jelani on 4 May 2026", "Marcus Anak Jelani"),
    ("Mohd. Hafiz bin Md. Noor", "Mohd. Hafiz bin Md. Noor"), ("presented to Tan Bee On", "Tan Bee On"), ("PriscillaWong", "Priscilla Wong"),
    ("SyarifahNadhirahbinti SyedOmar", "Syarifah Nadhirah binti Syed Omar"), ("Muthua/l Raman", "Muthu a/l Raman"), ("RonaldMcDonald", "Ronald McDonald"), ("Mary-Ann D'Cruz", "Mary-Ann D'Cruz"),
    ("Name: Loh Wen Xuan,Patrick", "Loh Wen Xuan, Patrick"), ("Loh Wen Xuan, Patrick", "Loh Wen Xuan"), ("OOI, SHEREEN", "OOI, SHEREEN")])
def test_names(text, want): assert want in [v for _, _, v in pick.find_names(text)]


@pytest.mark.parametrize("text", ["Ann Lee, PMP", "Ann Lee, Head of Training"])
def test_a_title_is_not_part_of_the_name(text): assert [v for _, _, v in pick.find_names(text)] == ["Ann Lee"]


@pytest.mark.parametrize("text,private", [
    ("Certificate No. 1234 5678 9012", "5678"), ("Credential ID: db5b5fab-8f4d- 4e27-9da1-494c73cf256d", "4e27"), ("Tel: +60 12-345 6789", "6789"), ("IC 900101-14-5566", "5566"),
    ("Certificate190-254-866", "254"), ("credly.com/badges/9c41e07a", "9c41"), ("linkedin.com/in/farid-hakimi", "linkedin"), ("4480-1937", "4480"), ("me@example.com", "example")])
def test_hide(text, private): assert private not in pick.hide(text, {})


def test_values_that_wrap():
    line = lambda text, y, x=0, w=500: dict(text=text, x=x, y=y, w=w, h=30)
    doc = dict(pages=[dict(turn=0, lines=[line("Dayang Nurfatihah binti Awang", 0), line("ISSUE DATE", 5, 900, 120), line("Tengah", 32), line("Credential ID: 5e0d7c1a-93b4-", 100), line("4f28-a6c0-7b19d2f4e835", 132),
                                              line("lapses on the 7th day of", 200), line("March 2028 unless renewed", 232)])])
    page = options(doc)[0]
    assert "Dayang Nurfatihah binti Awang Tengah" in page["name"] and "7th day of March 2028" in page["expires"] and page["credential_id"]["[ID1]"]["value"] == "5e0d7c1a-93b4-4f28-a6c0-7b19d2f4e835"


# ---------- from picks to a result
def test_request_and_result(jev_stub):
    jev_stub.picks = FARID
    r = pick.Reader()(D(CERT), None)
    assert (r["outcome"], r["name"], r["tokens"], r["flags"], r["model"]) == ("read", "Farid Hakimi", [900, 5], [], "jev-test")
    assert r["items"] == [dict(certification="Dynatrace Associate", provider="Dynatrace", issued="2026-05-14", expires="2028-05-14", credential_id="DT-AS-204817")]
    body = json.loads(jev_stub.bodies[0])
    assert set(jev.SETTINGS["questions"]) < set(body["questions"]) and set(body["state"]) == {"document_text", "todays_date"} and body["model"] == "jev-latest"
    assert set(r) == {"outcome", "reason", "name", "items", "flags", "evidence", "kind", "answers", "model", "tokens"}


def test_unsure_picks_are_never_silent(jev_stub):
    jev_stub.picks, jev_stub.sure = FARID, .6
    r = pick.Reader()(D(CERT), None)
    assert r["outcome"] == "help" and "name" in r["reason"] and r["name"] == "Farid Hakimi" and r["items"][0]["issued"] == "2026-05-14" and {"confirm_expiry", "check_id"} <= set(r["flags"])


def test_course_wording_only_matters_for_an_unknown_certification(jev_stub):
    jev_stub.picks, jev_stub.yes = FARID, dict(earned=.97, course_only=.6)
    assert pick.Reader()(D(CERT), None)["outcome"] == "read"
    jev_stub.picks = {**FARID, "certification_1": pick.NONE}
    assert pick.Reader()(D(CERT), None)["outcome"] == "help"


def test_new_certification_needs_a_person(jev_stub):
    jev_stub.picks = {**FARID, "certification_1": pick.NONE}
    r = pick.Reader()(D(CERT), None)
    assert r["outcome"] == "help" and "new_certification" in r["flags"] and r["items"][0]["certification"] is None


@pytest.mark.parametrize("wording,key,want", [("Validity: 2 years from award", "2 years", "2028-05-14"), ("Valid for 12 months", "12 months", "2027-05-14"), ("Valid for 90 days", "90 days", "2026-08-12")])
def test_validity_period(wording, key, want, jev_stub):
    jev_stub.picks = {**FARID, "expires_1": key}
    assert pick.Reader()(D([wording if l.startswith("Expires") else l for l in CERT]), None)["items"][0]["expires"] == want


def test_pages_that_belong_together(jev_stub):
    front, back = [l for l in CERT if not l.startswith(("Expires", "Credential"))], ("Terms", "Expires: 14 May 2028", "Credential ID: DT-AS-204817")
    jev_stub.picks = {**FARID, "expires_2": "14 May 2028", "credential_id_2": "[ID1]"}; del jev_stub.picks["expires_1"], jev_stub.picks["credential_id_1"]
    r = pick.Reader()(D(front, back), None)
    assert r["outcome"] == "read" and len(r["items"]) == 1 and r["items"][0]["expires"] == "2028-05-14" and r["items"][0]["credential_id"] == "DT-AS-204817"
    jev_stub.yes = {"earned": .97, "new_certificate_2": .5}
    assert pick.Reader()(D(front, back), None)["outcome"] == "help"


def test_resume_wins_and_ignores_certificate_picks(jev_stub):
    page = D(("Shalini Devi", "Certifications", "Dynatrace Associate, 2026", "Automation Pro I, 2027"))
    jev_stub.picks, jev_stub.yes, jev_stub.unsure = dict(name_1="Shalini Devi"), dict(resume=.97, earned=.97, held_1=.97, held_2=.97), {"certification_1"}
    r = pick.Reader()(page, None)
    assert (r["outcome"], r["kind"], len(r["items"])) == ("read", "resume", 2)


def test_resume_with_an_unsure_certification(jev_stub):
    jev_stub.picks, jev_stub.yes = dict(name_1="Shalini Devi"), dict(resume=.97, held_1=.97, held_2=.4)
    r = pick.Reader()(D(("Shalini Devi", "Certifications", "Dynatrace Associate, 2026", "Automation Pro I, 2027")), None)
    assert (r["outcome"], r["kind"], r["name"], [i["certification"] for i in r["items"]]) == ("help", "resume", "Shalini Devi", ["Dynatrace Associate"]) and "Automation Pro I" in r["reason"]


def test_misread_malaysian_patronymic():
    assert pick.tidy_name("Dinesh a/I Rajendran") == "Dinesh a/l Rajendran" and pick.tidy_name("KAVITA A/P RAJAN") == "KAVITA A/P RAJAN"
