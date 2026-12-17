# Approaches — q-diamond-price-mean

## Options considered

| Approach | Why | Verdict |
|----------|-----|---------|
| Script + conditional breakpoint | Works on the live page; survives Save | chosen |
| Set the variable from the console | The variable is local to a closure, so the console cannot reach it | rejected |

## Gotchas

- Round down, not to nearest.
- The lock resets on every page load.

## Distractors and hidden text

No scan result was recorded for this question.

## Verification

Script output matches; saved score 11/11.
