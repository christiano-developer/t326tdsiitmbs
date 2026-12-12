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

## Agent-neutral version

The watcher only needs a command that takes a prompt, drives a browser and writes files, so the agent is a setting.
Playwright MCP is the default browser because Claude Code, Codex CLI and Gemini CLI can all attach it. It runs
headless with an empty profile, relying on the chart link's own parameters for access (not verified on the real
chart). Option D (own Chrome) stays as `AGENT=claude-chrome`.

## Gotchas hit

- The extension's settings page has no "add site" button; a site is approved when Claude first asks for it.
- `/chrome` showed "Extension: not detected" although browser tools worked.
- A function named `http` in `watcher.py` shadowed `import http.server`; caught in a dry run.
- The extension cannot be relied on for `file://` pages, so the mock chart is served on `127.0.0.1`.

## Verification

- Status request from the Mac: OK.
- Mock canvas chart with values only on hover: 12/12 from Terminal and 12/12 from the launchd job.
- Publish + submit flow: dry run with stand-ins for the agent, the git remote and the exam server.
- Real chart and real submit: not yet.
