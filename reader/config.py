"""Reads the keys from the .env file in the main folder."""
import os
from pathlib import Path

ROOT = Path(__file__).parent.parent
MODES = {"jev+llm": "gates", "llm": "llm", "compare": "both"}
KEYS = {"TYPESAFE_API_KEY": "Jev", "OPENAI_API_KEY": "OpenAI"}


def mode():
    """How files are read: READ_MODE in .env, or Jev + LLM when it isn't set."""
    chosen = os.environ.get("READ_MODE", "jev+llm").strip().lower().replace(" ", "")
    if chosen not in MODES: raise SystemExit(f"READ_MODE in .env is '{chosen}'. It must be one of: {', '.join(MODES)}.")
    return MODES[chosen]


def load_env():
    env = ROOT / ".env"
    for line in env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else []:
        key, eq, value = line.partition("=")
        if eq and value.strip() and not line.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
