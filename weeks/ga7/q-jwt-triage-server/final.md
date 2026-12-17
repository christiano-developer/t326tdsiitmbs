# Final — q-jwt-triage-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-jwt-triage-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-jwt-triage-server)

## How to solve (for a teammate)

1. Save the script below as `jwt_triage.py` and fill in `KEY`, `ISS`, `AUD` and `NOW` from your page.
2. Put the eight tokens in `tokens.txt`, one per line, in page order.
3. Run `python3 jwt_triage.py tokens.txt`. It prints eight labels on one line.
4. Paste that line as the answer. Tokens are seeded, so yours will differ.

`jwt_triage.py`:

```python
"""Classify HS256 JWTs. Fill in the four values from your page, put one token per line in tokens.txt.

Usage: python3 jwt_triage.py tokens.txt
"""
import base64
import hashlib
import hmac
import json
import sys

KEY = "<shared key>"
ISS = "<expected issuer>"
AUD = "<expected audience>"
NOW = 0  # evaluation time from the page (Unix seconds), not the current time


def b64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def classify(token, key, iss, aud, now):
    head, body, sig = token.split(".")
    alg = json.loads(b64(head)).get("alg")
    if str(alg).lower() == "none":
        return "alg_none"
    good = hmac.new(key.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    if alg != "HS256" or not hmac.compare_digest(good, b64(sig)):
        return "bad_signature"
    c = json.loads(b64(body))
    if c.get("iss") != iss:
        return "wrong_issuer"
    if aud not in (c.get("aud") if isinstance(c.get("aud"), list) else [c.get("aud")]):
        return "wrong_audience"
    if "exp" not in c:
        return "missing_exp"
    if c["exp"] <= now:
        return "expired"
    if c.get("nbf", now) > now:
        return "not_yet_valid"
    return "valid"


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        print(" ".join(classify(t, KEY, ISS, AUD, NOW) for t in f.read().split()))
```

## Final prompt

```text
Write a standard-library Python script that labels each HS256 JWT as valid, expired, not_yet_valid, wrong_audience, wrong_issuer, bad_signature, alg_none or missing_exp, given key, issuer, audience and a fixed evaluation time.
```

- **Tool / model used:** Claude (Opus 5.5)

## Reproduction steps

```bash
python3 jwt_triage.py tokens.txt
```

## Expected output

```
expired valid wrong_issuer not_yet_valid not_yet_valid valid wrong_audience missing_exp
```

## Answer submitted

```
expired valid wrong_issuer not_yet_valid not_yet_valid valid wrong_audience missing_exp
```
