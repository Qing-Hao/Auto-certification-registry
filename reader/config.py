"""Reads the keys from the .env file in the main folder."""
import os
from pathlib import Path

ROOT = Path(__file__).parent.parent
KEYS = {"TYPESAFE_API_KEY": "Jev", "OPENAI_API_KEY": "OpenAI"}


def load_env():
    env = ROOT / ".env"
    for line in env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else []:
        key, eq, value = line.partition("=")
        if eq and value.strip() and not line.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))
