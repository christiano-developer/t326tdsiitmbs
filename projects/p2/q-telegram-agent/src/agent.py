"""TDS Project 2 agent: a Telegram userbot that answers the course bot while the student sleeps.

- Listens (push, real time) to messages from COURSE_BOT, but acts only on tasks addressed to the agent (first line
  starts with "Agent") and follow-ups to its own answers; everything else is logged and left to you.
- For each message: LLM decides -> optional sandbox runs (nsjail via sudo wrapper) -> reply.
- Sends /games every GAMES_POLL_MIN minutes; only re-thinks when the list changed.
- Alerts + remote control in your Telegram "Saved Messages":
    !status  !pause  !resume  !games  !skip <id>  !send <text to course bot>
- Can publish files to ONE GitHub repo through a root-only helper (tds-publish); never sees its key.
- Forwards lines other local jobs append to NOTIFY_DIR/*.log (e.g. the GA6 chart watcher) to Saved Messages only.
"""
import asyncio, collections, hashlib, json, os, re, time, traceback
from datetime import datetime, timezone, timedelta
from pathlib import Path

from telethon import TelegramClient, events

import brain

IST = timezone(timedelta(hours=5, minutes=30))
API_ID = int(os.environ["TG_API_ID"])
API_HASH = os.environ["TG_API_HASH"]
COURSE_BOT = os.environ["COURSE_BOT"].lstrip("@")
SESSION = os.environ.get("TG_SESSION", "/home/agent/tds")
LOG_PATH = os.environ.get("LOG_PATH", "/opt/agent/logs/events.jsonl")
GAMES_POLL_MIN = float(os.environ.get("GAMES_POLL_MIN", "15"))
MAX_STEPS = int(os.environ.get("MAX_STEPS", "8"))
MIN_CONF = float(os.environ.get("AUTO_REPLY_MIN_CONF", "0.5"))
# Act only on tasks addressed to the agent ("Agent test …", "Agent, are you awake? …") and the bot's follow-ups to the
# agent's own answers. Games, scores and anything your own taps trigger are logged and left to you.
AGENT_TASK_RE = re.compile(os.environ.get("AGENT_TASK_PATTERN", r"^\s*agent\b"), re.I)
HOLD_SECONDS = int(os.environ.get("LOW_CONF_HOLD_SECONDS", "120"))
MAX_SENDS_PER_HOUR = int(os.environ.get("MAX_SENDS_PER_HOUR", "40"))
NOTIFY_DIR = Path(os.environ.get("NOTIFY_DIR", "/var/lib/tds-notify"))
NOTIFY_STATE = Path(os.environ.get("NOTIFY_STATE", "/opt/agent/logs/notify-offsets.json"))

client = TelegramClient(SESSION, API_ID, API_HASH)
state = {"paused": False, "skip": set(), "games_hash": None, "games_sent_at": 0.0,
         "sends": [], "started": time.time(), "handled": 0, "last": None}
bot_lock = asyncio.Lock()   # one task at a time, in arrival order
history = collections.deque(maxlen=8)   # recent bot/agent messages, given to the LLM as context
own_answers = collections.deque(maxlen=20)   # (message id, time, task ids) of answers the agent sent


def now_ist():
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def log(obj):
    obj = {"ts": now_ist(), **obj}
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, "a") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    print(json.dumps(obj, ensure_ascii=False)[:500], flush=True)


async def alert(text):
    try:
        await client.send_message("me", f"🤖 {text}"[:4000])
    except Exception as e:
        log({"event": "alert_failed", "error": str(e)})


async def send_to_bot(text, reply_to=None):
    now = time.time()
    state["sends"] = [t for t in state["sends"] if now - t < 3600]
    if len(state["sends"]) >= MAX_SENDS_PER_HOUR:
        await alert(f"Rate cap hit ({MAX_SENDS_PER_HOUR}/h). Not sent: {text[:200]}")
        log({"event": "rate_capped", "text": text})
        return False
    state["sends"].append(now)
    await asyncio.sleep(1.5)   # human-ish pace
    sent = await client.send_message(COURSE_BOT, text, reply_to=reply_to)   # bot wants answers as replies
    own_answers.append((sent.id, time.time(), set(re.findall(r"/\w+\s+([\w-]{6,})", text))))
    history.append(("ME (agent, as the student)", text))
    return True


async def run_sandbox(spec):
    proc = await asyncio.create_subprocess_exec(
        "sudo", "-n", "/usr/local/sbin/tds-jail-run",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await asyncio.wait_for(proc.communicate(json.dumps(spec).encode()), 180)
    try:
        return json.loads(out.decode())
    except Exception:
        return {"ok": False, "error": f"runner failed: {err.decode()[-500:]}"}


async def run_publish(decision):
    """Push files to the one publish repo via the root-only helper (the agent never sees the key)."""
    spec = {k: decision.get(k) for k in ("files", "folder", "message") if decision.get(k) is not None}
    proc = await asyncio.create_subprocess_exec(
        "sudo", "-n", "/usr/local/sbin/tds-publish",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await asyncio.wait_for(proc.communicate(json.dumps(spec).encode()), 260)
    try:
        return json.loads(out.decode())
    except Exception:
        return {"ok": False, "error": f"publisher failed: {err.decode()[-500:]}"}


def valid_reply(text):
    return isinstance(text, str) and 0 < len(text.strip()) and len(text) <= 4000 and text.count("\n") <= 12


async def handle_task(msg_id, text, context=None):
    tid = f"m{msg_id}"
    transcript = [{"role": "task", "text": text, "when": now_ist()}]
    if context:
        transcript.insert(0, {"role": "context", "text": context})
    recent = list(history)[:-1]   # last few messages before this one (for "Incorrect, try again")
    if recent:
        transcript.insert(0, {"role": "context", "text": "RECENT CHAT WITH THE COURSE BOT (oldest first):\n" +
                              "\n---\n".join(f"{who}: {t[:1200]}" for who, t in recent)})
    log({"event": "task", "id": tid, "text": text[:2000]})
    for step in range(MAX_STEPS):
        if state["paused"]:
            log({"event": "paused_skip", "id": tid})
            return
        decision = await brain.decide(transcript, log)
        action = decision.get("action")
        log({"event": "decision", "id": tid, "step": step, "decision": decision})
        transcript.append({"role": "action", "action": {k: v for k, v in decision.items() if k != "_llm"}})

        if action == "ignore":
            return
        if action == "human":
            await alert(f"Needs you [{tid}]: {decision.get('summary')}\n\nTask:\n{text[:1500]}")
            return
        if action == "run":
            result = await run_sandbox(decision.get("spec") or {})
            log({"event": "run_result", "id": tid, "result": result})
            transcript.append({"role": "result", "result": result})
            continue
        if action == "reply":
            reply = (decision.get("text") or "").strip()
            if not valid_reply(reply):
                transcript.append({"role": "result", "result": {"ok": False, "error": "reply must be one non-empty line"}})
                continue
            conf = float(decision.get("confidence", 1))
            if conf < MIN_CONF:
                await alert(f"Low confidence ({conf:.2f}) [{tid}]. Sending in {HOLD_SECONDS}s unless you send "
                            f"`!skip {tid}`:\n{reply}\n\nTask:\n{text[:1000]}")
                await asyncio.sleep(HOLD_SECONDS)
                if tid in state["skip"]:
                    log({"event": "skipped_by_user", "id": tid})
                    return
            if await send_to_bot(reply, reply_to=msg_id):
                state["handled"] += 1
                state["last"] = {"id": tid, "reply": reply, "at": now_ist()}
                log({"event": "sent", "id": tid, "reply": reply, "llm": decision.get("_llm")})
                await alert(f"Answered [{tid}] via {decision.get('_llm')} (conf {conf:.2f}):\n{reply}")
            return
        if action == "publish":
            result = await run_publish(decision)
            log({"event": "publish_result", "id": tid, "result": result})
            if result.get("ok"):
                await alert(f"Published [{tid}] to GitHub: {result.get('folder_url')}")
            transcript.append({"role": "result", "result": result})
            continue
        transcript.append({"role": "result", "result": {"ok": False, "error": f"unknown action {action!r}"}})
    await alert(f"Gave up after {MAX_STEPS} steps [{tid}]:\n{text[:1500]}")


def addressed_to_agent(event, text):
    """A task for the agent (first line starts with "Agent"), or the bot's follow-up to an answer the agent sent."""
    if AGENT_TASK_RE.search(text.strip().split("\n")[0]):
        return True
    reply_to = getattr(event.message, "reply_to_msg_id", None)
    recent = [a for a in own_answers if time.time() - a[1] < 3600]
    if reply_to and any(reply_to == a[0] for a in recent):
        return True
    return any(tid in text for a in recent for tid in a[2])


@client.on(events.NewMessage(incoming=True, from_users=COURSE_BOT))
async def on_bot_message(event):
    text = event.raw_text or ""
    if not text.strip():
        return
    history.append(("COURSE BOT", text))
    games_reply = time.time() - state["games_sent_at"] < 60       # answer to your !games: you asked for it
    if not games_reply and not addressed_to_agent(event, text):
        log({"event": "skipped_not_agent_task", "id": f"m{event.id}", "first_line": text.strip().split("\n")[0][:80]})
        return
    # replies to our periodic /games: only think when the list actually changed
    if games_reply:
        h = hashlib.sha256(text.encode()).hexdigest()
        if h == state["games_hash"]:
            log({"event": "games_unchanged"})
            return
        state["games_hash"] = h
        context = ("This is the bot's reply to the /games command (list of available games/questions). "
                   "If a new question or game can be started or answered now, send the command that "
                   "starts/answers it. If nothing is new or actionable, ignore.")
    else:
        context = None
    async with bot_lock:
        try:
            await handle_task(event.id, text, context)
        except Exception as e:
            log({"event": "error", "error": str(e), "tb": traceback.format_exc()[-2000:]})
            await alert(f"Agent error on m{event.id}: {e}")


@client.on(events.NewMessage(chats="me", outgoing=True, pattern=r"^!"))
async def on_control(event):
    cmd, _, arg = event.raw_text.strip().partition(" ")
    if cmd == "!status":
        up = int((time.time() - state["started"]) / 60)
        await event.reply(f"🤖 up {up} min · paused={state['paused']} · answered={state['handled']} · "
                          f"last={state['last']} · sends/h={len(state['sends'])}")
    elif cmd == "!pause":
        state["paused"] = True; await event.reply("🤖 paused")
    elif cmd == "!resume":
        state["paused"] = False; await event.reply("🤖 resumed")
    elif cmd == "!skip" and arg:
        state["skip"].add(arg.strip()); await event.reply(f"🤖 will skip {arg.strip()}")
    elif cmd == "!send" and arg:
        await client.send_message(COURSE_BOT, arg); history.append(("ME (student, manual)", arg))
        await event.reply("🤖 sent")
    elif cmd == "!games":
        state["games_hash"] = None; state["games_sent_at"] = time.time()
        await client.send_message(COURSE_BOT, "/games"); await event.reply("🤖 asked /games")


async def games_poller():
    await asyncio.sleep(20)
    while True:
        if not state["paused"]:
            try:
                state["games_sent_at"] = time.time()
                await client.send_message(COURSE_BOT, "/games")
                log({"event": "games_poll"})
            except Exception as e:
                log({"event": "games_poll_error", "error": str(e)})
        await asyncio.sleep(GAMES_POLL_MIN * 60)


async def notify_forwarder():
    """Send new lines from NOTIFY_DIR/*.log to Saved Messages ("me"), never to the course bot."""
    try:
        offsets = json.loads(NOTIFY_STATE.read_text())
    except Exception:
        offsets = {}
    while True:
        try:
            for p in sorted(NOTIFY_DIR.glob("*.log")):
                size = p.stat().st_size
                off = offsets.get(p.name, 0)
                if size < off:          # file was truncated or replaced
                    off = 0
                if size == off:
                    continue
                with open(p, "rb") as f:
                    f.seek(off)
                    data = f.read(min(size - off, 64_000))
                end = data.rfind(b"\n") + 1     # only whole lines
                if not end:
                    continue
                for line in data[:end].decode(errors="replace").splitlines()[-10:]:
                    if line.strip():
                        await client.send_message("me", f"📈 {p.stem}: {line.strip()}"[:4000])
                        log({"event": "notify_forwarded", "source": p.stem, "text": line.strip()[:300]})
                offsets[p.name] = off + end
                NOTIFY_STATE.write_text(json.dumps(offsets))
        except Exception as e:
            log({"event": "notify_forward_error", "error": str(e)})
        await asyncio.sleep(10)


async def main():
    await client.connect()
    if not await client.is_user_authorized():   # session is created once by login.py
        raise SystemExit("Telegram session not authorized: run sudo /opt/agent/setup.sh")
    me = await client.get_me()
    log({"event": "started", "user": me.username or me.id, "bot": COURSE_BOT})
    await alert(f"Agent started at {now_ist()}. Watching @{COURSE_BOT}. Send !status here anytime.")
    if GAMES_POLL_MIN > 0:
        asyncio.create_task(games_poller())
    if NOTIFY_DIR.is_dir():
        asyncio.create_task(notify_forwarder())
    await client.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
