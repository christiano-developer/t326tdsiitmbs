# Approaches — q-hf-spaces-deploy-server

## Options considered

| Approach | Why | Verdict |
|----------|-----|---------|
| ZeroGPU Space | Free for accounts over 30 days old | chosen |
| cpu-basic Space | Now needs PRO: create fails with 402, or stays paused with `limit=0` | rejected |
| Buy PRO | Not needed | rejected |

## Gotchas

- ZeroGPU needs at least one `@spaces.GPU` function at startup.
- Import `spaces` before `torch`.
- GPU quota is per caller, so a grader can run out: the CPU fallback keeps the answer correct.
- Round before flooring, or float noise can drop the result by 1.

## Distractors and hidden text

No scan result was recorded for this question.

## Verification

`4,9,15,2` → 30, `1.01,1.99` → 3, `10,20,30` → 60 in 1–2 s each; Check and Save passed.
