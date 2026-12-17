#!/usr/bin/env python3
"""GA6 chart watcher: poll every 30 s; when the chart opens run an agent CLI, publish, submit.

  python watcher.py --check          one status request, then exit
  python watcher.py --test           run the agent on a local, token-protected mock chart through the key proxy
                                     (publishes nothing) and check that the token never reached the agent
  python watcher.py --publish-test   push a dummy report to the GitHub repo (submits nothing)
  python watcher.py                  watch forever (what systemd runs)

While it runs, create test.now or publish-test.now next to this file to run those tests from the job.

During a window: the deadline is re-read every 15 s; any new valid report.json is submitted at once (best score
counts), then the agent keeps improving; attempts repeat until full marks, the window closes, or time runs out.

Key proxy (GA6_KEYPROXY=http://127.0.0.1:8765): the email and quiz token live only in keyproxy.py's process (its own
user, root-only secrets file). The watcher and the agent use the placeholders __GA6_EMAIL__ / __GA6_SIGN__ and talk to
the exam site through the proxy, which swaps the real values in on the way out and back out of everything returned.
"""
import functools, hashlib, html, json, os, re, shlex, shutil, signal, subprocess, sys, threading, time, urllib.parse, urllib.request
from http import server as httpserver
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = Path(os.environ.get("GA6_RUNS", str(Path.home() / "tds-ga6-runs")))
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
MAX_ATTEMPTS = 6     # agent runs per window (a run whose report could not be submitted does not count)
NOTIFY_EVERY = 600   # while submits keep failing, Telegram gets at most one message per this many seconds
# What the exam page asks for: a public GitHub link to report.json at the repo root, at a full 40-character commit.
REQUIRED = ("report.json", "README.md", "extract.txt")
INTERNAL = {"changes.txt", "deadline.txt", "chart_url.txt", "question.txt", "agent.log"}   # never published
READBACK_TRIES = 8   # after a push, read the files back from GitHub's public URLs (5 s apart) before submitting
LINK_RE = re.compile(r"^https://github\.com/[\w.-]+/[\w.-]+/blob/[0-9a-f]{40}/report\.json$")
MIN_RUN = 60         # do not start an attempt with less agent time than this
FILES = ("report.json", "README.md", "extract.txt", "deadline.txt")
KEYPROXY = os.environ.get("GA6_KEYPROXY", "").rstrip("/")   # e.g. http://127.0.0.1:8765; empty = direct (old) mode
PH_EMAIL, PH_SIGN = "__GA6_EMAIL__", "__GA6_SIGN__"
# Files and folders the agent's file tools may never touch (secrets, keys, this code, other processes).
AGENT_DENY = ["//opt/ga6/**", "//home/ga6/.ssh/**", "//home/ga6/.claude/**", "//home/ga6/.claude.json",
              "//etc/tds-ga6/**", "//proc/**", "//usr/local/lib/tds-ga6/**", "//var/lib/tds-notify/**"]


def log(msg):
    print(f"{datetime.now():%F %T}  {msg}", flush=True)


def notify(msg):
    """Log it; if NOTIFY_FILE is set, also queue it (the P2 Telegram agent forwards it to Saved Messages)."""
    log(msg)
    if os.environ.get("NOTIFY_FILE"):
        try:
            with open(os.environ["NOTIFY_FILE"], "a") as f:
                f.write(" ".join(str(msg).split()) + "\n")
        except OSError as e:
            log(f"could not queue the notification: {e}")


def config():
    env = {}
    if (HERE / ".env").exists():
        for line in (HERE / ".env").read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    if KEYPROXY:  # the real values live only in the key proxy; this process never holds them
        env["EMAIL"], env["QUIZ_SIGN"] = PH_EMAIL, PH_SIGN
    return env


def api():
    """Where exam requests go: the local key proxy if configured, else the exam site directly."""
    return KEYPROXY or BASE


def keyproxy_ok():
    try:
        with urllib.request.urlopen(KEYPROXY + "/__keyproxy_health__", timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def http(path, cfg, body=None):
    path = PATHS.get(path, path)
    headers = {"User-Agent": "Mozilla/5.0 (ga6-watcher)", "Accept": "application/json"}
    if body is None:
        url = f"{api()}{path}?" + urllib.parse.urlencode(
            {"email": cfg["EMAIL"], "quizSign": cfg["QUIZ_SIGN"], "questionId": QID})
        data = None
    else:
        url, data = api() + path, json.dumps(body).encode()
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
        return d.timestamp()  # naive times are taken as local time (the service sets TZ=Asia/Kolkata)
    except ValueError:
        return None


def agent_command(prompt, cfg):
    """AGENT_CMD if set (any one-shot agent CLI that has the Playwright MCP), else Claude Code.

    Claude Code gets only file tools and the Playwright MCP (headless Chromium, from MCP_CONFIG);
    shell, web fetch and web search are off.
    """
    custom = os.environ.get("AGENT_CMD") or cfg.get("AGENT_CMD")
    if custom:
        parts = shlex.split(custom)
        if "{prompt}" not in parts:
            raise ValueError("AGENT_CMD must contain {prompt} as its own word")
        return [prompt if p == "{prompt}" else p for p in parts]
    mcp = os.environ.get("MCP_CONFIG") or cfg.get("MCP_CONFIG") or str(HERE / "mcp.json")
    return ["claude", "-p", prompt, "--permission-mode", "acceptEdits", "--strict-mcp-config",
            "--mcp-config", mcp, "--allowedTools", "Read,Write,Edit,mcp__playwright",
            "--disallowedTools", ",".join(["Bash", "WebFetch", "WebSearch", "Task", "NotebookEdit"] +
                                          [f"{t}({p})" for p in AGENT_DENY for t in ("Read", "Edit")])]  # Edit covers all edit tools


def start_agent(work, chart_url, budget, feedback=""):
    """Start the agent in `work` (its own process group) and return the process."""
    work.mkdir(parents=True, exist_ok=True)
    (work / "chart_url.txt").write_text(chart_url)
    for f in FILES:
        (work / f).unlink(missing_ok=True)
    prompt = (HERE / "prompt.md").read_text().replace("{SECONDS}", str(int(budget)))
    if QUESTION["text"]:
        prompt += ("\n\nCurrent text of this question on the exam page, read just now. Where it differs from the "
                   "instructions above, it wins; if the required output changed, follow it and explain the change in "
                   "changes.txt:\n" + QUESTION["text"])
    if feedback:
        prompt += "\n\nPrevious attempt: " + feedback + " Find what was wrong and extract again with a different method."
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
    text = re.sub(r"https?://(127\.0\.0\.1|localhost):\d+\S*", "<chart-url>", text)
    for secret in (cfg["QUIZ_SIGN"], cfg["EMAIL"], cfg["EMAIL"].split("@")[0]):
        for form in (secret, urllib.parse.quote(secret, safe="")):
            text = text.replace(form, "<redacted>")
    return text


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
                          timeout=90).stdout.strip()


def extra_files(work):
    """Files the live question text names (beyond the usual three) that the agent wrote: published at the root too."""
    named = set(re.findall(r"\b[\w-]+\.(?:json|md|txt|csv|py|js|html|ya?ml)\b", QUESTION["text"] or ""))
    return sorted(f for f in named - set(REQUIRED) - INTERNAL
                  if (work / f).is_file() and "/" not in f and not f.startswith("."))


def read_back(name, sha, files, expected):
    """Like the grader: fetch each file at this commit from GitHub's public raw URLs, without credentials."""
    for i in range(READBACK_TRIES):
        bad = []
        for f in files:
            url = f"https://raw.githubusercontent.com/{name}/{sha}/{f}"
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"Cache-Control": "no-cache"}),
                                            timeout=20) as r:
                    body = r.read().decode("utf-8", "replace")
                if f == "report.json" and json.loads(body) != expected:
                    bad.append(f"{f} (different content)")
            except Exception as e:
                bad.append(f"{f} ({str(e)[:60]})")
        if not bad:
            return
        time.sleep(5)
    raise RuntimeError(f"GitHub does not serve the commit publicly yet: {', '.join(bad)}")


def publish(work, cfg, report=None):
    """Commit report.json, README.md and extract.txt at the ROOT of the public repo (as the exam page's example
    link .../blob/COMMIT/report.json shows); return the commit permalink."""
    repo, name = RUNS / "publish", cfg["GH_REPO"]
    if not repo.exists():
        # SSH deploy key (~/.ssh/id_ed25519) with write access to this one repo
        subprocess.run(["git", "clone", "--quiet", f"git@github.com:{name}.git", str(repo)], check=True,
                       capture_output=True, timeout=90)
    else:
        git(repo, "pull", "--quiet", "--rebase")
    final = json.loads(scrub(json.dumps(report or load_report(work)), cfg))
    (repo / "report.json").write_text(json.dumps(final, indent=2) + "\n")
    extras = extra_files(work)
    for f in ("README.md", "extract.txt", *extras):
        src = work / f
        body = src.read_text(errors="replace") if src.exists() else "Extracted by an unattended coding agent.\n"
        (repo / f).write_text(scrub(body, cfg))
    git(repo, "add", "--", *REQUIRED, *extras)
    if subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--quiet"]).returncode:
        git(repo, "commit", "--quiet", "-m", f"ga6 chart report {work.name}")
        git(repo, "push", "--quiet", "origin", "HEAD")
    sha = git(repo, "rev-parse", "HEAD")
    tree = set(git(repo, "ls-tree", "--name-only", sha).split("\n"))
    missing = (set(REQUIRED) | set(extras)) - tree
    link = f"https://github.com/{name}/blob/{sha}/report.json"
    if missing or not LINK_RE.match(link):
        raise RuntimeError(f"published commit is not in the required shape (missing at root: {sorted(missing)}, "
                           f"link {link})")
    read_back(name, sha, [*REQUIRED, *extras], final)
    if extras:
        log(f"also published, as the question names them: {', '.join(extras)}")
    return link


def requirement_check():
    """Warn if the live question text no longer matches what publish() does (then a human should look)."""
    t = (QUESTION["text"] or "").lower()
    if not t:
        return
    expected = ["report.json", "readme.md", "extract.txt", "commit"]
    gone = [w for w in expected if w not in t]
    if gone:
        notify(f"Heads-up: the chart question no longer mentions {', '.join(gone)}. The watcher still publishes "
               f"report.json, README.md, extract.txt at the repo root; check the question.")


def handle_window(cfg, status):
    check_question("window opened")
    requirement_check()
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    chart = f"{api()}{PATHS['chart']}?" + urllib.parse.urlencode(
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
    fail = {"count": 0, "last_try": 0.0, "last_notify": 0.0, "error": "", "report": None}

    def submit(rep):
        """Publish and submit; on failure remember the report so it is retried until the window closes."""
        nonlocal sent, sent_at, res
        fail["last_try"] = time.time()
        try:
            link = publish(work, cfg, rep)
            r = http("submit", cfg, {"email": cfg["EMAIL"], "quizSign": cfg["QUIZ_SIGN"], "url": link})
        except Exception as e:
            fail["count"] += 1
            fail["error"], fail["report"] = scrub(str(e), cfg)[:300], rep
            if fail["count"] == 1 or time.time() - fail["last_notify"] >= NOTIFY_EVERY:
                fail["last_notify"] = time.time()
                notify(f"Submit failed ({fail['count']}x so far; retrying every {RESUBMIT} s until the chart "
                       f"closes): {fail['error'][:200]}")
            else:
                log(f"Submit failed again ({fail['count']}x): {fail['error'][:200]}")
            return None
        if fail["count"]:
            notify(f"Submit worked after {fail['count']} failed tries.")
        fail.update(count=0, report=None)
        sent, sent_at, res = rep, time.time(), r
        notify(f"Submitted {link}: {r.get('correct')}/{r.get('total')} exact, best mark {r.get('score')}")
        return r

    def perfect(r):
        return bool(r and r.get("total") and r.get("correct") == r.get("total")) or st["score"] >= 1

    feedback, attempt = "", 0
    while True:
        refresh()
        l = left()
        if not st["active"] or perfect(res) or (l is not None and l < MARGIN):
            break
        if fail["report"] is not None:
            # A good report exists but the server would not take it. Re-running the agent cannot fix that:
            # keep re-submitting it until it is accepted or the chart closes.
            if time.time() - fail["last_try"] >= RESUBMIT:
                submit(fail["report"])
            else:
                time.sleep(WATCH)
            continue
        if attempt >= MAX_ATTEMPTS or (l is not None and l < MARGIN + MIN_RUN):
            break
        attempt += 1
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
            if rep and rep != sent and (finished or time.time() - max(sent_at, fail["last_try"]) >= RESUBMIT):
                submit(rep)
                if perfect(res):
                    stop_agent(proc)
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
        if closed:
            break
        if (work / "changes.txt").exists():
            notify("The agent reports the question changed: " + scrub((work / "changes.txt").read_text(), cfg)[:200])
        if try_report(work) is None:
            feedback = "it did not write a valid report.json in time. Write report.json early and update it."
        elif res and try_report(work) == sent:
            feedback = f"the grader accepted only {res.get('correct')} of {res.get('total')} values."
    if fail["report"] is not None:
        notify(f"The chart closed and the server never accepted the report ({fail['count']} tries). Last error: "
               f"{fail['error'][:200]}. The last commit link is in watcher.log.")
    return perfect(res)


def publish_test(cfg):
    """Pushes a dummy report to the root of the repo and reads it back publicly (the next real run overwrites it)."""
    work = RUNS / f"selftest-{datetime.now():%Y%m%d-%H%M%S}"
    work.mkdir(parents=True)
    (work / "README.md").write_text("Publishing self-test of the GA6 watcher. Not a chart answer.\n")
    (work / "extract.txt").write_text("No extraction: this checks that the watcher can push.\n")
    try:
        link = publish(work, cfg, {"assignment": "SELFTEST", "values": {"D01": 1}})
        log(f"PUBLISH TEST PASSED (report.json, README.md, extract.txt at the repo root): {link}")
        return 0
    except subprocess.CalledProcessError as e:
        log(f"PUBLISH TEST FAILED: {e.cmd[:4]} {scrub(str(e.stderr or e.stdout or ''), cfg)[:300]}")
    except Exception as e:
        log(f"PUBLISH TEST FAILED: {scrub(str(e), cfg)[:300]}")
    return 1


TEST_EMAIL, TEST_SIGN = "mock.student4242@example.org", "MockSign-7f3a9c2e5b1d4e6f"


def load_keyproxy():
    """The root-owned copy the service runs (the agent cannot edit it), else the one next to this file."""
    for d in ("/usr/local/lib/tds-ga6", str(HERE)):
        if Path(d, "keyproxy.py").exists():
            sys.path.insert(0, d)
            import keyproxy
            return keyproxy
    raise RuntimeError("keyproxy.py not found")


def self_test():
    """Full agent run against a local canvas chart (values only on hover) that, like the real one, needs the email and
    token on the page and on its data request. The agent reaches it only through the key proxy, holding placeholders;
    afterwards every file it produced is searched for the test token and email."""
    work = RUNS / f"test-{datetime.now():%Y%m%d-%H%M%S}"
    work.mkdir(parents=True)
    truth = {f"D{i:02d}": 10000 + (i * 7919) % 48611 for i in range(1, 13)}
    tpl = (HERE / "mock_chart.html").read_text()

    class Upstream(httpserver.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            q = dict(urllib.parse.parse_qsl(u.query))
            ok = q.get("email") == TEST_EMAIL and q.get("quizSign") == TEST_SIGN
            if u.path == PATHS["chart"] and ok:
                origin = f"http://127.0.0.1:{self.server.server_port}"
                body, ctype = (tpl.replace("__EMAIL__", TEST_EMAIL).replace("__SIGN__", TEST_SIGN)
                               .replace("__ORIGIN__", origin)), "text/html; charset=utf-8"
            elif u.path == "/mockdata" and ok:
                body, ctype = json.dumps(list(truth.items())), "application/json"
            else:
                self.send_response(403 if u.path in (PATHS["chart"], "/mockdata") else 404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.end_headers()
            self.wfile.write(body.encode())

    upstream = httpserver.ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    proxy = load_keyproxy().make_server(f"http://127.0.0.1:{upstream.server_port}", TEST_EMAIL, TEST_SIGN)
    for srv in (upstream, proxy):
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    chart = f"http://127.0.0.1:{proxy.server_port}{PATHS['chart']}?" + urllib.parse.urlencode(
        {"email": PH_EMAIL, "quizSign": PH_SIGN, "questionId": QID})
    log("running the agent on the token-protected mock chart via the key proxy (a few minutes)...")
    started = time.time()
    run_agent(work, chart, 600)
    upstream.shutdown()
    proxy.shutdown()

    secrets = {TEST_SIGN, TEST_EMAIL, TEST_EMAIL.split("@")[0]}
    secrets |= {urllib.parse.quote(x, safe="") for x in secrets}
    leaks = []
    for root in (work, RUNS / "playwright"):
        for f in root.rglob("*") if root.exists() else []:
            if f.is_file() and f.stat().st_mtime >= started - 5:
                data = f.read_bytes()
                leaks += [f"{f.name}" for x in secrets if x.encode() in data]
    log("LEAK CHECK: " + ("clean (the test token and email never reached the agent)" if not leaks
                          else "FAILED, found in: " + ", ".join(sorted(set(leaks)))))
    got = (try_report(work) or {}).get("values")
    if not got:
        log(f"TEST FAILED: no valid report.json. See {work / 'agent.log'}")
        return 1
    right = sum(got.get(k) == v for k, v in truth.items())
    passed = right == len(truth) and not leaks
    log(f"TEST {'PASSED' if passed else 'FAILED'}: {right}/{len(truth)} exact. Log: {work / 'agent.log'}")
    return 0 if passed else 1


def main():
    os.environ.pop("ANTHROPIC_API_KEY", None)  # use the Claude Code login
    RUNS.mkdir(parents=True, exist_ok=True)
    if "--test" in sys.argv:
        return self_test()
    cfg = config()
    if "--publish-test" in sys.argv:
        return publish_test(cfg)
    if "--check" in sys.argv:
        if KEYPROXY:
            log(f"key proxy {KEYPROXY}: " + ("OK" if keyproxy_ok() else "NOT REACHABLE (sudo systemctl status tds-ga6-keyproxy)"))
        else:
            log("key proxy: off (direct mode: EMAIL and QUIZ_SIGN are read from .env)")
        check_question("check")
        log(f"question text: {len(QUESTION['text'])} chars, endpoints {PATHS}")
        s = http("status", cfg)
        log(f"status OK: active={s.get('active')} best score={s.get('score')}")
        return 0
    log("watching" + (" through the key proxy" if KEYPROXY else " (direct mode, no key proxy)"))
    if KEYPROXY and not keyproxy_ok():
        notify("GA6 key proxy is not reachable; the watcher will keep retrying. Check tds-ga6-keyproxy.")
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
                notify("Watcher cannot read the chart status" + (" (key proxy down?)" if KEYPROXY and not keyproxy_ok()
                                                                else "") + ". Check watcher.log.")
        time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
