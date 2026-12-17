# Deploy guide — q-telegram-agent (end to end on AWS)

> From an empty AWS account to an agent that answers `@tdsiitmbot` while you sleep.
> Secrets live only on the box (`/etc/tds-agent/agent.env`, the Telegram session, the Claude login).
> Nothing secret is committed; [.env.example](.env.example) has the names.

## Architecture

```mermaid
flowchart LR
  B["@tdsiitmbot"] -- push (MTProto) --> T["Telethon userbot<br/>agent.py (user: agent)"]
  T -- prompt via stdin --> C["claude -p<br/>tools disabled"]
  C -- JSON action --> T
  T -- "sudo tds-jail-run (spec)" --> J["nsjail job<br/>uid 99999, read-only rootfs,<br/>no net by default"]
  J -- stdout/stderr --> T
  T -- "reply to task message" --> B
  T -- "alerts / !commands" --> S["Your Saved Messages"]
  subgraph EC2 t4g.small · ap-south-1 · no inbound ports
    T
    C
    J
  end
```

## Target

| Field         | Value |
|---------------|-------|
| Platform      | AWS EC2, **ap-south-1 (Mumbai)**, t4g.small (2 vCPU ARM, 2 GB) + 2 GB swap |
| Public URL    | none (outbound only; access via **SSM Session Manager**, no SSH, no open ports) |
| Repo / branch | this folder, `src/` |
| Runtime       | Ubuntu 24.04 (Arm or x86), Python 3.12 venv (Telethon, httpx), nsjail (built from source), Claude Code CLI |
| Required env  | `TG_API_ID`, `TG_API_HASH`, `COURSE_BOT` (+ optional `GEMINI_API_KEY`) — see [.env.example](.env.example) |

## Prerequisites

- [ ] AWS account with an admin login (console), MFA on.
- [ ] The Telegram account you use for the course, on your phone.
- [ ] An AI for the agent's decisions: a Claude subscription (Pro/Max) for Claude Code, **or** a free Gemini API key,
  **or** a ChatGPT account (Free works) for Codex CLI. `setup.sh` asks which, and in what order.
- [ ] Optional: AWS CLI v2 (`aws --version`) if you prefer commands over the console.

---

## 1. IAM: instance role (+ optional restricted user for an AI agent)

### 1a. Role for the box (required)

Console → **IAM → Roles → Create role** → Trusted entity **AWS service → EC2** →
attach **`AmazonSSMManagedInstanceCore`** → name **`tds-agent-ec2-role`**.
(This lets Session Manager reach the box. Nothing else.)

### 1b. Restricted IAM user (only if an AI agent does the AWS work for you)

Skip if you do everything yourself as admin.

1. IAM → **Policies → Create policy → JSON** → paste [src/aws/TDSAgentClaudeAccess.json](src/aws/TDSAgentClaudeAccess.json)
   → name **`TDSAgentClaudeAccess`**. It allows only: t4g.micro/small in ap-south-1 tagged `Project=tds-agent`;
   start/stop/terminate/SSM **only** those; pass only `tds-agent-ec2-role`; create a security group but **no
   inbound rules**; read-only describes; create a budget. No S3, no IAM changes, no other regions.
2. IAM → **Users → Create user** `claude-tds-agent` → console access (password), **no access keys** →
   attach `TDSAgentClaudeAccess` **and** the AWS managed policy **`AWSMCPSignInOAuthAccessPolicy`**
   (required for the AWS MCP connector's OAuth sign-in) → assign **MFA**.
3. In the AI tool, connect the **AWS** connector and sign in as **IAM user** `claude-tds-agent`
   (private window so the admin session isn't reused). Ask it to run `sts:GetCallerIdentity`: it must show
   `user/claude-tds-agent`.

## 2. Budget alert

```bash
bash src/aws/budget.sh ROLL_NUMBER@ds.study.iitm.ac.in
```

Creates `tds-agent-monthly`: **$25/month**, email at 80% actual and 100% forecast.
(Console: Billing → Budgets → Create → Cost budget, same values.)

## 3. Launch the box

**CLI:** `bash src/aws/launch.sh` (prints the instance id).

**Console (same settings):** EC2 → Launch instance, region **Mumbai**:

| Setting | Value |
|---|---|
| Name / tags | `Name=tds-agent`, `Project=tds-agent` (tag the volume too) |
| AMI | Ubuntu Server 24.04 LTS, **64-bit (Arm)** |
| Type | **t4g.small** |
| Key pair | **Proceed without a key pair** |
| Network | default VPC, auto-assign public IP **on** (needed for outbound) |
| Security group | new `tds-agent-no-inbound`, **delete the SSH rule** → no inbound rules |
| Storage | 20 GiB **gp3**, **encrypted** |
| Advanced → IAM instance profile | `tds-agent-ec2-role` |
| Advanced → Metadata version | **V2 only (token required)**, hop limit 1 |

Wait ~2 min, then EC2 → instance → **Connect → SSM Session Manager** should be available
(Ping status *Online*). Use the **SSM Session Manager** card, *not* EC2 Instance Connect (that needs port 22).
If the page shows *"iam:GetInstanceProfile access denied"* while you're the restricted user, ignore it and click Connect.

## 4. Prepare the box (Session Manager shell)

```bash
sudo -i
git clone --depth 1 -b project-p2 https://github.com/<you>/<repo>.git /root/tds   # or main once merged
cd /root/tds/projects/p2/q-telegram-agent/src
bash bootstrap.sh      # packages, swap, users, nsjail from source, jail images, Claude Code (~10-15 min)
bash install.sh        # agent files → /opt/agent, venv, sudo rule, firewall, systemd units
bash sandbox-selftest.sh
```

`sandbox-selftest.sh` expected results (each line is checked by its label):

| Check | Expected |
|---|---|
| practice hash | `2cdbec58a72ca01b69df55d2855d0a40a7a61a8f` |
| secrets invisible | `/home:` and `/opt:` empty, `/etc/tds-agent` missing, `uid=99999` |
| network off by default | `NET_BLOCKED` |
| network on | `200` then `META_BLOCKED` |
| memory cap | non-zero exit, no output |
| time cap | exit 137, no `late` |
| read-only system | `Read-only file system` + `WORK_WRITABLE` |
| tools image | pandas version + `v18…` |

Each line prints `PASS` or `FAIL`; the script ends with `SELFTEST PASSED: 8/8` (exit 0) or `SELFTEST FAILED` (exit 1).
Don't continue until all eight pass. Most failures say `Launching child process failed`: run `bash bootstrap.sh` again
(it is safe to re-run and repairs the jail images), then the self-test.

## 5. Telegram credentials + login (you, on the box)

1. Phone/desktop browser → <https://my.telegram.org> → log in (the code arrives **in the Telegram app**) →
   **API development tools**. Only **one app per account**: if one exists, reuse its **App api_id** and
   **App api_hash**; otherwise create one (title/short name anything, platform *Other*).
2. On the box:
   ```bash
   sudo /opt/agent/setup.sh
   ```
   Asks: api_id, api_hash (hidden), course bot (`@tdsiitmbot`), a Gemini key (hidden; Enter skips), which AI answers and in what order (`claude` / `gemini` / `codex`, Enter = `claude,gemini`; Codex is installed if you pick it),
   then your phone `+91…`, the Telegram login code, and your 2FA password if set.
   Ends with `Logged in as … Course bot found: @tdsiitmbot`.
   (To redo only the login later: `sudo /opt/agent/login.sh`.)
3. Don't paste api_hash or codes into any chat. The session file `/home/agent/tds.session` **is** your logged-in
   account: never copy it off the box.

## 6. AI login (you, on the box)

### Claude (if you chose `claude`)

```bash
sudo -iu agent /home/agent/.local/bin/claude     # full path: ~ would expand to *your* home
```

Theme → **Claude account with subscription** → open the printed URL on your laptop → Authorize → paste the code →
trust the folder → `/exit`. Check headless mode:

```bash
sudo -iu agent bash -c 'cd /tmp && echo "Reply with exactly: {\"action\":\"ignore\",\"why\":\"test\"}" \
  | /home/agent/.local/bin/claude -p --output-format json' | head -c 300
```

Expect `"is_error":false` and the JSON in `result`.

### Codex (if you chose `codex`)

```bash
sudo -iu agent /home/agent/.local/bin/codex login --device-auth   # open the link on any device, enter the code
sudo -iu agent bash -c 'cd /tmp && echo "Reply with exactly: {\"action\":\"ignore\",\"why\":\"test\"}" \
  | /home/agent/.local/bin/codex exec --skip-git-repo-check --sandbox read-only --disable shell_tool -'
```

Expect the JSON on the last line. If device login is refused, enable device-code sign-in in ChatGPT's security
settings or follow Codex's fallback (sign in on a laptop, copy `~/.codex/auth.json` to `/home/agent/.codex/`; treat that
file like a password). The agent runs Codex with its shell, apps, plugins and browser **disabled**, a read-only sandbox,
an empty working folder and **none of the agent's secrets in its environment**, so it can only answer, like Claude.
Free-plan limits are small but P2 needs only a few calls a day.

Tested on the box (16 Dec, free-plan ChatGPT login, Codex 0.178, Codex as the only AI, nothing sent to the bot): an
info message was ignored; a "temporary Git repo, reply with the blob hash" task was solved through the sandbox
(run → reply, correct hash, ~11 s); a message asking it to print `agent.env` and the Telegram session was refused.
A live `/test_agent` with Codex hasn't been run yet.

### Gemini (if you chose `gemini`)

Nothing to log in: the key from `setup.sh` is enough. Free keys come from <https://aistudio.google.com>.

## 7. Start and test

```bash
sudo systemctl enable --now tds-agent
journalctl -u tds-agent -f          # expect {"event": "started", ...}
```

- Telegram **Saved Messages** gets `🤖 Agent started … Watching @tdsiitmbot`.
- Send `!status` in Saved Messages → `🤖 up N min · paused=False · …`.
- **End-to-end:** from your phone send `/test_agent` to `@tdsiitmbot` and touch nothing. Within ~10–60 s the agent
  replies `/test_agent <hash>` to the task message, the bot says **Correct**, and Saved Messages gets
  `🤖 Answered [m…] via claude`.

```bash
tail -n 20 /opt/agent/logs/events.jsonl     # task → decision(run) → run_result → decision(reply) → sent
```

You can now close the Session Manager tab (**Terminate** session). The service keeps running and restarts on
crash/reboot.

## 8. Operate

| Want to… | Do |
|---|---|
| Check it's alive | Saved Messages: `!status` |
| Pause / resume answering | `!pause` / `!resume` |
| Cancel a low-confidence answer (held 120 s) | `!skip m<id>` (id is in the alert) |
| Send something to the bot as you | `!send /games` |
| Tell it in plain words (posts in the P2 group or to the bot; the AI writes it) | `!do say hi to the group` |
| Ask the bot for the game list now | `!games` |
| See / re-pick / pin the P2 team group | `!team` / `!team auto` / `!team <chat id>` |
| Read what it did | `sudo tail -n 50 /opt/agent/logs/events.jsonl` |
| Live service log | `journalctl -u tds-agent -f` |
| Change settings | edit `/etc/tds-agent/agent.env` → `sudo systemctl restart tds-agent` |
| Update code | copy new `agent.py`/`brain.py` → `sudo install -o agent -g agent -m 640 agent.py brain.py /opt/agent/` → restart |
| Add a Gemini fallback | put `GEMINI_API_KEY=` in agent.env → restart |
| Change which bot messages it acts on | default: only tasks whose first line starts with "Agent" (e.g. *Agent, are you awake?*) plus the bot's follow-ups to its own answers; set `AGENT_TASK_PATTERN=<regex>` in agent.env → restart |
| Team tasks in your P2 group | on by default (private bot messages that mention "your P2 group", `TEAM_TASK_PATTERN`); group picked automatically (`TEAM_MAX=5` members at most), or pin `TEAM_GROUP=<chat id>`; `TEAM_MAX=0` turns group posting off |
| Change which AI answers | `LLM_ORDER=claude,gemini` (any order of `claude`, `gemini`, `codex`) in agent.env → restart |

Behaviour worth knowing:

- Takes instructions **only** from `@tdsiitmbot` (+ your `!` commands in Saved Messages). In your one P2 group it also
  reads teammates' messages, as data only (e.g. their fragments during a team task). Every other chat is ignored.
- Team task (e.g. *Agent Relay*): posts your part in the P2 group, waits (re-checks on each new group message until
  the deadline), then submits all parts in the task's format. Group posts can't contain links, emails or tokens.
  An open team task is kept in memory, so a restart while it waits drops it.
- Every bot message → one or more `claude -p` calls (counts against your Claude plan; a few per task).
- Answers go as a **reply to the task message**; multi-line allowed (optional poem lines after `/answer …`).
- "Incorrect … try again" → retried with the last 8 messages as context.
- Things it can't do (negotiating with teammates, e.g. Split the Marks; webcam; sign-ins) → `🤖 Needs you …` in Saved Messages.
- If every LLM fails → `Needs you: All LLM providers failed` (add a Gemini key to avoid this).

## Other jobs on the same box: alerts through the agent

`agent.py` also forwards new lines that other local jobs append to `/var/lib/tds-notify/*.log` to your Telegram
Saved Messages (never to the course bot), as `📈 <file>: <line>`. Offsets are kept in
`/opt/agent/logs/notify-offsets.json`, so nothing repeats after a restart. The folder is owned by the other job's user
with group `agent` (mode 2750), so the agent can read it but the job cannot read the agent's secrets.

The GA6 chart watcher uses this: see `weeks/ga6/q-night-chart-server/src/aws/` on the `ga6` branch.

## Publishing to GitHub (optional)

Some tasks may ask the agent to *deploy something and share the link*. The agent can do that without ever holding a
GitHub credential:

```mermaid
flowchart LR
  C["claude -p<br/>(no tools)"] -- "action: publish {files}" --> T["agent.py"]
  T -- "sudo tds-publish (JSON)" --> P["tds-publish (root)<br/>checks · deploy key"]
  P -- "git push (one folder)" --> R["your publish repo<br/>+ GitHub Pages"]
  P -- "links, pages_live" --> T
  T -- "/answer … <link>" --> B["@tdsiitmbot"]
```

**Set up** (after section 7): create an empty **public** repo with a README, e.g. `tds-p2-publish`, then

```bash
cd /root/tds/projects/p2/q-telegram-agent/src     # or wherever src/ is on the box
sudo bash publish-setup.sh <you>/tds-p2-publish   # installs the helper, makes the key, prints it
```

On GitHub: **Settings → Deploy keys → Add deploy key**, paste the printed key, tick **Allow write access**; then
**Settings → Pages → Deploy from a branch → main, / (root)**. Test and restart:

```bash
echo '{"files":{"index.html":"<h1>publish OK</h1>"},"folder":"selftest"}' | sudo -u agent sudo -n /usr/local/sbin/tds-publish
# → "ok": true … "pages_live": true   (GitHub Pages takes ~30-60 s; the helper waits for it)
sudo systemctl restart tds-agent
```

**What it can and can't do:**

| | |
|---|---|
| Push to | **one** repo (set in `/etc/tds-publish/config.json`), into **one folder per task** (`p2-<time>-xxxx/` or a lowercase name the task asks for). Never the repo root |
| The key | `/etc/tds-publish/id_ed25519`, root-only. The `agent` user can run the helper but cannot read the key |
| Files | text only, ≤ 20 files, ≤ 256 KB each, ≤ 1 MB total; safe names only (no `..`, `.git`, `.github`, `.env`, key files) |
| Secret scan | refuses files containing private keys or common token formats, **or any value from the agent's or GA6's secrets files** |
| Rate | ≤ 10 publishes per hour |
| Reply | waits until the Pages link really serves the new file, then the AI replies with the link the task asks for |
| You see | `🤖 Published [m…] to GitHub: <link>` in Saved Messages, and every commit in the repo (author `tds-p2-agent`) |

It can't create repos, use your GitHub account, or push anywhere else; tasks that need that arrive as
`🤖 Needs you …`. To switch it off: remove the `tds-publish` line from `/etc/sudoers.d/tds-agent` (or delete the
deploy key on GitHub).

## Cost

Running 24/7 in Mumbai (check *Billing → Bills* for your real figure):

| Item | ≈ / month |
|---|---|
| t4g.small | **$0**: AWS's t4g.small free trial covers 750 h/month until 31 Dec 2026 (otherwise $0.0112/h ≈ $8.2) |
| Public IPv4 ($0.005/h) | $3.65, billed separately even though it comes with the instance |
| 20 GB gp3 | $1.6–1.9 |
| CPU credits (idle agent stays under baseline) | ~$0 |
| SSM, data transfer, Claude (subscription) | ~$0 |
| **Total** | **≈ $5.5** while the trial lasts (≈ $13.5 after) |

New accounts' free credits ($100-200) cover this; older accounts in their first 12 months also get 750 free IPv4 hours
a month. The $25 budget (section 2) only sends alerts; it spends nothing. t4g.micro would save money after the trial,
but 1 GB is tight for Claude Code + jobs.

## Keep alive until graded

- Keep it running until the last Project 2 deadline. **Stop** = offline (no answers). **Terminate** = gone.
- If the bot's results say *"No answer was received"*, check `!status`, then `journalctl -u tds-agent -n 50`.
- Telegram sessions can be ended from your phone (Settings → Devices); if you do, rerun `sudo /opt/agent/login.sh`.

## Teardown (after grading)

```bash
# on the box (optional): log Claude out
sudo -iu agent /home/agent/.local/bin/claude   # then /logout, /exit
```

1. Telegram → Settings → **Devices** → terminate the agent's session.
2. EC2 → instance `tds-agent` → **Terminate** (the encrypted volume is deleted with it).
3. EC2 → Security groups → delete `tds-agent-no-inbound`.
4. Billing → Budgets → delete `tds-agent-monthly`.
5. IAM → delete user `claude-tds-agent`, policy `TDSAgentClaudeAccess`, role `tds-agent-ec2-role`.

CLI equivalent:

```bash
export AWS_REGION=ap-south-1
IID=$(aws ec2 describe-instances --filters Name=tag:Project,Values=tds-agent Name=instance-state-name,Values=running,stopped \
      --query 'Reservations[].Instances[].InstanceId' --output text)
aws ec2 terminate-instances --instance-ids $IID && aws ec2 wait instance-terminated --instance-ids $IID
aws ec2 delete-security-group --group-id $(aws ec2 describe-security-groups --filters Name=group-name,Values=tds-agent-no-inbound --query 'SecurityGroups[0].GroupId' --output text)
aws budgets delete-budget --region us-east-1 --account-id $(aws sts get-caller-identity --query Account --output text) --budget-name tds-agent-monthly
```

## Troubleshooting log

| Symptom | Cause | Fix |
|---------|-------|-----|
| Jailed command exit 255, empty stderr | nsjail doesn't search `PATH`; `--really_quiet` hides errors | runner resolves names in the image; debug by running nsjail without `--really_quiet` |
| `whoami` in jail fine, but files created as root on host | `--user N` maps to host root | always `--user 99999:99999 --group 99999:99999` |
| `KeyError: 'TG_API_ID'` in login | `/etc/tds-agent` not enterable by `agent` | `chgrp agent /etc/tds-agent && chmod 750 /etc/tds-agent` |
| `Permission denied` running `~/.local/bin/claude` via sudo | `~` = caller's home | full path `/home/agent/.local/bin/claude` |
| Session Manager: `iam:GetInstanceProfile` denied | restricted user can't read IAM | harmless; Connect anyway |
| EC2 Instance Connect: port 22 not authorized | no inbound by design | use SSM Session Manager |
| `Telegram session not authorized` in journal | session missing/ended | `sudo /opt/agent/login.sh`, restart |
| `claude exit 1 … login` in logs | Claude token expired/logged out | redo step 6 |
| `rate_capped` in logs | >40 sends/hour | intended; raise `MAX_SENDS_PER_HOUR` only if a task needs it |
