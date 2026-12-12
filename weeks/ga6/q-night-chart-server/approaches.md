# Approaches — q-night-chart-server

## Problem in one line

Notice an unannounced, short chart window while asleep, read exact values off the chart, publish three files and
submit a commit permalink.

## Grader (from quiz JS)

Read from the chart parts of `exam-tds-2026-09-ga6.js` (server code not visible):

- Status: `GET /night-chart-status?email&quizSign&questionId=q-night-chart-server` → `active`, `deadline`, `score`,
  `history`. The page polls it every 30 s.
- Chart: `/questionData?<same parameters>`. The link sits in the page's hidden controls before the window opens.
- Submit: `POST /night-chart-submit` with `{email, quizSign, url}` → `correct`, `total`, `score`.

## Options considered

| # | Approach | Pros | Cons | Verdict |
|---|----------|------|------|---------|
| A | Hourly cloud scheduled task | nothing to install | can miss a short window | rejected |
| B | Always-on home server (Odroid) | never sleeps | needs its own agent, browser and logins | rejected (wanted it on the Mac) |
| C | Script watches; Claude Code + Playwright extracts | headless | separate browser, no existing sign-in | replaced |
| D | Script watches; Claude Code + Claude in Chrome MCP extracts | uses the signed-in Chrome, no Python run by the agent | Chrome must stay open | chosen |

## Chosen: D

**Why:** polling a flag needs no model, so a small script waits and starts the agent only when there is work.
Publishing and submitting stay in the script so they behave the same every time and can scrub secrets.

## Behaviour during a window

- The deadline is re-read every 15 s; the agent is stopped about 75 s before it so publishing and submitting fit.
- No deadline in the status: the agent writes the close time it sees on the page to `deadline.txt`; failing that,
  the run continues until the status says closed (20 min per attempt).
- Every new valid `report.json` is published and submitted straight away (at most once a minute): best score counts.
- New attempts, with the grader's count as feedback, until full marks, closed window or no time (max 6).

## Keeping up with the page

- The question script (`exam-tds-2026-09-ga6.js`) is public. The watcher reads this question's part at start, hourly,
  when a window opens and after repeated status failures: it notifies on text changes (`question.txt`), follows
  renamed status/submit/chart paths, and passes the live text to the agent, which wins over `prompt.md`.
- A different report format is published as written only when the agent explains it in `changes.txt`.
- Each agent run is its own Claude Code session, so its own Chrome tab group. After every attempt the watcher closes
  tabs on the chart page or the mock page with AppleScript, which also removes the empty groups and windows.

## Using another agent

The script only needs a command that takes a prompt, so `AGENT_CMD` can replace Claude Code. The browser stays the
agent's job: it brings its own tool for driving your Chrome, so the watcher installs no browser of its own.

## Gotchas hit

- The extension's settings page has no "add site" button; a site is approved when Claude first asks for it.
- `/chrome` showed "Extension: not detected" although browser tools worked.
- A function named `http` in `watcher.py` shadowed `import http.server`; caught in a dry run.
- The extension cannot be relied on for `file://` pages, so the mock chart is served on `127.0.0.1`.

## Verification

- Status request from the Mac: OK.
- Mock canvas chart with values only on hover: 12/12 from Terminal and 12/12 from the launchd job.
- Publish from the launchd job to the real repo: passed (`selftest-…` folder).
- Window logic: stand-ins for agent, git and exam server covering early submit, retries with feedback, moved deadline,
  window closing and a page-read deadline.
- Real chart and real submit: not yet.
