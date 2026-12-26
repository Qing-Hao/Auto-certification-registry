"""Run from the main folder with: python -m pytest -q app. Nothing here contacts Jev or OpenAI."""
import io, time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import jobs, server
from app.registry import Registry
from app.usage import corrections
from reader.prices import usd

ITEM = dict(certification="Automation Pro II", provider="Workato", category="Other", issued="2026-01-05", expires="2028-01-05", credential_id="A-1")
READ = dict(outcome="read", reason=None, name="Tan Wei Ming", items=[{k: v for k, v in ITEM.items() if k != "category"}], flags=[], evidence=[], kind="certificate", times={"jev": 0.1}, model="gpt-6-luna", tokens=[1_000_000, 100_000])


def png(size=(400, 300)):
    out = io.BytesIO(); Image.new("RGB", size, "white").save(out, "PNG"); return out.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "DATA", tmp_path)
    monkeypatch.setattr(jobs.Jobs, "warm_up", lambda self: None)
    monkeypatch.setattr(jobs.Jobs, "reader", lambda self, name: (lambda doc, path, step=None: {k: v for k, v in READ.items() if name == "gates" or k != "times"}))
    monkeypatch.setattr(jobs.ocr, "read", lambda path, cache: dict(pages=[dict(turn=180, size=(400, 300), lines=[])], hidden_text="", seconds=0))
    monkeypatch.setenv("TYPESAFE_API_KEY", "x"); monkeypatch.setenv("OPENAI_API_KEY", "x")
    with TestClient(server.app) as c: yield c


def send(client, data=None, name="a.png", route="gates"):
    r = client.post(f"/api/files?route={route}", files={"file": (name, data if data is not None else png())})
    if r.status_code != 200: return r
    for _ in range(100):
        job = client.get("/api/jobs/" + r.json()["id"]).json()
        if job["status"] in ("done", "error"): return job
        time.sleep(0.02)
    raise AssertionError("never finished")


@pytest.mark.parametrize("route,parts", [("gates", {"ocr", "jev", "total"}), ("llm", {"llm", "total"})])
def test_each_route_reports_its_times(client, route, parts):
    job = send(client, route=route)
    assert job["status"] == "done" and set(job["results"][route]["times"]) == parts


def test_both_routes(client): assert set(send(client, route="both")["results"]) == {"gates", "llm"}


def test_confirm_stores_a_pdf_and_updates_the_list(client, tmp_path):
    job = send(client)
    r = client.post(f"/api/jobs/{job['id']}/confirm", json=dict(name=" tan  wei ming ", kind="certificate", items=[ITEM])).json()
    held = client.get("/api/registry").json()["held"]
    assert r["items"] == ["Added with its certificate"] and held[0]["person"] == "tan wei ming"
    assert client.get("/api/files/" + held[0]["file"]).content.startswith(b"%PDF") and not list((tmp_path / "incoming").iterdir())


@pytest.mark.parametrize("name,data", [("a.docx", b"PK"), ("a.png", b"not a picture"), ("a.pdf", png()), ("a.png", b"\x89PNG\r\n\x1a\n" + b"0" * server.MAX_BYTES)])
def test_wrong_files_are_refused(client, name, data): assert send(client, data, name).status_code == 422


@pytest.mark.parametrize("name,data", [("a.pdf", b"%PDF-1.4 broken"), ("a.png", png()[:60])])
def test_damaged_files_are_explained(client, name, data):
    job = send(client, data, name)
    assert job["status"] == "error" and "couldn't be opened" in job["error"]


def test_missing_key_is_named(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    assert "OpenAI key is missing" in send(client, route="llm").json()["detail"]


@pytest.mark.parametrize("change", [dict(expires="2028-13-01"), dict(certification="  "), dict(category="Nonsense")])
def test_bad_details_are_refused(client, change):
    job = send(client)
    assert client.post(f"/api/jobs/{job['id']}/confirm", json=dict(name="A B", kind="certificate", items=[{**ITEM, **change}])).status_code == 422


def test_other_websites_cannot_send_changes(client):
    assert client.post("/api/files?route=llm", files={"file": ("a.png", png())}, headers={"origin": "https://evil.example"}).status_code == 403


def test_discard_deletes_the_file(client, tmp_path):
    job = send(client); client.delete("/api/jobs/" + job["id"])
    assert not list((tmp_path / "incoming").iterdir()) and client.get("/api/jobs/" + job["id"]).status_code == 404


def test_registry_rules(tmp_path):
    r = Registry(tmp_path / "r.db"); item = {k: v for k, v in ITEM.items()}
    assert r.add("Tan Wei Ming", [item], False, "x.pdf")[1] == ["Added, no certificate yet"]
    assert r.add("TAN WEI MING", [item], True, "1.pdf") == ("Tan Wei Ming", ["Certificate is now on file"], set())
    assert r.add("Tan Wei Ming", [item], False, "y.pdf")[1] == ["Already listed, so nothing changed"]
    assert r.add("Tan Wei Ming", [{**item, "expires": "2027-01-01"}], True, "2.pdf")[2] == {"2.pdf"}
    assert r.add("Tan Wei Ming", [{**item, "expires": "2030-01-01"}], True, "3.pdf")[1:] == (["Updated with the newer certificate"], {"1.pdf"})
    assert len(r.all()) == 1 and r.all()[0]["file"] == "3.pdf"


def test_cost_is_recorded_for_every_route_and_named_only_when_saved(client):
    job = send(client, route="both")
    before = client.get("/api/cost").json()["used"]
    assert {(r["route"], r["person"], r["corrected"], r["usd"]) for r in before} == {("gates", None, None, 0.15), ("llm", None, None, 0.15)}
    client.post(f"/api/jobs/{job['id']}/confirm", json=dict(name="Tan Wei Ling", kind="certificate", items=[{**ITEM, "credential_id": "A-2"}]))
    after = client.get("/api/cost").json()["used"]
    assert all(r["person"] == "Tan Wei Ling" and r["corrected"] == ["Name", "Credential ID"] and r["file"] == "a.png" and r["times"]["total"] >= 0 for r in after)


def test_a_file_that_is_thrown_away_keeps_its_cost_but_no_name(client):
    job = send(client); client.delete("/api/jobs/" + job["id"])
    used = client.get("/api/cost").json()["used"]
    assert len(used) == 1 and used[0]["person"] is None and used[0]["usd"] == 0.15


def test_corrections():
    item = {k: v for k, v in ITEM.items() if k != "category"}
    result = dict(name="Tan Wei Ming", items=[item, {**item, "certification": "CJE"}])
    assert corrections(dict(name="tan wei  ming", items=[item]), "Tan Wei Ming", [item]) == []
    assert corrections(result, "Tan Wei Ming", [item]) == ["Left out"]
    assert corrections(dict(name=None, items=[]), "Tan Wei Ming", [{**item, "expires": None}]) == ["Name", "Certification", "Provider", "Issue date", "Credential ID"]


def test_prices():
    assert usd([["gpt-6-luna-2026", [1_000_000, 0]], ["jev-1.14.0", [1_000_000, 5]]]) == pytest.approx(0.142)
    assert usd([]) == 0 and usd([["something-new", [1, 1]]]) is None


def test_cost_page_is_served_but_not_linked(client):
    r = client.get("/cost")
    assert r.status_code == 200 and "noindex" in r.headers["x-robots-tag"]
    assert "/cost" not in client.get("/").text and "/cost" not in client.get("/app.js").text
