# Approaches — q-jwt-triage-server

## Options considered

| Approach | Why | Verdict |
|----------|-----|---------|
| Verify signature, then claims | Catches forged tokens | chosen |
| Decode only (jwt.io) | Misses bad signatures | rejected |

## Gotchas

- Use the page's evaluation time, not the current time.

## Distractors and hidden text

No scan result was recorded for this question.

## Verification

The script gives the right label for one made-up token of each of the eight kinds; the answer passed Check and Save.
