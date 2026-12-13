# GA6 chart watcher on a Linux server (AWS EC2)

The same `watcher.py` runs unattended on the Project 2 EC2 box (Ubuntu 24.04, arm64), so it doesn't depend on a
laptop staying awake. Differences from the Mac setup:

| Mac | Linux box |
|-----|-----------|
| Claude Code drives your Chrome (`claude --chrome`) | Claude Code drives headless Chromium via the Playwright MCP ([mcp.json](mcp.json)); tools: Read/Write/Edit + `mcp__playwright` only |
| [prompt.md](../prompt.md) | [prompt-linux.md](../prompt-linux.md) (Playwright tools; never opens the exam page) |
| Pushes with your SSH key / `gh` | SSH **deploy key** with write access to the public report repo only |
| macOS notifications | Lines appended to `NOTIFY_FILE`; the P2 Telegram agent forwards them to Saved Messages |
| launchd job | systemd [tds-ga6-watcher.service](tds-ga6-watcher.service), own user `ga6`, `MemoryMax=1300M` |

No browser sign-in is needed: status, chart link and submit all use `EMAIL` + `QUIZ_SIGN` from `.env`, and the chart
opens from that signed link.

## Install

1. Node 22 into `/opt/node22` (official `linux-arm64` tarball, checksum-verified); Ubuntu's Node 18 is too old.
2. As root, from a folder holding these files, `watcher.py`, `prompt*.md`, `mock_chart.html` and the P2 `agent.py`:
   `bash setup-ga6.sh`. It creates user `ga6`, installs `@playwright/mcp` + Chromium + Claude Code, makes the
   deploy key, the notify queue `/var/lib/tds-notify/` and the service (not started), and prints the public key.
3. By hand: add the public key to the report repo (Settings → Deploy keys, **Allow write access**);
   `sudo -iu ga6 /home/ga6/.local/bin/claude` and log in; `sudo -u ga6 nano /opt/ga6/.env` with
   `EMAIL=`, `QUIZ_SIGN=`, `GH_REPO=` (then `chmod 600`).
4. Test as `ga6`: `python3 watcher.py --check`, `--publish-test`, `--test` (mock chart: 12/12 exact on 13 Dec 2026).
5. `sudo systemctl enable --now tds-ga6-watcher`, then uninstall the Mac job so only one copy submits.

Connectors and plugins used, and why the move: [../../approaches.md](../../approaches.md#moving-to-aws-option-e-13-dec).

Log: `/opt/ga6/watcher.log`. Runs: `/home/ga6/tds-ga6-runs/`. Stop: `sudo systemctl disable --now tds-ga6-watcher`.
