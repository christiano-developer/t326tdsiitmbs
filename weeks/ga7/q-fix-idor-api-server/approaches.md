# Approaches — q-fix-idor-api-server

## Options considered

| Approach | Why | Verdict |
|----------|-----|---------|
| Exact-match allowlist | Nothing to parse, nothing to bypass | chosen |
| Parse the URL and block private hosts | Easy to bypass with redirects, DNS or odd URL forms | rejected |

## Gotchas

- A plain object lets `__proto__` or `constructor` resolve as a token: use `Map`.
- A 403 for someone else's note reveals that it exists: return the same 404.

## Distractors and hidden text

No scan result was recorded for this question.

## Verification

`test.mjs` passes, with 0 outbound fetches on rejected requests; Check and Save passed.
