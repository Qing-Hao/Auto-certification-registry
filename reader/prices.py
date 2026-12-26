"""What the outside services cost. The list is in prices.json; check it before quoting a cost."""
import json
from pathlib import Path

LIST = json.loads((Path(__file__).parent / "prices.json").read_text(encoding="utf-8"))


def usd(calls):
    """The cost of [[model, [input tokens, output tokens]], ...], or None when a model isn't on the list."""
    total = 0.0
    for model, (tokens_in, tokens_out) in calls:
        # The longest matching name wins, because services add a version to the name.
        price = next((p for m, p in sorted(LIST["usd_per_million_tokens"].items(), key=lambda x: -len(x[0])) if model.startswith(m)), None)
        if price is None: return None
        total += (tokens_in * price["input"] + tokens_out * price["output"]) / 1e6
    return total
