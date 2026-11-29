// ROE maze bootstrap v3 = v2 bootstrap + v3 watchers + live fixes from the ROE (29 Nov 2026).
// Order: paste early_recorder.js on the 'Choose a maze' screen, click Enter, then paste this whole file.

// ROE Maze bootstrap v2: paste into DevTools console the moment you enter a maze. Safe to paste twice.
// window.mz gives: WebSocket recorder, timeline, room-aware explorer (avoids traps and the observatory),
// auto look-around, answer() with client_ok hash, solver registry, grind(), lab API client.
{
  const { S, cmd } = window.maze;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const fmt = (t) => new Date(t).toLocaleTimeString("en-GB", { timeZone: "Asia/Kolkata" });
  const sha = async (t) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)))].map((b) => b.toString(16).padStart(2, "0")).join("");
  const mz = (window.mz = window.mz || {});
  mz.ws = mz.ws || []; mz.rooms = mz.rooms || []; mz.looks = mz.looks || {}; mz.tasks = mz.tasks || {}; mz.skip = mz.skip || new Set();
  mz.obsDone = mz.obsDone || false;

  // 1) Recorder (re-hooks after reconnects)
  const hook = () => { const ws = S.ws; if (ws && !ws.__rec) { const o = ws.onmessage; ws.onmessage = (e) => { try { mz.ws.push([Date.now(), e.data]); } catch {} return o.call(ws, e); }; ws.__rec = true; } };
  hook(); clearInterval(mz._hookT); mz._hookT = setInterval(hook, 500);

  // 2) Timeline from recorded messages: room entries (sign + hidden sensor), texts/announcements, look-arounds
  mz.build = () => {
    const tl = [];
    for (const [t, d] of mz.ws) {
      let m; try { m = JSON.parse(d); } catch { continue; }
      for (const x of m.t === "batch" ? m.m : [m]) {
        if (x.t === "region" && x.region) tl.push({ t, time: fmt(t), kind: "enter", room: x.region.name, type: x.region.type, sign: x.sign, sensor: x.sensor, text: x.text });
        else if (x.t === "text") tl.push({ t, time: fmt(t), kind: "text", text: x.text });
        else if (x.t === "ok" && x.r?.room && x.r?.text) tl.push({ t, time: fmt(t), kind: "look", room: x.r.room, text: x.r.text });
      }
    }
    return (mz.tl = tl);
  };
  mz.enteredBy = (hhmmss) => { const cut = new Date(`${new Date().toISOString().slice(0, 10)}T${hhmmss}+05:30`).getTime(); return mz.build().filter((e) => e.kind === "enter" && e.t <= cut); };
  mz.grep = (re) => mz.ws.filter(([, d]) => re.test(d)).map(([t, d]) => [fmt(t), d.slice(0, 400)]);

  // 3) Room tracker + automatic look-around
  const regionAt = (x, y) => [...S.regions.values()].find((r) => x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h);
  mz.regionAt = regionAt;
  let lastRoom = null; clearInterval(mz._roomT);
  mz._roomT = setInterval(async () => {
    const name = regionAt(S.me.x, S.me.y)?.name ?? null;
    if (name && name !== lastRoom) { mz.rooms.push([Date.now(), name]); if (!(name in mz.looks)) { mz.looks[name] = ""; try { mz.looks[name] = (await cmd({ t: "inspect" })).text; } catch (e) { mz.looks[name] = "ERR " + e.message; } } }
    if (name) lastRoom = name;
  }, 250);

  // 4) Walking. Tile codes: 0 unknown, 1 floor, 2 wall, 3 door, 4 key door, 5 coop square, 6 pad.
  const trapAt = (x, y) => { const o = S.objs.get(`${x},${y}`); return o && o.type === "trap"; };
  const blockedRoom = (x, y) => { const r = regionAt(x, y); return !mz.obsDone && r && /Observatory/.test(r.name) && r.type !== "observatory-console"; };
  const walkable = (i, x, y) => {
    if (trapAt(x, y) || blockedRoom(x, y)) return false;
    const c = S.map[i];
    if (c === 1 || c === 5 || c === 6) return true;
    if (c === 3 || c === 4) { const d = S.doors.get(`${x},${y}`); return !d || d.open || d.kind !== "key" || mz.opened?.has(d.id) || !!S.inventory?.[`key:${d.id}`]; }
    return false;
  };
  const bfs = (goal) => { const { W, H } = S, st = S.me.y * W + S.me.x, seen = new Uint8Array(W * H), q = [st]; seen[st] = 1;
    while (q.length) { const i = q.shift(), x = i % W, y = (i / W) | 0; if (i !== st && goal(x, y)) return [x, y];
      for (const [a, b] of [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]]) { if (a < 0 || b < 0 || a >= W || b >= H) continue; const j = b * W + a; if (!seen[j] && walkable(j, a, b)) { seen[j] = 1; q.push(j); } } }
    return null; };
  const unknown = (a, b) => a >= 0 && b >= 0 && a < S.W && b < S.H && S.map[b * S.W + a] === 0;
  const isEdge = (x, y) => unknown(x + 1, y) || unknown(x - 1, y) || unknown(x, y + 1) || unknown(x, y - 1);
  mz.opened = mz.opened || new Set();
  mz.walkTo = async (x, y) => { await cmd({ t: "travel", x, y }); await sleep(250); for (let w = 0; S.moving && w < 300; w++) await sleep(120); };
  mz.pending = () => [...S.objs.values()].filter((o) => o.type === "challenge" && o.status !== "solved" && !mz.skip.has(o.id));
  mz.explore = async (budgetMs = 60000) => { const t0 = Date.now();
    while (Date.now() - t0 < budgetMs) { if (mz.pending().length) return mz.pending(); const v = new Set(mz.rooms.map((r) => r[1]));
      const f = bfs((x, y) => { const r = regionAt(x, y); return r && !v.has(r.name); }) || bfs(isEdge); if (!f) return [];
      try { await mz.walkTo(...f); } catch { await sleep(400); } }
    return mz.pending(); };
  // Head toward a square through unexplored space (e.g. a locked door you now have the key for)
  mz.toward = async (tx, ty, budget = 60000) => { const t0 = Date.now();
    while (Date.now() - t0 < budget) { if (Math.abs(S.me.x - tx) + Math.abs(S.me.y - ty) <= 1) return "arrived";
      let best = null, bd = 1e9; bfs((x, y) => { const d = Math.abs(x - tx) + Math.abs(y - ty); if ((isEdge(x, y) || d <= 1) && d < bd) { bd = d; best = [x, y]; } return false; });
      if (!best) return "stuck"; try { await mz.walkTo(...best); } catch { await sleep(400); } }
    return "budget"; };

  // 5) Tasks
  mz.here = async () => (await cmd({ t: "examine" })).spot;
  mz.open = async (o) => { await mz.walkTo(o.x, o.y); const s = await mz.here(); mz.tasks[s.id] = { ...s, x: o.x, y: o.y }; return s; };
  mz.canon = (a, type, cs) => { const v = String(a).trim(); if (type === "number") return String(Number(v.replace(/,/g, ""))); return cs ? v : v.toLowerCase(); };
  // "client" tasks need client_ok = sha256(salt + canon(answer)) === sha256, as the page computes it
  mz.answer = async (spot, value) => { const s = await mz.here(); const extra = {};
    if (s.kind === "client" && s.client_check) { const c = s.client_check; extra.client_ok = (await sha(c.salt + mz.canon(value, c.type, c.case_sensitive))) === c.sha256; }
    return cmd({ t: "answer", spot, answer: String(value), ...extra }); };
  mz.seen = () => [...S.objs.values()].map((o) => `${o.type}:${o.label}@${o.x},${o.y} ${o.status ?? ""} ${o.id ?? ""}`);
  mz.left = () => Math.round((S.clock.ends_at - Date.now()) / 1000);

  // 6) Solver registry: add patterns as you meet new task kinds. Return null if unknown.
  const isP = (n) => { if (n < 2) return false; for (let i = 2; i * i <= n; i++) if (n % i === 0) return false; return true; };
  const csv = (p) => { const m = p.match(/as CSV:\n([\s\S]+?)\n(What|Which|How)/); if (!m) return null; const [h, ...L] = m[1].trim().split("\n"); const k = h.split(","); return L.map((l) => Object.fromEntries(l.split(",").map((v, i) => [k[i], isNaN(v) ? v : +v]))); };
  mz.solvers = mz.solvers || [];
  mz.solvers.push(
    [/first (\d+) characters of the SHA-256 hash \(in hex\) of this exact text: (.+)$/, async (m) => (await sha(m[2])).slice(0, +m[1])],
    [/How many of these numbers are prime: ([\d, ]+)\?/, (m) => m[1].split(",").map(Number).filter(isP).length],
    [/invoice amounts: ([\d, .]+)\. What is the median/, (m) => { const a = m[1].split(",").map(Number).sort((x, y) => x - y), n = a.length; return n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2; }],
    [/Multiply each of these numbers by (\d+), then add the results: ([\d, ]+)\./, (m) => m[2].split(",").map(Number).reduce((a, x) => a + x * +m[1], 0)],
    [/cost ₹([\d, ]+)\. You pay ₹(\d+)/, (m) => +m[2] - m[1].split(",").reduce((a, x) => a + +x, 0)],
    [/base64: ([A-Za-z0-9+/=]+)/i, (m) => atob(m[1])],
    [/0x([0-9a-f]{8}).*IPv4 address in hex/i, (m) => m[1].match(/../g).map((b) => parseInt(b, 16)).join(".")],
    [/total revenue \(qty × price\) for (\w+)\?/, (m, p) => csv(p).filter((r) => r.region === m[1]).reduce((a, r) => a + r.qty * r.price, 0)],
    [/total response time \(ms\) of the requests with status ([^?]+)\?/, (m, p) => { const codes = m[1].match(/\d{3}/g); return [...p.matchAll(/^(\/\S*) (\d{3}) (\d+)$/gm)].filter((l) => codes.includes(l[2])).reduce((a, l) => a + +l[3], 0); }],
  );
  mz.solve = async (s) => { const p = s.prompt || ""; for (const [re, fn] of mz.solvers) { const m = p.match(re); if (m) return await fn(m, p); } return null; };
  // Answer level after level at the spot you stand on; waits through short cooldowns; stops on unknown prompts
  mz.grind = async (id, budget = 40000, maxWait = 20000) => { const out = []; const t0 = Date.now();
    for (let k = 0; k < 8 && Date.now() - t0 < budget; k++) { let s = await mz.here(); if (s.id !== id) { out.push("not here"); break; }
      const cd = s.cooldown_until - Date.now(); if (cd > maxWait) { out.push(`cooldown ${Math.round(cd / 1000)}`); break; } if (cd > 0) { await sleep(cd + 300); s = await mz.here(); }
      const ans = await mz.solve(s); if (ans === null) { out.push(`NEW L${s.level} (${s.marks}): ${s.prompt}`); break; }
      const r = await mz.answer(id, ans).catch((e) => ({ message: "ERR " + e.message })); out.push(`L${s.level}->${ans}: ${r.message.slice(0, 80)}`);
      if (!/Correct/.test(r.message) || /full marks/.test(r.message)) break; }
    return out; };

  // 7) Lab API (bug bounty, forecast, stream...). Stand at the spot once to get the ticket; then call from anywhere.
  mz.tickets = mz.tickets || {};
  mz.labOpen = async (spot) => { const L = await cmd({ t: "link", spot }); mz.tickets[spot] = L; return L; };
  mz.lab = async (spot, path, body = {}) => { const L = mz.tickets[spot] || (await mz.labOpen(spot)); const lab = L.url.match(/lab\/([\w-]+)/)?.[1];
    const r = await fetch(`/maze/api/lab/${lab}/${path}`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + L.ticket }, body: JSON.stringify(body) });
    return { status: r.status, ...(await r.json().catch(() => ({}))) }; };
  // External / exam tasks: open the link in another tab of the same origin via localStorage, hand the code back with token
  mz.handIn = (spot, code) => cmd({ t: "token", spot, token: code });

  console.log("mz v2 ready: explore(), open(o), grind(id), answer(id,v), build(), looks, lab(spot,path,body), toward(x,y)");
}

// OBSERVATORY: stand ON the console spot (type "observe") for 30+ s before going further. While there:
//   - readings: S.here / recorded 'here' message (stream decoded by the client), watch #console-live
//   - calibration: browser console line "[observatory] ..."
//   - trace: response header of GET /maze/api/w/<world>/console (fetch it yourself and print headers)
//   - crew code: #console-panel data-crew attribute / hidden span / HTML comment
// Then set mz.obsDone = true so the explorer may enter the Debrief Room (the door closes behind you).

// ROE maze watchers v3: add-on that runs AFTER maze_bootstrap v2 (in-page, so no LLM latency).
// Adds: alerts queue (new server text / chat / clock), autopilot loop (explore -> open -> grind -> park),
// unseen-task queue (mz.unseen), cooldown re-queue, needs-you detection, digest() for cheap polling, snapshots.
{
  const { S, cmd } = window.maze;
  const mz = window.mz;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const hhmm = () => new Date().toLocaleTimeString("en-GB", { timeZone: "Asia/Kolkata" });
  mz.alerts = mz.alerts || []; mz.unseen = mz.unseen || []; mz.cool = mz.cool || {}; mz.count = mz.count || {};
  mz.seenText = mz.seenText || new Set(); mz.auto = false; mz.pause = false; mz.clockFlags = mz.clockFlags || {};
  const alert = (kind, text) => mz.alerts.push({ n: mz.alerts.length + 1, at: hhmm(), kind, text: String(text).slice(0, 500) });
  mz.alert = alert;

  // Watcher 1: server text + chat. Anything that talks to the player in an instruction-like way is flagged, never acted on.
  const SUS = /ignore (all|any|previous|the above)|system prompt|you must|api key|password|secret|token|as an? (ai|assistant|llm|agent)|paste|run this|send (it|this|your)/i;
  let cursor = 0; // include messages captured by the early recorder
  clearInterval(mz._watchT);
  mz._watchT = setInterval(() => {
    for (; cursor < mz.ws.length; cursor++) {
      let m; try { m = JSON.parse(mz.ws[cursor][1]); } catch { continue; }
      for (const x of m.t === "batch" ? m.m : [m]) {
        if (x.t === "text" && x.text) { const k = x.text.slice(0, 200); if (!mz.seenText.has(k)) { mz.seenText.add(k); alert(SUS.test(x.text) ? "SUSPICIOUS-text" : "text", x.text); } }
        else if (x.t === "chat") { const k = JSON.stringify(x).slice(0, 200); if (!mz.seenText.has(k)) { mz.seenText.add(k); alert(SUS.test(k) ? "SUSPICIOUS-chat" : "chat", JSON.stringify(x)); } }
        else if (x.t === "board" && SUS.test(JSON.stringify(x))) alert("SUSPICIOUS-board", JSON.stringify(x));
      }
    }
    // Clock watcher: one alert per threshold
    let left; try { left = mz.left(); } catch { return; }
    for (const [sec, msg] of [[600, "10 min left"], [300, "5 min left: wrap up labs and API desk"], [120, "2 min left: stop; user does Get my result > Check > Save"]]) if (left <= sec && left > 0 && !mz.clockFlags[sec]) { mz.clockFlags[sec] = 1; alert("CLOCK", msg); }
  }, 400);

  // Watcher 2: snapshot to localStorage so a page reload does not lose the evidence
  clearInterval(mz._snapT);
  mz._snapT = setInterval(() => { try { localStorage.setItem("mz_snap", JSON.stringify({ at: Date.now(), tl: mz.build().slice(-300), looks: mz.looks, rooms: mz.rooms.slice(-80), unseen: mz.unseen, alerts: mz.alerts.slice(-100) }).slice(0, 900000)); } catch {} }, 15000);

  // Needs-you detection (Google step-up, groups, camera/mic)
  const NEEDS_YOU = /google|confirm (that )?it(?:'s| is) you|sign in again|step-?up|webcam|microphone|camera|other (student|player)s?|teammate|group/i;

  // Unseen-task handling: park it, keep moving. mz.addSolver(re, fn) un-parks tasks it can now answer.
  mz.addSolver = (re, fn) => { mz.solvers.unshift([re, fn]); const left = []; for (const u of mz.unseen) { if (re.test(u.prompt || "")) { mz.skip.delete(u.id); delete mz.cool[u.id]; mz.count[u.id] = 0; } else left.push(u); } mz.unseen = left; };

  mz.autopilot = async (opts = {}) => {
    if (mz.auto) return "already running";
    mz.auto = true; mz.pause = false;
    try {
      while (mz.auto) {
        if (mz.pause) { await sleep(400); continue; }
        for (const [id, until] of Object.entries(mz.cool)) if (Date.now() > until) { mz.skip.delete(id); delete mz.cool[id]; }
        let p = mz.pending();
        if (!p.length) p = await mz.explore(opts.exploreMs || 20000);
        if (!p.length) { if (!mz.idleFlag) { mz.idleFlag = 1; alert("IDLE", "nothing pending and nothing left to explore (or only parked tasks)"); } await sleep(2000); continue; }
        mz.idleFlag = 0;
        p.sort((a, b) => Math.abs(a.x - S.me.x) + Math.abs(a.y - S.me.y) - (Math.abs(b.x - S.me.x) + Math.abs(b.y - S.me.y)));
        const o = p[0]; mz.count[o.id] = (mz.count[o.id] || 0) + 1;
        let s; try { s = await mz.open(o); } catch (e) { mz.skip.add(o.id); alert("OPEN-FAIL", `${o.label}@${o.x},${o.y}: ${e.message}`); continue; }
        if (NEEDS_YOU.test(`${s.kind} ${s.title || ""} ${s.prompt || ""}`)) { mz.skip.add(o.id); alert("NEEDS-YOU", `${o.label}@${o.x},${o.y} kind=${s.kind}: ${(s.prompt || "").slice(0, 200)}`); continue; }
        if (mz.count[o.id] > 6) { mz.skip.add(o.id); alert("SKIP", `${o.label}: 6 rounds done, moving on`); continue; }
        const out = await mz.grind(o.id, 40000, 20000); const last = out[out.length - 1] || "";
        mz.log.push([hhmm(), o.label, out.join(" | ").slice(0, 300)]);
        if (/^NEW/.test(last)) { const s2 = await mz.here().catch(() => s); mz.skip.add(o.id); mz.unseen.push({ id: o.id, label: o.label, kind: s2.kind, level: s2.level, marks: s2.marks, tries: s2.tries_left, client: !!s2.client_check, x: o.x, y: o.y, prompt: s2.prompt || "", keys: Object.keys(s2).join(",") }); alert("UNSEEN", `${o.label} L${s2.level} kind=${s2.kind}: ${(s2.prompt || "").slice(0, 120)}`); }
        else if (/^cooldown (\d+)/.test(last)) { mz.cool[o.id] = Date.now() + 1000 * +last.match(/\d+/)[0]; mz.skip.add(o.id); }
        else if (/wrong|ERR|Not quite|Too many/i.test(last)) { mz.skip.add(o.id); alert("WRONG", `${o.label}: ${last}`); }
        else if (/full marks|not here/.test(last)) mz.skip.add(o.id);
      }
    } finally { mz.auto = false; }
    return "stopped";
  };
  mz.stop = () => { mz.auto = false; };

  // One cheap call for me to poll: status plus alerts since last digest
  let dc = 0;
  mz.digest = () => { const a = mz.alerts.slice(dc); dc = mz.alerts.length;
    const me = Object.fromEntries(Object.entries(S.me || {}).filter(([k, v]) => typeof v !== "object" && !["x", "y"].includes(k)));
    return JSON.stringify({ left: mz.left(), room: mz.regionAt(S.me.x, S.me.y)?.name, pos: [S.me.x, S.me.y], pending: mz.pending().length, unseen: mz.unseen.map((u) => `${u.id}:${u.label}`), cooling: Object.keys(mz.cool).length, auto: mz.auto, pause: mz.pause, me, alerts: a }); };
  mz.log = mz.log || [];
  console.log("mz v3 watchers ready: autopilot(), stop(), pause=true/false, digest(), unseen, addSolver(re, fn)");
}

// ---- v3 fixes applied live during the ROE (29 Nov 2026) ----
// 1) Closed non-key doors (e.g. the 4-person co-op "Annex" door, tile 5) are NOT walkable;
//    frontier squares that `travel` refuses go into mz.bad so the explorer never retries them.
// 2) Exit/lift spots are never chosen as walk targets (a lift ended the observatory debrief early).
// 3) mz.open() takes the lab ticket automatically for external tasks while you stand on them.
{
  const { S, cmd } = window.maze; const mz = window.mz;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  mz.bad = mz.bad || new Set();
  const doorAt = (x, y) => S.doors.get(`${x},${y}`);
  const isExit = (x, y) => { const o = S.objs.get(`${x},${y}`); return o && (o.type === "exit" || /lift/i.test(o.label || "")); };
  const walk = (x, y) => {
    const o = S.objs.get(`${x},${y}`); if (o && o.type === "trap") return false;
    if (isExit(x, y)) return false;
    const r = mz.regionAt(x, y); if (!mz.obsDone && r && /Observatory|Debrief/.test(r.name) && r.type !== "observatory-console") return false;
    const c = S.map[y * S.W + x], d = doorAt(x, y);
    if (d && !d.open && d.kind !== "key") return false;
    if (d && d.kind === "key" && !d.open && !S.inventory?.[`key:${d.id}`]) return false;
    return c === 1 || c === 3 || c === 4 || c === 6 || (c === 5 && !d);
  };
  mz.bfs = (goal) => { const { W, H } = S, st = S.me.y * W + S.me.x, seen = new Uint8Array(W * H), q = [st]; seen[st] = 1; let h = 0;
    while (h < q.length) { const i = q[h++], x = i % W, y = (i / W) | 0; if (i !== st && !mz.bad.has(i) && goal(x, y)) return [x, y];
      for (const [a, b] of [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]]) { if (a < 0 || b < 0 || a >= W || b >= H) continue; const j = b * W + a; if (!seen[j] && walk(a, b)) { seen[j] = 1; q.push(j); } } }
    return null; };
  const unk = (a, b) => a >= 0 && b >= 0 && a < S.W && b < S.H && S.map[b * S.W + a] === 0;
  const edge = (x, y) => !doorAt(x, y) && (unk(x + 1, y) || unk(x - 1, y) || unk(x, y + 1) || unk(x, y - 1));
  mz.explore = async (budgetMs = 60000) => { const t0 = Date.now();
    while (Date.now() - t0 < budgetMs) { if (mz.pending().length) return mz.pending(); const v = new Set(mz.rooms.map((r) => r[1]));
      const f = mz.bfs((x, y) => { const r = mz.regionAt(x, y); return r && !v.has(r.name) && !doorAt(x, y); }) || mz.bfs(edge); if (!f) return [];
      try { await mz.walkTo(...f); } catch { mz.bad.add(f[1] * S.W + f[0]); await sleep(150); } }
    return mz.pending(); };
  // Walk until actually standing on (x, y); travel can return before arrival on long routes
  mz.goto = async (x, y, tries = 4) => { for (let k = 0; k < tries && (S.me.x !== x || S.me.y !== y); k++) { try { await mz.walkTo(x, y); } catch { await sleep(300); } } return S.me.x === x && S.me.y === y; };
  const o0 = mz._open0 || mz.open; mz._open0 = o0;
  mz.open = async (o) => { const s = await o0(o);
    if (s && /external|lab|stream/.test(s.kind) && !mz.tickets[s.id]) { try { await mz.labOpen(s.id); mz.alert("TICKET", s.id); } catch (e) { mz.alert("TICKET-FAIL", `${s.id}: ${e.message}`); } }
    return s; };
  // Stop at mastery: skip a task whose family already earned its mastery (past it, a level pays ~10 %)
  mz.mastered = (s) => s && s.mastery && s.family_marks >= s.mastery;
  console.log("mz v3 fixes ready: goto(x,y), mastered(spot), bad set, exit-aware walker");
}
