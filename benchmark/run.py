"""Runs a setup over the test files and scores it. See README.md for the commands."""
import argparse, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from reader import ocr, rules
from score import report

HERE = Path(__file__).parent
KEYS = {"jev": ["TYPESAFE_API_KEY"], "pick": ["TYPESAFE_API_KEY"], "llm": ["OPENAI_API_KEY"], "gated": ["TYPESAFE_API_KEY", "OPENAI_API_KEY"]}


def load_env():
    env = HERE / ".env"
    for line in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        key, eq, value = line.partition("=")
        if eq and value.strip() and not line.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def reader(setup):
    if setup == "rules": return lambda doc, path: rules.decide(doc)
    from importlib import import_module
    return import_module(f"reader.{setup}").Reader()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("setup", choices=["rules", "jev", "pick", "llm", "gated", "report"])
    a.add_argument("--runs", type=int, default=1, help="how many times to read every file")
    a.add_argument("--label", help="save under another name, to compare two models of the same setup")
    a.add_argument("--only", help="comma-separated IDs, such as T01,T23")
    a.add_argument("--folder", type=Path, default=HERE / "samples")
    a.add_argument("--answers", type=Path, default=HERE / "answers.json")
    a.add_argument("--preview", action="store_true", help="show the text Jev would get, and send nothing")
    a = a.parse_args(); load_env()
    out = HERE / "results" / a.folder.name; out.mkdir(parents=True, exist_ok=True)
    cases = json.loads(a.answers.read_text(encoding="utf-8"))
    if a.setup == "report":
        return print(report(cases, out))
    if a.only: cases = [c for c in cases if c["id"] in a.only.split(",")]
    paths = [a.folder / c["file"] for c in cases]
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        docs = list(pool.map(ocr.read, paths))
    if a.preview:
        from reader.jev import redact
        for c, d in zip(cases, docs): print(f"--- {c['id']}\n{redact(ocr.text(d))}\n")
        return
    if missing := [k for k in KEYS.get(a.setup, []) if not os.environ.get(k)]:
        sys.exit(f"{' and '.join(missing)} missing. Copy .env.example to .env and fill it in.")
    read, label = reader(a.setup), a.label or a.setup

    def one(job):
        case, doc, path = job; start = time.time()
        try: got = read(doc, path)
        except Exception as e: got = dict(outcome="error", reason=f"{type(e).__name__}: {e}"[:300], name=None, items=[], flags=[])
        return dict(id=case["id"], **got, seconds=round(time.time() - start + (0 if a.setup == "llm" else doc["seconds"]), 2))

    for old in out.glob(f"{label}-[0-9].json"): old.unlink()
    for n in range(1, a.runs + 1):
        with ThreadPoolExecutor(4 if a.setup in KEYS else 1) as pool:
            results = list(pool.map(one, zip(cases, docs, paths)))
        (out / f"{label}-{n}.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
        errors = [r for r in results if r["outcome"] == "error"]
        print(f"{label} run {n}: {len(results)} files, {len(errors)} errors" + (f" (first: {errors[0]['reason']})" if errors else ""))
    print(report(cases, out))


if __name__ == "__main__": main()
