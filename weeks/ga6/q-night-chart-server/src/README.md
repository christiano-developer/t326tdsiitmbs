# GA6 chart watcher

> Now running on the Project 2 AWS EC2 box (headless Chromium, systemd): see [aws/README.md](aws/README.md).
> The Mac setup below still works.

A small script polls every 30 s. When the chart opens it runs an AI agent CLI that reads the chart in your own
Chrome; the script then pushes the result to a public GitHub repo and submits the commit link.

## Agent

By default: Claude Code with Claude in Chrome. Run `claude --chrome` once, pick your browser with `/chrome`, approve
the sites when asked, then `bash install.sh`.

Any other agent CLI works if it can run unattended, control your browser (its own browser MCP or extension) and write
files in its working directory. Set it up in that tool first, then give its command with `{prompt}` as a separate word:

```bash
AGENT_CMD='codex exec --skip-git-repo-check --sandbox workspace-write {prompt}' bash install.sh
AGENT_CMD='gemini -p {prompt} --approval-mode auto_edit' bash install.sh
```

The browser tool must be allowed to run without asking (in Codex: `default_tools_approval_mode = "approve"` for that
MCP server; in Gemini: `"trust": true`). These two lines are examples from the tools' documentation and have not been
run. `install.sh` starts the watcher only if the mock test passes.

- Log: `watcher.log`. Agent runs: `~/tds-ga6-runs/`.
- Keep the Mac plugged in with the lid open and Chrome running. Stop: `bash uninstall.sh`.
