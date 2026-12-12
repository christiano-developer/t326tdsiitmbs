#!/usr/bin/env python3
"""GA6 chart watcher: poll every 30 s; when the chart opens run an agent CLI, publish, submit.

  python watcher.py --check   one status request, then exit
  python watcher.py --test    run the agent on a local mock chart (publishes nothing)
  python watcher.py           watch forever (what launchd runs)
"""
import functools, json, os, re, shlex, shutil, subprocess, sys, threading, time, urllib.parse, urllib.request
from http import server as httpserver
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = Path(os.environ.get("GA6_RUNS", str(Path.home() / "tds-ga6-runs")))
BASE = "https://exam.sanand.workers.dev"
QID = "q-night-chart-server"
POLL = 30
FILES = ("report.json", "README.md", "extract.txt")


def log(msg):
    print(f"{datetime.now():%F %T}  {msg}", flush=True)


def notify(msg):
    log(msg)
    if sys.platform == "darwin":
        script = f'display notification {json.dumps(msg)} with title "TDS GA6" sound name "Glass"'
        subprocess.run(["osascript", "-e", script], check=False)


def config():
    env = {}
    if (HERE / ".env").exists():
        for line in (HERE / ".env").read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def http(path, cfg, body=None):
    headers = {"User-Agent": "Mozilla/5.0 (ga6-watcher)", "Accept": "application/json"}
    if body is None:
        url = f"{BASE}{path}?" + urllib.parse.urlencode(
            {"email": cfg["EMAIL"], "quizSign": cfg["QUIZ_SIGN"], "questionId": QID})
        data = None
    else:
        url, data = BASE + path, json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} from {path}: {e.read()[:300].decode(errors='replace')}")


def seconds_left(deadline):
    if not deadline:
        return 900
    if isinstance(deadline, (int, float)):
        end = deadline / 1000 if deadline > 1e11 else deadline
    else:
        end = datetime.fromisoformat(str(deadline).replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()
    return end - time.time()


BROWSER = ["npx", "-y", "@playwright/mcp@latest", "--headless", "--isolated"]
CHROME_TOOLS = ("tabs_context_mcp", "tabs_create_mcp", "tabs_close_mcp", "navigate", "computer",
                "read_page", "get_page_text", "find", "javascript_tool")


def agent_command(prompt, work, cfg):
    """Command line for the chosen agent. Each needs: a one-shot mode, a browser tool, file writing."""
    agent = os.environ.get("AGENT") or cfg.get("AGENT") or "claude"
    server = {"command": BROWSER[0], "args": BROWSER[1:]}
    if agent == "claude":  # Claude Code + Playwright MCP
        (work / "mcp.json").write_text(json.dumps({"mcpServers": {"playwright": server}}))
        return ["claude", "-p", prompt, "--mcp-config", "mcp.json", "--strict-mcp-config",
                "--permission-mode", "acceptEdits", "--allowedTools", "Read,Write,Edit,mcp__playwright"]
    if agent == "claude-chrome":  # Claude Code driving your own signed-in Chrome
        if sys.platform == "darwin":
            subprocess.run(["open", "-g", "-a", "Google Chrome"], check=False)
            time.sleep(3)
        allowed = ["Read", "Write", "Edit"] + [f"mcp__claude-in-chrome__{t}" for t in CHROME_TOOLS]
        return ["claude", "--chrome", "-p", prompt, "--permission-mode", "acceptEdits",
                "--allowedTools", ",".join(allowed)]
    if agent == "codex":  # OpenAI Codex CLI + Playwright MCP
        opts = [f"mcp_servers.playwright.command={json.dumps(server['command'])}",
                f"mcp_servers.playwright.args={json.dumps(server['args'])}",
                'mcp_servers.playwright.default_tools_approval_mode="approve"']
        flags = [x for o in opts for x in ("-c", o)]
        return ["codex", "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", *flags, prompt]
    if agent == "gemini":  # Gemini CLI + Playwright MCP
        (work / ".gemini").mkdir(exist_ok=True)
        (work / ".gemini" / "settings.json").write_text(
            json.dumps({"mcpServers": {"playwright": {**server, "trust": True}}}))
        return ["gemini", "-p", prompt, "--approval-mode", "auto_edit",
                "--allowed-mcp-server-names", "playwright"]
    if agent == "custom":  # any other CLI: AGENT_CMD=mytool run {prompt}
        parts = shlex.split(cfg.get("AGENT_CMD", ""))
        if "{prompt}" not in parts:
            raise ValueError("AGENT_CMD in .env must contain {prompt} as its own word")
        return [prompt if p == "{prompt}" else p for p in parts]
    raise ValueError(f"unknown AGENT: {agent}")


def run_agent(work, chart_url, budget, feedback=""):
    """The agent reads the chart and writes the three files into `work`."""
    work.mkdir(parents=True, exist_ok=True)
    (work / "chart_url.txt").write_text(chart_url)
    for f in FILES:
        (work / f).unlink(missing_ok=True)
    prompt = (HERE / "prompt.md").read_text().replace("{SECONDS}", str(int(budget)))
    if feedback:
        prompt += "\n\nPrevious attempt: " + feedback + " Find what was wrong and extract again with a different method."
    cfg = config()
    cmd = agent_command(prompt, work, cfg)
    cmd[0] = shutil.which(cmd[0]) or cmd[0]
    # other .env entries (for example an API key your agent needs) reach the agent; the sign-in values do not
    extra = {k: v for k, v in cfg.items() if k not in ("EMAIL", "QUIZ_SIGN", "GH_REPO", "AGENT", "AGENT_CMD")}
    with open(work / "agent.log", "a") as out:
        try:
            subprocess.run(cmd, cwd=work, env={**os.environ, **extra}, stdout=out, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=budget, check=False)
        except subprocess.TimeoutExpired:
            log("agent ran out of time")


def load_report(work):
    """Return the parsed report, or raise if it is not in the required shape."""
    rep = json.loads((work / "report.json").read_text())
    ok = (isinstance(rep.get("assignment"), str) and rep["assignment"] and isinstance(rep.get("values"), dict)
          and rep["values"] and all(type(v) is int for v in rep["values"].values()))
    if not ok:
        raise ValueError("report.json must have a string assignment and integer values")
    return {"assignment": rep["assignment"], "values": rep["values"]}


def scrub(text, cfg):
    """Remove sign-in links, tokens and identifiers before anything goes public."""
    text = re.sub(r"https?://exam\.sanand\.workers\.dev\S*", "<chart-url>", text)
    private = [v for k, v in cfg.items() if k not in ("GH_REPO", "AGENT", "AGENT_CMD") and len(v) > 5]
    for secret in (x for x in (*private, cfg["EMAIL"].split("@")[0]) if len(x) > 3):
        for form in (secret, urllib.parse.quote(secret, safe="")):
            text = text.replace(form, "<redacted>")
    return text


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          timeout=90).stdout.strip()


def publish(work, cfg):
    repo, name = RUNS / "publish", cfg["GH_REPO"]
    if not repo.exists():
        subprocess.run(["gh", "repo", "clone", name, str(repo)], check=True, timeout=90)
    else:
        git(repo, "pull", "--quiet", "--rebase")
    dest = repo / work.name
    dest.mkdir(exist_ok=True)
    (dest / "report.json").write_text(json.dumps(load_report(work), indent=2) + "\n")
    for f in ("README.md", "extract.txt"):
        src = work / f
        body = src.read_text(errors="replace") if src.exists() else "Extracted by an unattended coding agent.\n"
        (dest / f).write_text(scrub(body, cfg))
    git(repo, "add", "--", work.name)
    git(repo, "commit", "--quiet", "-m", f"ga6 chart report {work.name}")
    git(repo, "push", "--quiet", "origin", "HEAD")
    return f"https://github.com/{name}/blob/{git(repo, 'rev-parse', 'HEAD')}/{work.name}/report.json"


def handle_window(cfg, status):
    deadline = status.get("deadline")
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    chart = f"{BASE}/questionData?" + urllib.parse.urlencode(
        {"email": cfg["EMAIL"], "quizSign": cfg["QUIZ_SIGN"], "questionId": QID})
    notify(f"Chart is open, {int(seconds_left(deadline) // 60)} min left. Starting the agent.")
    feedback = ""
    for attempt in range(1, 4):
        budget = min(seconds_left(deadline) - 90, 900)
        if budget < 60:
            break
        work = RUNS / f"{stamp}-try{attempt}"
        try:
            run_agent(work, chart, budget, feedback)
            link = publish(work, cfg)
            res = http("/night-chart-submit", cfg,
                       {"email": cfg["EMAIL"], "quizSign": cfg["QUIZ_SIGN"], "url": link})
            notify(f"Submitted: {res.get('correct')}/{res.get('total')} exact, best mark {res.get('score')}")
            if res.get("total") and res.get("correct") == res.get("total"):
                return True
            feedback = f"the grader accepted only {res.get('correct')} of {res.get('total')} values."
        except Exception as e:
            notify(f"Attempt {attempt} failed: {scrub(str(e), cfg)[:200]}")
            feedback = f"the attempt failed with: {scrub(str(e), cfg)[:300]}"
            time.sleep(10)
    return False


def self_test():
    """Full agent run against a local canvas chart (served on 127.0.0.1) whose values show only on hover."""
    work = RUNS / f"test-{datetime.now():%Y%m%d-%H%M%S}"
    work.mkdir(parents=True)
    truth = {f"D{i:02d}": 10000 + (i * 7919) % 48611 for i in range(1, 13)}
    page = work / "mock.html"
    page.write_text((HERE / "mock_chart.html").read_text().replace("__DATA__", json.dumps(list(truth.items()))))
    handler = functools.partial(httpserver.SimpleHTTPRequestHandler, directory=str(work))
    server = httpserver.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log("running the agent on the mock chart (a few minutes)...")
    run_agent(work, f"http://127.0.0.1:{server.server_port}/mock.html", 600)
    server.shutdown()
    try:
        got = load_report(work)["values"]
    except Exception as e:
        log(f"TEST FAILED: {e}. See {work / 'agent.log'}")
        return 1
    right = sum(got.get(k) == v for k, v in truth.items())
    log(f"TEST {'PASSED' if right == len(truth) else 'FAILED'}: {right}/{len(truth)} exact. Log: {work / 'agent.log'}")
    return 0 if right == len(truth) else 1


def main():
    os.environ.pop("ANTHROPIC_API_KEY", None)  # use the Claude Code login
    RUNS.mkdir(parents=True, exist_ok=True)
    if "--test" in sys.argv:
        return self_test()
    cfg = config()
    if "--check" in sys.argv:
        s = http("/night-chart-status", cfg)
        log(f"status OK: active={s.get('active')} best score={s.get('score')}")
        return 0
    log("watching")
    done, beat, errors = None, 0, 0
    while True:
        flag = HERE / "test.now"  # create this file to run the mock test from the background job
        if flag.exists():
            flag.unlink()
            try:
                self_test()
            except Exception as e:
                log(f"TEST FAILED: {e}")
        try:
            s = http("/night-chart-status", cfg)
            errors = 0
            if time.time() - beat > 3600:
                log(f"alive: active={s.get('active')} best score={s.get('score')}")
                beat = time.time()
            key = str(s.get("deadline"))
            if s.get("active") and key != done and float(s.get("score") or 0) < 1:
                done = key  # one set of up to 3 attempts per window
                handle_window(cfg, s)
        except Exception as e:
            errors += 1
            log(f"poll error: {scrub(str(e), cfg)[:200]}")
            if errors == 10:
                notify("Watcher cannot read the chart status. Check watcher.log.")
        time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
