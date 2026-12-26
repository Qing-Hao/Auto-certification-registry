"""Run with: pytest -q test_gated.py. Nothing here contacts Jev or OpenAI."""
import pytest

from reader import gated

PAGE = ["Anthropic", "Claude Certified Architect – Foundations", "awarded to Arvind s/o Muthusamy", "Passed Sep 21, 2026", "Valid for 12 months", "Ref CCAF-26-118904"]
DOC = dict(pages=[dict(turn=0, lines=[dict(text=t, x=0, y=i * 40, w=300, h=20) for i, t in enumerate(PAGE)])], hidden_text="", seconds=0)
ITEM = dict(certification="Claude Certified Architect – Foundations", provider="Anthropic", issued="2026-09-21", expires="2027-09-21", credential_id="CCAF-26-118904")


def first(**p): return dict(outcome="help", reason="not sure", name=None, items=[], flags=[], evidence=[], kind="certificate", answers={**dict.fromkeys(gated.jev.SETTINGS["questions"], 0.0), "earned": 0.8, **p})
def second(outcome="read", name="Arvind s/o Muthusamy", **item): return dict(outcome=outcome, reason="because", name=name, items=[{**ITEM, **item}], flags=[])


def test_llm_values_on_the_page_are_accepted():
    r = gated.combine(first(), second(), DOC)
    assert r["outcome"] == "read" and r["items"] == [ITEM] and "read_by_llm" in r["flags"]


@pytest.mark.parametrize("wrong,field", [(dict(name="Admin User"), "name"), (dict(issued="2026-09-22", expires=None), "issue date"), (dict(expires="2099-12-31"), "expiry date"), (dict(credential_id="CCAF-26-118905"), "ID"), (dict(certification="Dynatrace Associate"), "certification")])
def test_values_not_on_the_page_go_to_a_person(wrong, field):
    r = gated.combine(first(), second(**wrong), DOC)
    assert r["outcome"] == "help" and field in r["reason"]


def test_llm_cannot_overrule_jev():
    assert gated.combine(first(paperwork=0.6), second(), DOC)["outcome"] == "help"
    assert gated.combine(first(earned=0.2), second(), DOC)["outcome"] == "help"
    assert gated.combine(first(), second("block"), DOC)["outcome"] == "help"
    assert gated.combine(first(earned=0.2), second("block"), DOC)["outcome"] == "block"
    assert gated.combine(first(earned=0.2, course_only=0.95), second("block"), DOC)["outcome"] == "help"


@pytest.mark.parametrize("line,iso,want", [("7th day of March 2026", "2026-03-07", True), ("2026/08/19", "2026-08-19", True), ("05.05.2026", "2026-05-05", True), ("5 June 2026", "2026-05-05", False), ("March 2026", "2026-03-01", False)])
def test_date_printed(line, iso, want): assert gated.date_printed(iso, [line]) is want


def test_sure_files_never_reach_the_llm(monkeypatch):
    r = gated.Reader.__new__(gated.Reader)
    r.pick = lambda doc, path: dict(first(), outcome="read", model="jev-1.14.0", tokens=[10, 1])
    r.llm = lambda doc, path: pytest.fail("the LLM was called")
    assert r(DOC, None)["calls"] == [["jev-1.14.0", [10, 1]]]


def test_unknown_certificate_is_prefilled_with_a_logo_hint(monkeypatch):
    monkeypatch.setattr(gated, "logo_hint", lambda doc, path: "This page shows the NVIDIA logo")
    r = gated.Reader.__new__(gated.Reader)
    r.pick = lambda doc, path: dict(first(), model="jev-1.14.0", tokens=[10, 1])
    r.llm = lambda doc, path: dict(second("help", certification="Certified Associate", provider=None), model="gpt-6-luna", tokens=[20, 2])
    out = r(DOC, None)
    assert out["outcome"] == "help" and out["items"][0]["certification"] == "Certified Associate" and out["hint"] and len(out["calls"]) == 2
