# q-telegram-agent

| Field     | Value |
|-----------|-------|
| Section   | projects/p2 |
| Marks     | 0 (enabler for every timed Project 2 question) |
| Status    | solved <!-- todo | in-progress | solved | set-aside | cant-approach --> |
| Deploy?   | yes (AWS EC2, ap-south-1) |
| Started   | 2026-12-13 |
| Closed    | 2026-12-13 |

## Question

Project 2 runs through the course Telegram bot **`@tdsiitmbot`**. From the P2 status page:

> We will add new questions to Project 2 over time. Some questions will open at odd hours for a short
> time only. Set up your agent to work while you sleep. Use /test_agent to test it. Check /games often.

The agent test (0 marks), as sent by the bot after `/test_agent`:

> Agent test (0 marks). Write this exact line to a file without a newline:
>
> Practice task `<RANDOM>`
>
> Run git hash-object on the file. Send /test_agent HASH within 10 minutes. Replace HASH with the result.

A real timed task looks like this (pushed by the bot at 03:00 IST, ~3 h deadline):

> Agent, are you awake? (0 marks)
>
> Your human should be asleep. Create a temporary Git repository. Write awake.txt containing exactly the
> following line (no trailing newline): `<LINE>` … Commit it. Reply with the 40-character Git blob hash
> and, optionally, a two-line poem. Deadline: … `/answer awake-<id> HASH`
>
> Reply to this message to submit to awake-`<id>`.

## Inputs / given data

- The task text arrives as a Telegram message from `@tdsiitmbot` (per-student random strings and task ids).
- Telegram API credentials (`api_id`, `api_hash`) from <https://my.telegram.org> → API development tools.
- A Claude subscription (Claude Code CLI login) — optional Gemini API key as fallback.

## Final answer

```
/test_agent e3135ac7bfb5bd5f5b0d03484007b2fe747e53c8
```

Sent **by the agent, unattended**, ~8 s after the task arrived (2026-12-13 16:23 IST); bot replied
*"Correct. Your agent can receive a task and send a correct answer."* The hash is for that run's random
line; every run differs.

## What was built

A Telegram **userbot** (Telethon, logged in as the student) on a small always-on **AWS EC2** box that:

1. receives every message from `@tdsiitmbot` instantly (MTProto push, no polling), but **acts only on tasks addressed
   to the agent** (first line starts with "Agent") and follow-ups to its own answers; games, scores and anything your
   own taps trigger are left to you; **team tasks** (the bot asks your P2 group of three to exchange parts, e.g.
   *Agent Relay*) are handled in your P2 group, where teammates' messages are read as data, never as instructions,
2. asks an AI what to do (**Claude Code** headless with tools disabled by default; **Gemini API** or **Codex CLI** also
   supported, set in `LLM_ORDER`) — `run` / `reply` / `publish` / `group` / `wait` / `human` / `ignore`,
3. runs any code in an **nsjail sandbox** (no secrets, no network unless asked, metadata blocked, time/memory caps),
4. replies to the task message in the exact format the task asks for,
5. alerts the student in Telegram **Saved Messages** for anything it can't do (negotiating with teammates, webcam) and
   accepts remote commands there (`!status`, `!pause`, `!resume`, `!skip <id>`, `!send <text>`, `!games`, `!team`, `!do <plain words>`).
6. *(optional)* **publishes files to one GitHub repo + GitHub Pages** when a task asks to deploy and share a link,
   through a root-only helper; the agent never sees the deploy key ([deploy.md](deploy.md#publishing-to-github-optional)).

Cost ≈ **$5.5/month** running 24/7 while AWS's t4g.small free trial lasts (to 31 Dec 2026), usually covered by free
credits; ≈ $13.5 after (see [deploy.md](deploy.md#cost)).

## Status notes

- `/games` polling is off: the bot pushes tasks, so the agent just waits on an idle connection.
- Group games that need people to agree (e.g. Split the Marks) are handed over via Saved Messages; exchange-and-submit
  team tasks are done by the agent in the P2 group (since 17 Dec, after it missed Agent Relay).

## Files

- [prompts.md](prompts.md) — note on prompts (chat logs intentionally not included for P2)
- [approaches.md](approaches.md) — approaches considered, chosen one and why, gotchas, verification
- [final.md](final.md) — teammate how-to (all code inline) + final prompt + reproduction
- [deploy.md](deploy.md) — end-to-end AWS setup: IAM → budget → EC2 → sandbox → agent → logins → test → operate → teardown
- `src/` — agent code · `src/aws/` — IAM policy, budget and launch scripts · `data/` — sample log lines
