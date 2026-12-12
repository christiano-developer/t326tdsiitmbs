# GA6 chart watcher

A small script polls every 30 s. When the chart opens it runs an AI agent CLI to read the chart, then the script
pushes the result to a public GitHub repo and submits the commit link.

## Pick an agent

| `AGENT` | Runs | Browser |
|---|---|---|
| `claude` (default) | Claude Code | Playwright MCP |
| `claude-chrome` | Claude Code | your signed-in Chrome (Claude in Chrome) |
| `codex` | OpenAI Codex CLI | Playwright MCP |
| `gemini` | Gemini CLI | Playwright MCP |
| `custom` | your command | whatever that agent has |

Log in to the agent's CLI first, then run `AGENT=codex bash install.sh`. For `custom`, put a line such as
`AGENT_CMD=mytool run {prompt}` in `.env` before installing; the tool must run unattended, have a browser and be able
to write files in its working directory. A plain chat model with no tools cannot do this: it needs an agent around it.

Other lines in `.env` (for example an API key) are passed to the agent.

- Log: `watcher.log`. Agent runs: `~/tds-ga6-runs/`.
- Keep the Mac plugged in with the lid open. Stop: `bash uninstall.sh`.
- The launchd part is macOS only. On Linux run `python3 watcher.py` under systemd or in tmux, after writing `.env`
  and creating the GitHub repo yourself.

Tested: `claude-chrome` on a mock chart. The other presets are written from each tool's documentation and have not
been run; `install.sh` runs the mock test before starting the watcher.
