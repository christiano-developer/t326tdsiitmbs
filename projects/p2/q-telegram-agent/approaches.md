# Approaches — q-telegram-agent

## Problem in one line

Answer `@tdsiitmbot` tasks automatically, as the student, within minutes, at any hour — while running
untrusted task instructions safely.

## Grader (from the bot)

There is no quiz JS: the grader is the Telegram bot.

- `/test_agent` → bot sends a practice task; answer `/test_agent <hash>` within 10 min → "Correct" / "Incorrect … Try again".
- Real tasks are **pushed** to every student (e.g. "Agent, are you awake?" at 03:00 IST, "802 notifications sent")
  with a deadline, a task id and the format `/answer <task-id> <value>`.
- "**Reply to this message to submit**" — answers are linked to tasks by replying to the task message.
- Results message afterwards: notifications sent / submitted / correct / incorrect; "No answer was received.
  Check if your agent received the task." if you missed it.
- `/games` lists P2 items and marks (also shown as an inline "Games" button).

## ⚠️ Distractors and hidden text

| Item | Type | Reality |
|------|------|---------|
| "Check /games often" | Distractor (for an agent) | Tasks are pushed to you; polling `/games` adds LLM calls and bot spam. A push listener is enough; `/games` is kept as a manual `!games`. |
| "optionally, a two-line poem" | Genuine (optional) | The `/answer …` line must come first; extra lines are allowed, so replies may be multi-line. |
| "Your human should be asleep" | Genuine | Timed at night on purpose: the answer must come from an unattended agent. |
| Bracketed token at the end of task messages, e.g. `[-xHRz…]` | Genuine (bot-internal) | Ties the message to the task; replying to the message carries it. Not something to echo. |

Scanned for: the bot messages are plain text + inline buttons; no hidden text applies. Result: none found.

## Options considered

| # | Approach | Tools | Pros | Cons | Verdict |
|---|----------|-------|------|------|---------|
| A | Bot API bot (`@BotFather`) | python-telegram-bot | Separate identity, safe | **Can't act as the student**; the course bot talks to your account, not to another bot | rejected |
| B | Telegram Business "chatbot" connected to the account | Bot API business_connection | Official "reply as me" | Only replies in chats active in the last 24 h; can't start or run commands; awkward for bot-to-bot | rejected |
| C | **Userbot** (Telethon, logged in as the student) | Telethon + LLM + sandbox | Real-time push of every message, replies as the student, full control | Session file = the account; must be guarded; ToS: don't spam | **chosen** |
| D | Claude Duet / scheduled chat tasks | Duet | No hosting | Checks every few hours; needs approval for actions → misses short windows | rejected |
| E | Polling `/games` from a cron job | any | Simple | Wasteful and slower than push; still needs a host | rejected |

Hosting:

| Host | Verdict | Why |
|------|---------|-----|
| Vercel / Cloudflare Workers | rejected | Serverless: no persistent MTProto connection, no namespaces for nsjail |
| Home server (Odroid) | backup | Free, but power/internet cuts at night mean missed tasks |
| **AWS EC2 t4g.small, Mumbai** | **chosen** | Always on, ~$13–14/month, SSM access with **no inbound ports** |

Sandbox:

| Option | Verdict | Why |
|--------|---------|-----|
| Run commands as the agent user | rejected | A crafted task could read the Telegram session / Claude login → account takeover |
| Separate user + `systemd-run` limits | good, simpler | Kept as the documented fallback |
| **nsjail + read-only Ubuntu rootfs + systemd scope + uid firewall** | **chosen** | Per-job filesystem view, no network by default, fast start |

LLM:

| Option | Verdict |
|--------|---------|
| **Claude Code CLI `claude -p`, tools disabled** (uses the student's subscription) | chosen — the model only *decides*; all execution goes through the sandbox |
| Gemini Flash-Lite (OpenAI-compatible endpoint) | fallback when Claude fails (optional key) |

## Chosen: C on EC2 + nsjail + Claude

**Why:** only a userbot can answer the course bot as the student in real time; EC2 is the cheapest
reliable always-on host with no open ports; the sandbox makes "run whatever the task says" safe.

## Design rules that matter

- **LLM decides, code enforces.** The LLM returns a small JSON spec (image, network none/on, time, memory,
  files, cmd). The root-owned runner validates and **clamps** it (≤120 s, ≤1024 MB, file names, sizes);
  the model cannot widen limits by asking. A "don't do destructive things" prompt is kept too, but it is
  not relied on.
- **Least-privilege cloud access.** The AI agent that built this used an IAM user that can only launch
  t4g.micro/small in ap-south-1 with tag `Project=tds-agent`, manage/SSM only those instances, pass only
  `tds-agent-ec2-role`, and open no inbound ports ([src/aws/TDSAgentClaudeAccess.json](src/aws/TDSAgentClaudeAccess.json)).
- **Secrets never pass through chat.** api_hash, login code and Claude login are typed by the student
  in a Session Manager shell.
- **Only `@tdsiitmbot` is read.** Every other chat is ignored; Saved Messages only for `!` commands and alerts.
- **Human pace.** ≥1.5 s between sends, ≤40 sends/hour, one task at a time.

## Gotchas hit

| Symptom | Cause | Fix |
|---------|-------|-----|
| Sandbox jobs ran as **root on the host** | nsjail `--user 99999` means inside=99999, **outside=caller (root)** | `--user 99999:99999 --group 99999:99999` (inside:outside) |
| Every jailed command exit 255, silent | nsjail does **not** search `PATH` (`git` fails, `/usr/bin/git` works); `--really_quiet` hid the error | runner resolves bare command names inside the chosen image |
| `KeyError: 'TG_API_ID'` during login | `/etc/tds-agent` was `700 root`; agent could read the file but not enter the dir | dir `root:agent 750`, file `640` |
| `sudo -iu agent ~/.local/bin/claude` → Permission denied | `~` expanded by the caller's shell to `/home/ssm-user` | use `/home/agent/.local/bin/claude` |
| Console "Connect" shows `iam:GetInstanceProfile` access denied | restricted user has no IAM read | harmless; pick the **SSM Session Manager** card and Connect |
| EC2 Instance Connect: "Port 22 not authorized" | by design: no inbound ports | use Session Manager |
| nsjail not in Ubuntu 24.04 repos | — | build from source (`bootstrap.sh`) |
| Bot says "Reply to this message to submit" | plain messages may not link to the task | agent sends answers with `reply_to=<task message>` |
| One-line answers only | first validator rejected newlines | allow up to 12 lines (optional poem) |
| "Incorrect … Try again" had no context | each LLM call is stateless | last 8 bot/agent messages are passed as context |
| Ubuntu 24.04 restricts unprivileged user namespaces | AppArmor | nsjail runs from the root-owned runner via a single sudo rule |

## Verification

1. `src/sandbox-selftest.sh` on the box — all 8 checks as expected (practice hash `2cdbec58…a61a8f` from the
   known line, secrets invisible, `NET_BLOCKED`, `200` + `META_BLOCKED`, memory and time caps kill, read-only
   rootfs, tools image has pandas + node).
2. `claude -p` as the agent user returned valid JSON (`is_error: false`).
3. Live: student sent `/test_agent` and did nothing else. Log (`/opt/agent/logs/events.jsonl`):
   task 16:23:17 → `run` (git hash-object in sandbox) 16:23:20 → `reply` 16:23:23 → sent 16:23:25 →
   bot **"Correct"** → agent classified it `ignore`. Sample lines in [data/sample-events.jsonl](data/sample-events.jsonl).
