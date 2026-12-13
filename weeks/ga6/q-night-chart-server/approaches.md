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

None of these need a browser sign-in: `email` + `quizSign` are enough, and the chart opens from the signed link.

## Options considered

| # | Approach | Pros | Cons | Verdict |
|---|----------|------|------|---------|
| A | Hourly cloud scheduled task | nothing to install | can miss a short window | rejected |
| B | Agent polls the page itself | simple | burns model calls all night; slow to react | rejected |
| C | Laptop job: script waits, Claude Code drives the laptop's Chrome | reuses the signed-in browser | laptop must stay awake and online | first version (12 Dec), retired |
| D | **Always-on server: script waits, Claude Code + Playwright MCP (headless Chromium) reads the chart** | never sleeps; secrets stay on the box | one-time server setup | **chosen (13 Dec)** |

## Chosen: D

**Why a script plus an agent:** polling a flag needs no model, so a small script waits and starts the agent only
when there is work. Publishing, scrubbing and submitting stay in the script so they behave the same every time and the
agent never touches git, the exam API or the token.

**Why a server:** on 13 Dec the laptop version logged status errors at 07:02 and 17:55 (DNS failures, connection
refused): the laptop had slept or lost Wi-Fi, and a window of a few minutes could fall in such a gap. The Project 2
EC2 box is always on and already runs Claude Code.

| Piece | Choice | Why |
|---|---|---|
| Agent | `claude -p` with `--strict-mcp-config`; tools `Read,Write,Edit,mcp__playwright`; `Bash,WebFetch,WebSearch,Task` off | it can read the chart and write its 3 files, nothing else |
| Browser | `@playwright/mcp` 0.0.87, headless Chromium, `--isolated` | a fresh profile per run; no tabs to clean up |
| Publishing | SSH **deploy key** with write access to the report repo only | the box can't touch any other repo |
| Alerts | a line in `/var/lib/tds-notify/ga6.log`; the P2 Telegram agent forwards it to Saved Messages | uses the existing bot without sharing its secrets |
| Service | systemd, user `ga6`, `Restart=always`, `MemoryMax=1300M` | survives crashes and reboots; can't starve the P2 bot |

**Isolation from the P2 bot:** the watcher's user `ga6` has its own Claude login and cannot read the bot's Telegram
session or API keys (`/etc/tds-agent`, `/home/agent`): checked on the box. It can only append to the notify file,
which the bot's group can read.

## Behaviour during a window

- The deadline is re-read every 15 s; the agent is stopped about 75 s before it so publishing and submitting fit.
- No deadline in the status: the agent writes the close time it sees on the page to `deadline.txt`; failing that,
  the run continues until the status says closed (20 min per attempt).
- Every new valid `report.json` is published and submitted straight away (at most once a minute): best score counts.
- New attempts, with the grader's count as feedback, until full marks, closed window or no time (max 6).

## Keeping up with the page

- The question script (`exam-tds-2026-09-ga6.js`) is public. The watcher reads this question's part at start, hourly,
  when a window opens and after repeated status failures: it alerts on text changes (`question.txt`), follows
  renamed status/submit/chart paths, and passes the live text to the agent, which wins over `prompt.md`.
- A different report format is published as written only when the agent explains it in `changes.txt`.

## Other agents and clouds

`AGENT_CMD` in `.env` replaces Claude Code with any one-shot agent CLI that can use the Playwright MCP, and the setup
runs on any Ubuntu 22.04/24.04 machine. Recipes and caveats: the guide's
[Part 4](https://christiano-developer.github.io/t326tdsiitmbs/agent-box/#part-4-other-clouds-and-other-agents).
Only Claude Code on AWS has been tested.

## Tools, connectors and plugins used

| What | Used for | Notes |
|------|----------|-------|
| Claude (desktop app chat) | designing, writing and deploying the watcher | Sonnet 5.5, then Opus 5.5 |
| Claude Code CLI | the unattended extractor (`claude -p`) | its own login for user `ga6` |
| Playwright MCP (`@playwright/mcp`) | the agent's browser: headless Chromium | `browser_navigate`, `browser_snapshot`, `browser_evaluate`, `browser_hover`, screenshots |
| AWS MCP connector (official AWS MCP server) | deploying to EC2 through SSM Run Command | signed in as a restricted IAM user; no SSH, no inbound ports |
| Desktop bridge to the laptop (Claude app folder access) | editing and committing this repo | it has no SSH key, so pushes are run from the laptop |
| Telegram (Telethon userbot, Project 2) | alerts | Saved Messages only, never the course bot |
| GitHub | the public report repo `tds-ga6-chart` | deploy key on the box |
| Claude in Chrome (extension) | the first, laptop version only | retired with it |

Secrets (`EMAIL`, `QUIZ_SIGN`, the Claude and GitHub logins) were typed by the student on the box, never through a
chat.

## Gotchas hit

- A function named `http` in `watcher.py` shadowed `import http.server`; caught in a dry run.
- The mock chart is served on `127.0.0.1` rather than as a `file://` page, which browsers and MCPs treat differently.
- Ubuntu 24.04's Node 18 is too old for Playwright (needs 20+): `setup.sh` installs Node 22 into `/opt/node22` from
  the official tarball, checking its SHA-256.
- `@playwright/mcp` 0.0.87 ships its entry point as `cli.js` (no `mcp-server-playwright` binary), so `mcp.json` runs
  it through Node directly. The version is pinned in `setup.sh`.
- `sudo -u ga6 git …` failed when the setup ran from a folder `ga6` can't enter: the script now `cd`s to `/tmp` first.
- The deploy key was first added to the wrong repo. `ssh -T git@github.com` names the repo a key belongs to, so the
  guide checks it.

## Verification

- On the AWS box (13 Dec): status check OK; publish to the report repo OK; mock canvas chart with values only on hover
  **12/12 exact** in about 20 s; alert forwarded to Telegram; P2 bot still active.
- Window logic: stand-ins for agent, git and exam server covering early submit, retries with feedback, moved deadline,
  window closing and a page-read deadline.
- Real chart and real submit: not yet.
