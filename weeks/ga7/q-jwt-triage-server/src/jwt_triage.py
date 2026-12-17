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
