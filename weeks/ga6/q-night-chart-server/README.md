# q-night-chart-server

| Field     | Value |
|-----------|-------|
| Section   | weeks/ga6 |
| Marks     | 1 |
| Status    | in-progress |
| Deploy?   | no (watcher runs on the Project 2 AWS EC2 box; was a Mac launchd job until 13 Dec) |
| Started   | 2026-12-12 |
| Closed    | |

## Question

**The chart without a CSV (1 mark).** This question will open at odd hours for a short time only. We will not tell
you the start time in advance. Set up an AI agent to do this task while you sleep. Do not stay awake to do this task.
Make sure that your agent can access GA6, use a browser, publish files on GitHub and submit the link before the
question closes. The page checks for an open chart every 30 seconds.

Once open: extract exact revenue from an interactive chart and publish a public GitHub `report.json`. Accuracy
determines marks. You may retry during an open window; your best recorded score counts.

Publish a JSON object with `assignment` (the ID shown on your chart) and `values` (date codes mapped to
whole-dollar integers). Missing or wrong dates score zero. Include `README.md` and `extract.txt` at the same commit;
put the extraction script or reproducible agent instructions in `extract.txt`. Submit a permalink to `report.json`
at a commit, not a branch. Do not publish sign-in links, tokens or student emails.

## Inputs / given data

Per user: the chart link (carries your email and sign-in token; keep it in `.env`) and the chart itself.

## Final answer

```
(not submitted yet: the chart has not opened)
```

## Status notes

The watcher was installed on 2026-12-12 and passed a mock chart (12/12) from its background job, and pushed a
dummy report to GitHub from it (publish test).
The agent can be swapped with `AGENT_CMD`; only the default (Claude Code + Claude in Chrome) has been run. It has not yet seen
the real chart, so nothing here is verified against the grader.

On 2026-12-13 the watcher moved to the Project 2 AWS EC2 box, because the Mac dropped off the network twice that day
(status poll errors at 07:02 and 17:55) and a short window could fall in such a gap. On the box it drives headless
Chromium through the Playwright MCP, publishes with a repo-only deploy key and alerts through the P2 Telegram agent.
Box tests: status check OK, publish test OK, mock chart 12/12 exact. See [src/aws/README.md](src/aws/README.md).

## Files

- [prompts.md](prompts.md) — every prompt tried, in order
- [approaches.md](approaches.md) — approaches considered, chosen one and why
- [final.md](final.md) — single prompt + steps that reproduce the setup
- `src/` — watcher code (Mac) · `src/aws/` — the Linux/AWS setup · `data/` — inputs/outputs
