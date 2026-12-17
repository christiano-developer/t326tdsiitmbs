"""SHA-256 fingerprint of each MCP tool. Usage: python3 fingerprint.py tools.json

tools.json is a list of tool objects (or {"tools": [...]}) copied from the exam page.
"""
import hashlib
import json
import sys


def fingerprint(tool):
    # keys sorted at every level, array order kept, no spaces, no trailing newline
    text = json.dumps(tool, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    for tool in data["tools"] if isinstance(data, dict) else data:
        print(tool["name"], fingerprint(tool))
