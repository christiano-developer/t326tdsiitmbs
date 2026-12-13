#!/usr/bin/env python3
"""GA6 chart watcher: poll every 30 s; when the chart opens run an agent CLI, publish, submit.

  python watcher.py --check          one status request, then exit
  python watcher.py --test           run the agent on a local mock chart (publishes nothing)
  python watcher.py --publish-test   push a dummy report to the GitHub repo (submits nothing)
  python watcher.py                  watch forever (what launchd / systemd runs)

While it runs, create test.now or publish-test.now next to this file to run those tests from the job.

During a window: the deadline is re-read every 15 s; any new valid report.json is submitted at once (best score
counts), then the agent keeps improving; attempts repeat until full marks, the window closes, or time runs out.
"""
import functools, hashlib, html, json, os, re, shlex, shutil, signal, subprocess, sys, threading, time, urllib.parse, urllib.request
from http import server as httpserver
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = Path(os.environ.get("GA6_RUNS", str(Path.home() / "tds-ga6-runs")))
TOOLS = ("tabs_context_mcp", "tabs_create_mcp", "tabs_close_mcp", "navigate", "computer",
         "read_page", "get_page_text", "find", "javascript_tool")
BASE = "https://exam.sanand.workers.dev"
QID = "q-night-chart-server"
SCRIPT = f"{BASE}/exam-tds-2026-09-ga6.js"   # public page script that defines the question
PATHS = {"status": "/night-chart-status", "submit": "/night-chart-submit", "chart": "/questionData"}
QUESTION = {"text": ""}                         # live question text, refreshed from SCRIPT
POLL = 30            # idle polling, seconds
WATCH = 15           # polling while the agent runs
MARGIN = 75          # seconds kept free before the deadline to publish and submit
RESUBMIT = 60        # at most one interim submit per this many seconds
NO_DEADLINE = 1200   # agent time per attempt when no deadline is known
MAX_ATTEMPTS = 6
MIN_RUN = 60         # do not start an attempt with less agent time than this
FILES = ("report.json", "README.md", "extract.txt", "deadline.txt")


def log(msg):
    print(f"{datetime.now():%F %T}  {msg}", flush=True)


def notify(msg):
    log(msg)
    if os.environ.get("NOTIFY_FILE"):  # Linux box: the Telegram agent forwards these lines to Saved Messages
        try:
            with open(os.environ["NOTIFY_FILE"], "a") as f:
                f.write(" ".join(str(msg).split()) + "\n")
        except OSError as e:
            log(f"could not queue the notification: {e}")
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
    path = PATHS.get(path, path)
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


def question_section():
    """This question's part of the public exam script (no sign-in needed)."""
    req = urllib.request.Request(SCRIPT, headers={"User-Agent": "Mozilla/5.0 (ga6-watcher)", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=30) as r:
        s = r.read().decode(errors="replace")
    i = s.index(QID)
    a, b = s.rfind("{default:", 0, i), s.find("{default:", i)
    return s[max(a, 0): b if b > 0 else len(s)]


def question_text(sec):
    out = []
    for p in re.findall(r"<p\b[^>]*>(.*?)</p>", sec, re.S):
        t = re.sub(r"<[^>]+>", "", re.sub(r"\$\{.*?\}", "...", p, flags=re.S))
        t = html.unescape(re.sub(r"\s+", " ", t)).strip()
        if t:
            out.append(t)
    return "\n".join(out)


def check_question(reason):
    """Re-read the question; notify if its text changed; follow renamed endpoints. Never raises."""
    try:
        sec = question_section()
    except Exception as e:
        log(f"could not read the question script ({reason}): {str(e)[:150]}")
        return
    found = {}
    for key, pat in (("status", r'fetch\("(/[\w-]*status)'), ("submit", r'fetch\("(/[\w-]*submit)'),
                     ("chart", r'href="(/[\w-]+)\?\$\{')):
        m = re.search(pat, sec)
        if m:
            found[key] = m.group(1)
    for key, path in found.items():
        if path != PATHS[key]:
            notify(f"The page now uses {path} for {key} (was {PATHS[key]}). Switched.")
            PATHS[key] = path
    text = question_text(sec)
    if not text:
        return
    saved = HERE / "question.txt"
    old = saved.read_text() if saved.exists() else None
    if old is not None and hashlib.sha256(old.encode()).digest() != hashlib.sha256(text.encode()).digest():
        (HERE / "question.prev.txt").write_text(old)
        notify("The chart question's text changed. The agent will get the new text (see question.txt).")
    if old != text:
        saved.write_text(text)
    QUESTION["text"] = text


def to_epoch(deadline):
    """Epoch seconds from a number (s or ms) or a date string; None if missing or unreadable."""
    if deadline in (None, ""):
        return None
    try:
        if isinstance(deadline, (int, float)) or re.fullmatch(r"\d+(\.\d+)?", str(deadline).strip()):
            x = float(deadline)
            return x / 1000 if x > 1e11 else x
        d = datetime.fromisoformat(str(deadline).strip().replace("Z", "+00:00"))
        return d.timestamp()  # naive times are taken as local time (TZ=Asia/Kolkata on the server)
    except ValueError:
        return None


def agent_command(prompt, cfg):
    """AGENT_CMD (any one-shot agent CLI with a browser tool) if set, else Claude Code driving your Chrome."""
    custom = os.environ.get("AGENT_CMD") or cfg.get("AGENT_CMD")
    if custom:
        parts = shlex.split(custom)
        if "{prompt}" not in parts:
            raise ValueError("AGENT_CMD must contain {prompt} as its own word")
        return [prompt if p == "{prompt}" else p for p in parts]
    if sys.platform != "darwin":  # Linux server: headless Chromium through the Playwright MCP (MCP_CONFIG)
        mcp = os.environ.get("MCP_CONFIG") or cfg.get("MCP_CONFIG") or str(HERE / "mcp.json")
        return ["claude", "-p", prompt, "--permission-mode", "acceptEdits", "--strict-mcp-config",
                "--mcp-config", mcp, "--allowedTools", "Read,Write,Edit,mcp__playwright",
                "--disallowedTools", "Bash,WebFetch,WebSearch,Task,NotebookEdit"]
    allowed = ",".join(["Read", "Write", "Edit"] + [f"mcp__claude-in-chrome__{t}" for t in TOOLS])
    return ["claude", "--chrome", "-p", prompt, "--permission-mode", "acceptEdits", "--allowedTools", allowed]


def start_agent(work, chart_url, budget, feedback=""):
    """Start the agent in `work` (its own process group) and return the process."""
    work.mkdir(parents=True, exist_ok=True)
    (work / "chart_url.txt").write_text(chart_url)
    for f in FILES:
        (work / f).unlink(missing_ok=True)
    pfile = HERE / ("prompt.md" if sys.platform == "darwin" or not (HERE / "prompt-linux.md").exists() else "prompt-linux.md")
    prompt = pfile.read_text().replace("{SECONDS}", str(int(budget)))
    if QUESTION["text"]:
        prompt += ("\n\nCurrent text of this question on the exam page, read just now. Where it differs from the "
                   "instructions above, it wins; if the required output changed, follow it and explain the change in "
                   "changes.txt:\n" + QUESTION["text"])
    if feedback:
        prompt += "\n\nPrevious attempt: " + feedback + " Find what was wrong and extract again with a different method."
    if sys.platform == "darwin":
        subprocess.run(["open", "-g", "-a", "Google Chrome"], check=False)
        time.sleep(3)
    cmd = agent_command(prompt, config())
    cmd[0] = shutil.which(cmd[0]) or cmd[0]
    out = open(work / "agent.log", "a")
    return subprocess.Popen(cmd, cwd=work, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            start_new_session=True)


def stop_agent(proc):
    """Ask the agent to stop (SIGINT ends its turn), then kill it and its helpers if needed."""
    if proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGINT)
        proc.wait(20)
    except ProcessLookupError:
        return
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()


MOCK_PAGE = "ga6-mock-chart.html"


def close_agent_tabs():
    """Close Chrome tabs left on the chart or the mock page (and so the agent's empty groups/windows). macOS only."""
    if sys.platform != "darwin":
        return
    marks = [PATHS["chart"] + "?", "/" + MOCK_PAGE]
    cond = " or ".join(f"URL contains {json.dumps(m)}" for m in marks)
    script = f"""
if application "Google Chrome" is running then
  tell application "Google Chrome"
    repeat with w in (every window)
      close (every tab of w whose {cond})
    end repeat
  end tell
end if"""
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=30)
    if r.returncode:
        log(f"could not close the agent's tabs: {r.stderr.strip()[:200]}")


def run_agent(work, chart_url, budget, feedback=""):
    proc = start_agent(work, chart_url, budget, feedback)
    try:
        proc.wait(budget)
    except subprocess.TimeoutExpired:
        log("agent ran out of time")
        stop_agent(proc)


def load_report(work):
    """Return the parsed report, or raise if it is not in the required shape."""
    rep = json.loads((work / "report.json").read_text())
    ok = (isinstance(rep.get("assignment"), str) and rep["assignment"] and isinstance(rep.get("values"), dict)
          and rep["values"] and all(type(v) is int for v in rep["values"].values()))
    if not ok:
        raise ValueError("report.json must have a string assignment and integer values")
    return {"assignment": rep["assignment"], "values": rep["values"]}


def try_report(work):
    try:
        return load_report(work)
    except Exception:
        pass
    try:  # the question changed its format and the agent said so in changes.txt: publish what it wrote
        rep = json.loads((work / "report.json").read_text())
        if (work / "changes.txt").exists() and isinstance(rep, dict) and rep:
            return rep
    except Exception:
        pass
    return None  # missing, half-written or wrong shape


def scrub(text, cfg):
    """Remove sign-in links, tokens and identifiers before anything goes public."""
    text = re.sub(r"https?://exam\.sanand\.workers\.dev\S*", "<chart-url>", text)
    for secret in (cfg["QUIZ_SIGN"], cfg["EMAIL"], cfg["EMAIL"].split("@")[0]):
        for form in (secret, urllib.parse.quote(secret, safe="")):
            text = text.replace(form, "<redacted>")
    return text


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          timeout=90).stdout.strip()


def publish(work, cfg, report=None):
    """Commit report.json, README.md and extract.txt to the public repo; return the commit permalink."""
    repo, name = RUNS / "publish", cfg["GH_REPO"]
    if not repo.exists():
        if shutil.which("gh"):
            subprocess.run(["gh", "repo", "clone", name, str(repo)], check=True, capture_output=True, timeout=90)
        else:  # Linux box: SSH deploy key with write access to this one repo
            subprocess.run(["git", "clone", "--quiet", f"git@github.com:{name}.git", str(repo)], check=True,
                           capture_output=True, timeout=90)
    else:
        git(repo, "pull", "--quiet", "--rebase")
    dest = repo / work.name
    dest.mkdir(exist_ok=True)
    (dest / "report.json").write_text(scrub(json.dumps(report or load_report(work), indent=2), cfg) + "\n")
    for f in ("README.md", "extract.txt"):
        src = work / f
        body = src.read_text(errors="replace") if src.exists() else "Extracted by an unattended coding agent.\n"
        (dest / f).write_text(scrub(body, cfg))
    git(repo, "add", "--", work.name)
    if subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--quiet"]).returncode:
        git(repo, "commit", "--quiet", "-m", f"ga6 chart report {work.name}")
        git(repo, "push", "--quiet", "origin", "HEAD")
    return f"https://github.com/{name}/blob/{git(repo, 'rev-parse', 'HEAD')}/{work.name}/report.json"


def handle_window(cfg, status):
    check_question("window opened")
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    chart = f"{BASE}{PATHS['chart']}?" + urllib.parse.urlencode(
        {"email": cfg["EMAIL"], "quizSign": cfg["QUIZ_SIGN"], "questionId": QID})
    st = {"deadline": status.get("deadline"), "active": True, "score": float(status.get("score") or 0),
          "page_deadline": None}
    work = None

    def refresh():
        try:
            s = http("status", cfg)
            if s.get("deadline") != st["deadline"] and s.get("active"):
                end = to_epoch(s.get("deadline"))
                log("deadline now " + (f"{datetime.fromtimestamp(end):%H:%M:%S}" if end else "not given"))
            st.update(deadline=s.get("deadline"), active=bool(s.get("active")), score=float(s.get("score") or 0))
        except Exception as e:
            log(f"status refresh failed (keeping last values): {scrub(str(e), cfg)[:150]}")

    def left():
        """Seconds to the deadline: from the status, else from deadline.txt the agent read off the page."""
        if work is not None and (work / "deadline.txt").exists():
            found = to_epoch((work / "deadline.txt").read_text().strip())
            if found and found != st["page_deadline"]:
                st["page_deadline"] = found
                log(f"agent read a deadline off the page: {datetime.fromtimestamp(found):%H:%M:%S}")
        end = to_epoch(st["deadline"]) or st["page_deadline"]
        return None if end is None else end - time.time()

    l0 = left()
    notify(f"Chart is open, {f'{int(l0 // 60)} min left' if l0 is not None else 'no deadline given'}. Starting the agent.")
    sent, sent_at, res = None, 0.0, None

    def submit(rep):
        nonlocal sent, sent_at
        link = publish(work, cfg, rep)
        r = http("submit", cfg, {"email": cfg["EMAIL"], "quizSign": cfg["QUIZ_SIGN"], "url": link})
        sent, sent_at = rep, time.time()
        notify(f"Submitted: {r.get('correct')}/{r.get('total')} exact, best mark {r.get('score')}")
        return r

    def perfect(r):
        return bool(r and r.get("total") and r.get("correct") == r.get("total")) or st["score"] >= 1

    feedback = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        refresh()
        l = left()
        if not st["active"] or perfect(res) or (l is not None and l < MARGIN + MIN_RUN):
            break
        budget = l - MARGIN if l is not None else NO_DEADLINE
        work = RUNS / f"{stamp}-try{attempt}"
        log(f"attempt {attempt}: agent has {int(budget)} s")
        try:
            proc = start_agent(work, chart, budget, feedback)
        except Exception as e:
            notify(f"Attempt {attempt} could not start: {scrub(str(e), cfg)[:200]}")
            feedback = f"the agent could not start: {scrub(str(e), cfg)[:200]}."
            time.sleep(10)
            continue
        started, closed = time.time(), False
        while True:
            finished = proc.poll() is not None
            rep = try_report(work)
            if rep and rep != sent and (finished or time.time() - sent_at >= RESUBMIT):
                try:
                    res = submit(rep)
                except Exception as e:
                    notify(f"Submit failed: {scrub(str(e), cfg)[:200]}")
                if perfect(res):
                    stop_agent(proc)
                    close_agent_tabs()
                    return True
            if finished:
                break
            time.sleep(WATCH)
            refresh()
            l = left()
            if not st["active"]:
                log("window closed; stopping the agent")
                stop_agent(proc)
                closed = True
                break
            if (l is not None and l < MARGIN) or (l is None and time.time() - started > budget):
                log("time is up; stopping the agent and submitting what it has")
                stop_agent(proc)  # the next pass of the loop submits any final report
        close_agent_tabs()
        if closed:
            break
        if (work / "changes.txt").exists():
            notify("The agent reports the question changed: " + scrub((work / "changes.txt").read_text(), cfg)[:200])
        if try_report(work) is None:
            feedback = "it did not write a valid report.json in time. Write report.json early and update it."
        elif res and try_report(work) == sent:
            feedback = f"the grader accepted only {res.get('correct')} of {res.get('total')} values."
    return perfect(res)


def publish_test(cfg):
    work = RUNS / f"selftest-{datetime.now():%Y%m%d-%H%M%S}"
    work.mkdir(parents=True)
    (work / "README.md").write_text("Publishing self-test of the GA6 watcher. Not a chart answer.\n")
    (work / "extract.txt").write_text("No extraction: this checks that the watcher can push.\n")
    try:
        link = publish(work, cfg, {"assignment": "SELFTEST", "values": {"D01": 1}})
        log(f"PUBLISH TEST PASSED: {link}")
        return 0
    except subprocess.CalledProcessError as e:
        log(f"PUBLISH TEST FAILED: {e.cmd[:4]} {scrub(str(e.stderr or e.stdout or ''), cfg)[:300]}")
    except Exception as e:
        log(f"PUBLISH TEST FAILED: {scrub(str(e), cfg)[:300]}")
    return 1


def self_test():
    """Full agent run against a local canvas chart (served on 127.0.0.1) whose values show only on hover."""
    work = RUNS / f"test-{datetime.now():%Y%m%d-%H%M%S}"
    work.mkdir(parents=True)
    truth = {f"D{i:02d}": 10000 + (i * 7919) % 48611 for i in range(1, 13)}
    page = work / MOCK_PAGE
    page.write_text((HERE / "mock_chart.html").read_text().replace("__DATA__", json.dumps(list(truth.items()))))
    handler = functools.partial(httpserver.SimpleHTTPRequestHandler, directory=str(work))
    server = httpserver.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    log("running the agent on the mock chart (a few minutes)...")
    run_agent(work, f"http://127.0.0.1:{server.server_port}/{MOCK_PAGE}", 600)
    server.shutdown()
    close_agent_tabs()
    got = (try_report(work) or {}).get("values")
    if not got:
        log(f"TEST FAILED: no valid report.json. See {work / 'agent.log'}")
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
    if "--publish-test" in sys.argv:
        return publish_test(cfg)
    if "--check" in sys.argv:
        check_question("check")
        log(f"question text: {len(QUESTION['text'])} chars, endpoints {PATHS}")
        s = http("status", cfg)
        log(f"status OK: active={s.get('active')} best score={s.get('score')}")
        return 0
    log("watching")
    check_question("start")
    handled, beat, errors = False, 0, 0
    while True:
        for name, job in (("test.now", self_test), ("publish-test.now", lambda: publish_test(cfg))):
            flag = HERE / name
            if flag.exists():
                flag.unlink()
                try:
                    job()
                except Exception as e:
                    log(f"{name} failed: {scrub(str(e), cfg)[:200]}")
        try:
            s = http("status", cfg)
            if "active" not in s:
                raise RuntimeError(f"status reply has no 'active' field; keys: {sorted(s)[:10]}")
            errors = 0
            if time.time() - beat > 3600:
                check_question("hourly")
                log(f"alive: active={s.get('active')} best score={s.get('score')}")
                beat = time.time()
            if not s.get("active"):
                handled = False  # the next window gets a fresh run
            elif not handled and float(s.get("score") or 0) < 1:
                handled = True
                handle_window(cfg, s)
        except Exception as e:
            errors += 1
            log(f"poll error: {scrub(str(e), cfg)[:200]}")
            if errors in (6, 60):  # maybe the page moved the endpoint: re-read it
                check_question("status keeps failing")
            if errors == 10:
                notify("Watcher cannot read the chart status. Check watcher.log.")
        time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
