"""Separate experiments. Each one changes a single thing (the variable) and keeps everything else the same.

    python experiments.py                 list them
    python experiments.py unsure-model    run one, on all four sets of files
    python experiments.py unsure-model --report    show the saved results again
"""
import argparse, json, os, statistics, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from reader import ocr
from reader.config import load_env
from run import reader
from score import FIELDS, cost, score_file

HERE = Path(__file__).parent
SETS = {"samples": "answers", "samples-blind": "answers-blind", "samples-logo": "answers-logo", "samples-fresh": "answers-fresh"}
JEV, LUNA, TERRA, SOL = "jev-1.14.0", "gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"

EXPERIMENTS = {
    "finding-method": dict(
        question="How should the details be found?",
        variable="The method that finds the name, dates and ID",
        same=["Files", "OCR text", "No LLM", f"Jev version ({JEV}), where Jev is used"],
        arms={"Fixed rules": ("rules", None), "Jev picks": ("pick", None)}),
    "llm-for-unsure": dict(
        question="Is it worth sending unsure files to an LLM?",
        variable="What happens with files that Jev is unsure about",
        same=["Files", "OCR text", f"Jev version ({JEV}) and its questions"],
        arms={"Straight to a person": ("pick", None), f"First to {LUNA}": ("gated", LUNA)}),
    "unsure-model": dict(
        question="Which LLM should read the unsure files?",
        variable="The LLM behind Jev",
        same=["Files", "OCR text", f"Jev version ({JEV}) and its questions", "What the LLM is told", "The checks on its answers"],
        arms={LUNA: ("gated", LUNA), TERRA: ("gated", TERRA), SOL: ("gated", SOL)}),
    "llm-only-model": dict(
        question="How good is each LLM on its own?",
        variable="The LLM",
        same=["Files", "Page pictures", "What the LLM is told", "No Jev and no OCR"],
        arms={LUNA: ("llm", LUNA), TERRA: ("llm", TERRA), SOL: ("llm", SOL)}),
    "route": dict(
        question="Is Jev in front of an LLM better than that LLM alone?",
        variable="Whether Jev reads the file first",
        same=["Files", f"The LLM ({SOL}) and what it is told"],
        arms={f"Jev, then {SOL} if unsure": ("gated", SOL), f"{SOL} only": ("llm", SOL)}),
}


def cases():
    out = []
    for folder, answers in SETS.items():
        for c in json.loads((HERE / f"{answers}.json").read_text(encoding="utf-8")):
            path = HERE / folder / c["file"]
            if not path.exists(): sys.exit(f"{folder} is missing. See README.md for how to create it.")
            out.append((c, path))
    return out


def saved(setup, model): return HERE / "results" / "experiments" / f"{setup}{'-' + model if model else ''}.json"


def run_arm(setup, model, runs, files):
    """Reads every file `runs` times. An arm that several experiments share is only run once."""
    target = saved(setup, model)
    commit = subprocess.run(["git", "log", "-1", "--format=%h", "--", "../reader"], cwd=HERE, capture_output=True, text=True).stdout.strip()
    if target.exists():
        old = json.loads(target.read_text(encoding="utf-8"))
        if old["reader_version"] == commit and len(old["runs"]) == runs: return
    os.environ["JEV_MODEL"] = JEV
    if model: os.environ["OPENAI_MODEL"] = model
    read = reader(setup)

    def one(job):
        (case, path), doc = job; start = time.perf_counter()
        try: got = read(doc, path)
        except Exception as e: got = dict(outcome="error", reason=f"{type(e).__name__}: {e}"[:300], name=None, items=[], flags=[])
        got.pop("evidence", None)
        return dict(id=case["id"], **got, model_seconds=round(time.perf_counter() - start, 3))

    docs = [ocr.read(p) for _, p in files]
    with ThreadPoolExecutor(4 if setup != "rules" else 1) as pool:
        out = [list(pool.map(one, zip(files, docs))) for _ in range(runs)]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dict(setup=setup, model=model, jev=JEV if setup in ("pick", "gated") else None, reader_version=commit, runs=out), ensure_ascii=False), encoding="utf-8")


def summary(setup, model, answers):
    runs = json.loads(saved(setup, model).read_text(encoding="utf-8"))["runs"]
    scored = [[score_file(answers[r["id"]], r) for r in run] for run in runs]
    right = [sum(s["want"] == s["got"] for s in run) for run in scored]
    checks = [c for run in scored for s in run for c in s["checks"]]
    to_llm = [r["model_seconds"] for run in runs for r in run if len(r.get("calls", [])) > 1]
    core = lambda r: json.dumps([r["outcome"], r["name"], r["items"]], sort_keys=True)
    return dict(files=len(runs[0]), right=right, values=(sum(c[1] for c in checks) // len(runs), len(checks) // len(runs)),
                let_in=max(sum(s["want"] == "block" and s["got"] == "read" for s in run) for run in scored),
                blocked=max(sum(s["want"] != "block" and s["got"] == "block" for s in run) for run in scored),
                asked=max(sum(s["want"] != "help" and s["got"] == "help" for s in run) for run in scored),
                steady=sum(len({core(run[i]) for run in runs}) == 1 for i in range(len(runs[0]))),
                errors=sum(r["outcome"] == "error" or r.get("llm_said") == "unavailable" for run in runs for r in run),
                llm_files=len(to_llm) / len(runs), seconds=statistics.median(r["model_seconds"] for run in runs for r in run), llm_seconds=statistics.median(to_llm) if to_llm else None, usd=cost([r for run in runs for r in run]))


def report(name, answers):
    e = EXPERIMENTS[name]
    out = [f"### {e['question']}", "", f"**Changed:** {e['variable']}", "", "**Kept the same:** " + "; ".join(e["same"]), "",
           "| | Right outcome in each run | Values right | Wrong files let in | Wrongly blocked | Needlessly asked a person | Same in every run | Files sent to the LLM | US$ per 1,000 files |", "|---|---|---|---|---|---|---|---|---|"]
    for label, (setup, model) in e["arms"].items():
        s = summary(setup, model, answers)
        sent = "all" if setup == "llm" else f"{s['llm_files']:.0f}"
        out.append(f"| {label} | {', '.join(map(str, s['right']))} of {s['files']} | {s['values'][0]} of {s['values'][1]} | {s['let_in']} | {s['blocked']} | {s['asked']} | {s['steady']} of {s['files']} | {sent} | {'unknown' if s['usd'] is None else format(s['usd'], '.2f')} |" + (f" ({s['errors']} errors)" if s["errors"] else ""))
    return "\n".join(out)


def main():
    a = argparse.ArgumentParser(); a.add_argument("name", nargs="?", choices=EXPERIMENTS); a.add_argument("--runs", type=int, default=3); a.add_argument("--report", action="store_true")
    a = a.parse_args(); load_env()
    if not a.name:
        return print("\n".join(f"{n}: {e['question']} (changes: {e['variable'].lower()})" for n, e in EXPERIMENTS.items()))
    files = cases()
    if not a.report:
        for setup, model in EXPERIMENTS[a.name]["arms"].values(): run_arm(setup, model, a.runs, files)
    # IDs differ between sets (T, B, L, F), so one table of answers is enough.
    print(report(a.name, {c["id"]: c for c, _ in files}))


if __name__ == "__main__": main()
