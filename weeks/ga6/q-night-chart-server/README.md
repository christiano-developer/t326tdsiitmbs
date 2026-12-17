# q-night-chart-server

| Field     | Value |
|-----------|-------|
| Section   | weeks/ga6 |
| Marks     | 1 |
| Status    | in-progress |
| Deploy?   | no: an unattended watcher on an always-on Linux server (AWS EC2) |
| Started   | 2026-12-12 |
| Closed    | |

> **Set it up yourself:** [Always-on agent box guide](https://christiano-developer.github.io/t326tdsiitmbs/agent-box/): Part 1 (AWS + Claude Code), then Part 2 (this question).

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

Per user: the chart link (carries your email and sign-in token; on the server it goes only into the key proxy's
root-only file via `sudo ga6-secrets`, so the watcher and its AI never hold it) and
the chart itself.

## Final answer

```
https://github.com/christiano-developer/tds-ga6-chart/blob/4a7a2a096581611aa250c97b0c18a3362a5a7864/20261217-030012-try6/report.json
```

17 Dec, 03:06 IST: right values, but `report.json` was in a subfolder, so no marks. Fixed the same day (files at the
repo root); waiting for the next window.

## Status notes

- Runs on the Project 2 AWS EC2 box (Ubuntu 24.04 arm64, t4g.small) as systemd service `tds-ga6-watcher`.
- Tested on the box (13 Dec 2026): status check OK, publish to the report repo OK, mock chart **12/12 exact**,
  alerts reach Telegram through the P2 agent.
- **Real chart, 17 Dec 03:00 IST:** the agent read all 12 values (same in all 6 runs), but every submit got HTTP 400
  (a server error that night) and the report was in a subfolder, which TDS does not grade. Fixed: the 3 files go at
  the repo root, are read back from GitHub's public URLs before submitting, and a rejected report is re-submitted
  until the chart closes ([approaches.md](approaches.md#the-first-real-window-17-dec-and-the-fixes)).
- History: first built on 12 Dec as a Mac job driving Chrome; moved to the server on 13 Dec after the Mac dropped
  off the network twice (see [approaches.md](approaches.md)).

## Files

- [final.md](final.md): how to run it, and every file inline
- [approaches.md](approaches.md): design, options, gotchas, tools used
- [prompts.md](prompts.md): every prompt, in order
- `src/`: `watcher.py`, `prompt.md`, `setup.sh`, `mcp.json`, `tds-ga6-watcher.service`, `mock_chart.html`, `env.example`
