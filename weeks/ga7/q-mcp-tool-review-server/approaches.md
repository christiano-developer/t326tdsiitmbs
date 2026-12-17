# Approaches — q-mcp-tool-review-server

## Options considered

| Approach | Why | Verdict |
|----------|-----|---------|
| Hash, then read the one that differs | Certain | chosen |
| Compare by eye | Easy to miss a nested change | rejected |

## Gotchas

- Sort keys at every level, not only the top one.

## Distractors and hidden text

No scan result was recorded for this question.

## Verification

Four hashes matched the approved list and one differed; Check and Save passed.
