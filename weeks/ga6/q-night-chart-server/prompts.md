# Prompt log — q-night-chart-server

## P1

- **Tool / model:** Claude (desktop app), Sonnet 5.5
- **Goal:** understand the question and set up something that does it unattended on the Mac

```text
check this question out
i want to set this up on the mac, how can i create a agent that watches it
```

- **Result:** worked. Wrote a polling watcher that starts Claude Code with Playwright.
- **Next:** use a browser MCP instead of Playwright.

---

## P2

- **Tool / model:** Claude (desktop app), Sonnet 5.5
- **Goal:** drive the real Chrome

```text
eh its using playwirght , cna you not just use the MCP way?
```

- **Result:** worked. Switched to `claude --chrome -p` with only Claude in Chrome tools plus file read/write.
- **Next:** install and test.

---

## P3

- **Tool / model:** Claude Code (`-p`), the unattended agent
- **Goal:** extract the values

The exact prompt is [src/prompt.md](src/prompt.md).

- **Result:** 12/12 on the mock chart, twice. Real chart not seen yet.

---

## P4

- **Tool / model:** Claude (desktop app), Sonnet 5.5
- **Goal:** make it work with any agent

```text
can you update teh solution to a general form so any AI LLM/agent service can do it from the CLI thing
without playright , like out implimenttaiom
```

- **Result:** first try added Playwright presets; after the second message, kept the Chrome-based design and added
  `AGENT_CMD`. Other agents not yet run.

---

## P5

- **Tool / model:** Claude (desktop app), Opus 5.5
- **Goal:** review the whole implementation and close the gaps

```text
check agsin the whole implementation
to adress Short windows can it be that is checks in realtime the dealine , and adpats
missing dealine, it should adpat basd on what it reads and analyse when its open
yes retry till the highest socre and or deadline
```

- **Result:** live deadline tracking, early and repeated submits, retries until full marks or time out, publish test.
  Mock and publish tests passed from the launchd job.

---

## P6

- **Tool / model:** Claude (desktop app), Opus 5.5
- **Goal:** follow page changes; stop tab groups piling up

```text
Changes to the question while it works on the q itself it can re read the page again
Changes to the status endpoint this too it can infer when it its solving the question
nah that will eat my up ram and clog the system how can we adress this
```

- **Result:** question script watched without AI (an agent can't spot a moved status endpoint, since it only starts
  once the status says open); tabs closed after each attempt. Mock and publish tests passed from the job.

---

## P7

- **Tool / model:** Claude (desktop app), Opus 5.5, with the AWS MCP connector and the desktop bridge
- **Goal:** move the watcher to the always-on Project 2 AWS box without disturbing the Telegram bot

```text
now back to the Ga6 q2 where we setup the watcher
can i take this to the aws instace too ?
i wont be able to sign in there would i ?
yes please , also it wont casue issues to the tele bot setup right ?
```

- **Result:** worked. Same `watcher.py` with a Linux path: headless Chromium through the Playwright MCP, a repo-only
  deploy key, alerts through the P2 bot, own user and systemd service. Box tests: status OK, publish OK, mock 12/12.
- **Next:** uninstall the Mac job so only one copy submits.

---

## P8

- **Tool / model:** Claude (desktop app), Opus 5.5
- **Goal:** document the AWS setup and the tools used

```text
can you add to the ga6 watcher about the aws setup and also talk about the connectors/plugins etc
```

- **Result:** this update: README, approaches (option E, connectors table), final.md (Linux how-to) and `src/aws/`.

---

## P9

- **Tool / model:** Claude (desktop app), Opus 5.5, with the AWS MCP connector and the desktop bridge
- **Goal:** one easy guide: the AWS + Claude Code box first, then GA6 and P2; drop the laptop version; allow other
  clouds and agents

```text
remove the mac option keep only aws
also add a section of generalisation so any claude code type agent or any cloud infra can be used , if possible
make the doc in such a way that the aws and cludecode set up is what is needed, then dive into the ga6 and p2 specifcs , make it very easy of some one to read and impliment
reomve the mac/local based write up
```

- **Result:** the "Always-on agent box" guide on the docs site (Parts 1-5); `watcher.py` now server-only;
  standalone `setup.sh` (Node 22 for ARM or x86, P2 alerts optional, `ga6-watcher` helper). Redeployed on the box:
  status OK, publish OK, mock chart 12/12.

---

## P10

- **Tool / model:** Claude (desktop app), Opus 5.5, with the AWS MCP connector
- **Goal:** keep the exam token away from the agent

```text
cant we have fucn that does htat, part of taking hte token , and we hand the fuction to the agent to run/call ?
```

- **Result:** `keyproxy.py` (own user, root-only secrets) adds the email and token to exam requests and swaps them for
  placeholders in replies; watcher and agent never hold them. Agent file tools denied secret paths; token-gated mock
  chart + leak check. On the box: check OK, publish OK, mock 12/12, leak check clean.

