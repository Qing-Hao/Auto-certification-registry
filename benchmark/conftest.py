import sys
from compression import zstd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))  # so that the tests find reader/ and app/


def request_text(handler):
    """What a client sent to a stand-in server. The Jev client compresses larger requests."""
    raw = handler.rfile.read(int(handler.headers["Content-Length"]))
    return (zstd.decompress(raw) if handler.headers.get("Content-Encoding") == "zstd" else raw).decode()
