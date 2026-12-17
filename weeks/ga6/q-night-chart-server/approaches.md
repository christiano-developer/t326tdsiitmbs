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

## Keeping the token away from the AI (16 Dec)

**Why:** the chart link carries the email and `quizSign`, and the agent (Claude Code + a browser, running as `ga6`)
used to get that link and could read `/opt/ga6/.env`. The token only reaches this one question, but a page that
tricked the agent could have sent it elsewhere.

**Fix (the student's idea: hand the agent a function, not the key):** `keyproxy.py`, a small local proxy on
127.0.0.1:8765, is the only process holding the email and token.

| Piece | Holds the token? | How |
|---|---|---|
| `tds-ga6-keyproxy` (user `ga6key`, code root-owned in `/usr/local/lib/tds-ga6/`) | **yes** | reads `/etc/tds-ga6/keyproxy.env` (root, 600) via systemd |
| watcher (user `ga6`) | no | sends `__GA6_EMAIL__` / `__GA6_SIGN__`; the proxy swaps the real values in |
| agent + its browser | no | opens `http://127.0.0.1:8765/questionData?email=__GA6_EMAIL__&quizSign=__GA6_SIGN__…`; replies come back with the real values replaced by placeholders and exam-site links pointing at the proxy, so the page's own scripts keep working |
| anything else on the box (P2 sandbox, root) | no | an iptables rule lets only user `ga6` connect to port 8765 |

Also: the agent's file tools are denied `/opt/ga6`, `~/.ssh` (the deploy key), `~/.claude`, `/proc`, `/etc/tds-ga6`
and the proxy's code (`--disallowedTools "Read(//path/**),Edit(//path/**)…"`). The mock chart now behaves like the
hard case: the email and token are embedded in the page and its data loads live with them, so `--test` proves the
proxy path and ends with a leak check.

If the real chart builds exam-site addresses in an unusual way the proxy can't rewrite, the agent fails to load it and
the watcher alerts on Telegram. Falling back to the signed link would mean the AI holds the token again, so that's a
manual choice: unset `GA6_KEYPROXY` in the service and put `EMAIL` / `QUIZ_SIGN` back in `/opt/ga6/.env`.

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
chat. Since 16 Dec the email and token sit only in the key proxy's root-only file (`sudo ga6-secrets`).

## The first real window (17 Dec) and the fixes

- The chart opened at 03:00 IST (deadline 06:00). The agent read all 12 values in each of its 6 runs, with the same
  numbers every time, and the watcher pushed and submitted 12 times between 03:00 and 03:06. Every submit got
  `HTTP 400 {"error":"Use a public GitHub link to report.json at an immutable 40-character commit SHA (not main)."}`.
- TDS later confirmed a server error that night and graded reports linked in the Discourse thread, but **not** reports
  in a subfolder. The watcher put each run in its own folder (`…/blob/<sha>/20261217-030012-try6/report.json`), so
  this one got no marks although the values were right. The question's example link (`…/blob/COMMIT/report.json`) was
  the only hint that the root was required; the mock test never published or submitted, so it could not catch this.
- The watcher also gave up after 6 runs, though the server was rejecting the link, not the values, and then sat idle
  for 3 hours while the chart was still open.
- Fixes (17 Dec): the three files go at the **repo root**; the link must match `…/blob/<40 hex>/report.json`; after the
  push the watcher reads the files back from GitHub's public raw URLs at that commit (as the grader would) before
  submitting; a rejected but valid report is re-submitted every 60 s until the chart closes, without re-running the
  agent; at most one alert per 10 minutes; files the live question names are also published; a heads-up if the
  question stops mentioning a required file. Old run folders were removed from the report repo.
- Checked: stand-in runs with a local git remote (rejected 3 times then accepted: 1 agent run; never accepted: retried
  until close); read-back against GitHub (last night's commit fails it: no `report.json` at the root); on the box,
  `--publish-test` passed with read-back and `--test` gave 12/12, leak check clean.

## Gotchas hit

- A function named `http` in `watcher.py` shadowed `import http.server`; caught in a dry run.
- Claude Code deny rules: `Write(path)` is ignored ("only Edit(path) rules are"); `Edit(path)` covers all edit tools.
- The first proxy health check after `setup.sh` raced the restart; checking a second later was fine.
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
- Key proxy (16 Dec), on the box: `setup.sh` moved the email and token out of `/opt/ga6/.env` into
  `/etc/tds-ga6/keyproxy.env` (root, 600); status check through the proxy OK; publish OK; **real Claude agent on the
  token-protected mock chart 12/12, leak check clean**; a search of every run folder, `/opt/ga6` and `~/.claude` for
  the real token and email found 0 matches; user `agent` and root are refused by the proxy; Claude Code refused
  `Read` on `~/.ssh` and `/proc/self/environ` and allowed it in the run folder.
- Locally: a stand-in agent through the proxy 12/12, leak check clean; a planted token was caught (test failed);
  the upstream received the real values on GET and POST, including `/` and `+` in the token.
- Codex as the agent (16 Dec, free-plan ChatGPT login, Codex 0.178 via npm, `AGENT_CMD=codex exec
  --skip-git-repo-check --approve-for-me {prompt}`): token-protected mock **12/12, leak check clean**, ~40 s, 9 browser
  calls, none cancelled. First tries failed: the standalone binary lacks `codex-code-mode-host` (every tool call
  errors); `--approve-for-me` can't be combined with `--sandbox`. The live watcher stays on Claude Code.
- Real chart and real submit: not yet.
