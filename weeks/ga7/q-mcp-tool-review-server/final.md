# Final — q-mcp-tool-review-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-mcp-tool-review-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-mcp-tool-review-server)

## How to solve (for a teammate)

1. Copy the current tool definitions from the page into `tools.json` (a JSON list).
2. Save the script below as `fingerprint.py` and run `python3 fingerprint.py tools.json`.
3. Compare each hash with the approved list. Exactly one differs.
4. Read that tool's `inputSchema` for the parameter that was not approved (here a new **required** one).
5. Submit `<tool> <parameter> <new hash>`.

`fingerprint.py`:

```python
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
```

## Final prompt

```text
Write a Python script that fingerprints MCP tool objects: keys sorted at every level, array order kept, compact JSON, no trailing newline, SHA-256. Then list the tools whose hash differs from the approved list.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
python3 fingerprint.py tools.json
```

## Expected output

```
One line per tool: name and 64-character hash
```

## Answer submitted

```
<tool name> <new parameter> <64-character sha256>
```
