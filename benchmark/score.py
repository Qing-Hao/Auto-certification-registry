"""Compares saved results with the answer key."""
import json, re

FIELDS = ["name", "certification", "provider", "issued", "expires", "credential_id"]
# US$ per million input and output tokens, from published lists in December 2026. Check them before quoting a cost.
PRICES = {"jev": (0.042, 0), "gpt-6-luna": (0.10, 0.50), "gpt-6.1-terra": (1, 5), "gpt-6.2-sol": (2, 10)}
WARNED = {"credential_id": {"check_id", "hidden_text_differs"}, "issued": {"ambiguous_date", "dates_out_of_order"}, "expires": {"ambiguous_date", "confirm_expiry", "dates_out_of_order"}}


def same(field, a, b):
    if not a or not b: return not a and not b
    if field == "credential_id": return a.strip() == b.strip()
    clean = lambda s: re.sub(r"[\W_]+", " ", s).strip().casefold()
    return clean(a) == clean(b)


def score_file(want, got):
    """Outcome, then (field, right, was a person warned) for files that should be read."""
    checks = []
    if want["outcome"] == "read":
        if got["outcome"] in ("read", "help"):
            warned = lambda f: got["outcome"] == "help" or bool(WARNED.get(f, set()) & set(got["flags"]))
            checks.append(("name", same("name", want["name"], got["name"]), warned("name")))
            left = list(got["items"])
            for item in want["items"]:
                match = next((g for g in left if same("certification", item["certification"], g["certification"])), None) or (left[0] if left else {})
                if match in left: left.remove(match)
                checks += [(f, same(f, item[f], match.get(f)), warned(f)) for f in FIELDS[1:]]
            checks += [("certification", False, warned("certification")) for _ in left]  # an item that isn't on the page
        else:
            checks = [("name", False, False)] + [(f, False, False) for _ in want["items"] for f in FIELDS[1:]]
    return dict(id=want["id"], want=want["outcome"], got=got["outcome"], checks=checks, missed_flags=sorted(set(want["flags"]) - set(got["flags"])) if want["outcome"] == "read" and got["outcome"] != "block" else [])


def cost(results):
    total = 0
    for r in results:
        for model, tokens in r.get("calls") or ([[r["model"], r["tokens"]]] if "tokens" in r else []):
            price = next((p for m, p in PRICES.items() if model.startswith(m)), None)
            if price is None: return None
            total += (tokens[0] * price[0] + tokens[1] * price[1]) / 1e6
    return total / len(results) * 1000


def report(cases, folder):
    keys, table, notes = {c["id"]: c for c in cases}, [], []
    order = ["rules", "jev", "pick", "gated", "llm"]
    labels = {p.stem.rsplit("-", 1)[0] for p in folder.glob("*-[0-9].json")}
    for setup in sorted(labels, key=lambda l: (order.index(l) if l in order else 9, l)):
        runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob(f"{setup}-[0-9].json"))]
        runs = [[r for r in run if r["id"] in keys] for run in runs]
        if not runs or not runs[0]: continue
        s = [score_file(keys[r["id"]], r) for r in runs[0]]
        checks = [c for f in s for c in f["checks"]]
        core = lambda r: json.dumps([r["outcome"], r["name"], r["items"], sorted(r["flags"])], sort_keys=True)
        steady = sum(len({core(run[i]) for run in runs}) == 1 for i in range(len(runs[0])))
        pct = lambda f: "{}/{}".format(sum(c[1] for c in checks if c[0] == f), sum(c[0] == f for c in checks))
        usd = cost(runs[0])
        table.append([setup, f"{sum(f['want'] == f['got'] for f in s)}/{len(s)}", sum(f["got"] == "block" and f["want"] != "block" for f in s), sum(f["want"] == "block" and f["got"] == "read" for f in s),
                      *map(pct, FIELDS), sum(not c[1] and not c[2] for c in checks), f"{steady}/{len(s)}" if len(runs) > 1 else "1 run only",
                      f"{sum(r['seconds'] for r in runs[0]) / len(s):.1f}", "unknown" if usd is None else f"{usd:.3f}"])
        for f in s:
            bad = [f"{n} wrong" + (" (flagged)" if w else "") for n, ok, w in f["checks"] if not ok]
            if f["want"] != f["got"]: bad.insert(0, f"said {f['got']}, should be {f['want']}")
            if f["missed_flags"]: bad.append("missed flag: " + ", ".join(f["missed_flags"]))
            if bad: notes.append(f"- {setup} {f['id']}: {'; '.join(bad)}")
    head = ["Setup", "Outcome right", "Real ones blocked", "Wrong ones let in", "Name", "Certification", "Provider", "Issued", "Expires", "ID", "Wrong with no warning", "Same every run", "Seconds per file", "US$ per 1,000 files"]
    md = "\n".join("| " + " | ".join(map(str, r)) + " |" for r in [head, ["---"] * len(head), *table])
    md += "\n\n" + ("\n".join(notes) or "No mistakes.") + "\n"
    (folder / "report.md").write_text(md, encoding="utf-8")
    return md
