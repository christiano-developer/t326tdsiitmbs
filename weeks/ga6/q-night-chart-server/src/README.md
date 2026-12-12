# GA6 chart watcher

Run `bash install.sh` once on the Mac. It checks the status call, runs a mock-chart test, then starts a
launchd job that polls every 30 s and starts Claude Code when the chart opens. Claude Code drives your own Chrome through the Claude in Chrome MCP.

Before installing: run `claude --chrome` once, pick the right browser with `/chrome`, and in the extension
allow only `exam.sanand.workers.dev` (and `127.0.0.1` for the test). Keep Chrome running.

- Log: `watcher.log`. Agent runs: `~/tds-ga6-runs/`.
- Secrets: `.env` here (git-ignored). Published files are scrubbed of the sign-in link, token and email.
- Keep the Mac plugged in with the lid open.
- Stop: `bash uninstall.sh` (after 20 Dec 2026).
