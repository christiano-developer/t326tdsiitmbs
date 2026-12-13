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
| D | Script watches; Claude Code + Claude in Chrome MCP extracts | uses the signed-in Chrome, no Python run by the agent | Chrome must stay open; Mac must stay awake and online | chosen first (12 Dec) |
| E | Same script on the always-on P2 AWS EC2 box; Claude Code + Playwright MCP (headless Chromium) | never sleeps; already has Claude and Telegram | headless browser, extra setup on the box | **chosen (13 Dec)** |

## Chosen: D, then E

**Why:** polling a flag needs no model, so a small script waits and starts the agent only when there is work.
Publishing and submitting stay in the script so they behave the same every time and can scrub secrets.

## Moving to AWS (option E, 13 Dec)

**Why:** the Mac's `watcher.log` showed status poll errors at 07:02 and 17:55 on 13 Dec (DNS failures, connection
refused): the Mac had slept or lost Wi-Fi. A window lasting a few minutes could fall in such a gap. The Project 2
EC2 box is on all the time and already runs Claude Code.

**Option C's objection doesn't apply.** C was dropped for "no existing sign-in", but the chart doesn't need a browser
sign-in: status, the chart link and submit are plain HTTP calls with `EMAIL` + `QUIZ_SIGN` from `.env`, and the chart
opens from that signed link. The only browser step that needed a session (re-reading the exam page) was taken out of
`prompt-linux.md`, because the watcher already passes the live question text to the agent.

**What changed (same `watcher.py`, platform switch):**

| Mac | Box |
|-----|-----|
| `claude --chrome -p` with Claude in Chrome tools | `claude -p --strict-mcp-config --mcp-config mcp.json`, tools `Read,Write,Edit,mcp__playwright`; Bash, WebFetch, WebSearch disallowed |
| your Chrome | `@playwright/mcp` 0.0.87 with headless Chromium, `--isolated` (fresh profile per run), Node 22 |
| `gh repo clone` with your login | `git clone git@github.com:…` with an SSH **deploy key** that can write to `tds-ga6-chart` only |
| macOS notification | a line in `/var/lib/tds-notify/ga6.log`; the P2 Telegram agent forwards it to Saved Messages |
| AppleScript closes leftover tabs | not needed: each run gets a fresh browser |
| launchd + caffeinate | systemd `tds-ga6-watcher`, `Restart=always`, `MemoryMax=1300M` |

**Keeping the P2 bot safe:** the watcher runs as its own user `ga6` with its own Claude login. It can't read the bot's
Telegram session or API keys (`/etc/tds-agent`, `/home/agent`): checked. It can only append to the notify file (group
`agent` can read it). The bot only forwards those lines to Saved Messages, never to the course bot.

**Gotchas:** Ubuntu 24.04's Node 18 is too old for Playwright (needs 20+), so Node 22 went to `/opt/node22` from the
official tarball (SHA-256 checked); the MCP's binary in 0.0.87 is `cli.js`, so `mcp.json` calls it through that Node;
the deploy key was first added to the wrong repo (SSH greeted it as `t326tdsiitmbs`) and was moved.

## Connectors, plugins and tools used

| What | Used for | Notes |
|------|----------|-------|
| Claude desktop app (chat) | planning, writing and deploying the watcher | Sonnet 5.5, then Opus 5.5 |
| Claude Code CLI | the unattended extractor (`claude -p`) | own login on the Mac and for user `ga6` on the box |
| Claude in Chrome (browser extension) | the Mac agent's browser: real Chrome, tabs, JS, hover | sites approved once in the extension |
| Playwright MCP (`@playwright/mcp`) | the box agent's browser: headless Chromium | `browser_navigate`, `browser_snapshot`, `browser_evaluate`, `browser_hover`, screenshots |
| Desktop bridge to the Mac (Claude app, folder access) | reading the Mac watcher, editing and committing this repo | the bridge has no SSH key, so pushes are run from the Mac |
| AWS MCP connector (official AWS MCP server) | deploying to EC2 through SSM Run Command | signs in as a restricted IAM user; no SSH or inbound ports |
| Telegram (Telethon userbot, Project 2) | alerts: "Chart is open", "Submitted N/N exact" | Saved Messages only |
| GitHub | public report repo `tds-ga6-chart` (submission permalink) | Mac: `gh`; box: deploy key |
| Claude Project doc | handoff notes between chats | no secrets in it |

Secrets (`EMAIL`, `QUIZ_SIGN`, Claude and GitHub logins) were typed by the student on the Mac or in the box's Session
Manager shell, never through a chat.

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
- On the AWS box (13 Dec): status check OK; publish test to the real repo OK; mock chart 12/12 exact in about 20 s
  with headless Chromium; Telegram alert forwarded to Saved Messages; P2 bot still active.
- Real chart and real submit: not yet.
