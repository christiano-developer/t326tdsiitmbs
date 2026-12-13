# GA6 chart watcher (server)

Runs unattended on an always-on Ubuntu server: polls the GA6 chart status every 30 s, and when the chart opens starts
Claude Code with a headless browser (Playwright MCP) to read it, then publishes and submits.

```bash
sudo bash setup.sh            # once (safe to rerun); prints the next steps
sudo ga6-watcher --test       # mock chart: expect TEST PASSED: 12/12 exact
sudo systemctl enable --now tds-ga6-watcher
```

Step-by-step (AWS box, GitHub deploy key, Claude login, secrets, other clouds/agents):
[Always-on agent box guide](https://christiano-developer.github.io/t326tdsiitmbs/agent-box/), Parts 1-2 and 4.

| File | Purpose |
|---|---|
| `watcher.py` | the watcher (stdlib Python): polling, deadline, validation, scrubbing, publish, submit, retries, alerts |
| `prompt.md` | the agent's instructions |
| `mcp.json` | Playwright MCP config: headless Chromium, fresh profile per run |
| `setup.sh` | installs everything on Ubuntu 22.04/24.04 (ARM or x86) |
| `tds-ga6-watcher.service` | systemd unit (own user `ga6`, memory cap) |
| `mock_chart.html` | canvas chart with hover-only values, used by `--test` |
| `env.example` | names of the secrets in `/opt/ga6/.env` |
