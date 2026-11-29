# Approaches: q-maze-roe

What we did, how, what went wrong, and what to do better. Times are minutes from entering the maze
(entry ≈ 1:02:44 PM IST, end 1:47:44 PM; 3 minutes were lost to meeting traps, so 42 minutes were playable).

## 1. Set-up before the exam

1. **Read the exam page and scanned it for hidden instructions to agents** (hidden elements, HTML comments, meta,
   `aria-*`/`title`/`data-*` attributes). Nothing was aimed at an LLM. Re-read it at 12:48 because the content
   changed that morning: the entry window shrank to 1:00–1:15 PM, the maze went from 150 to 250 marks, and the four
   games became 15 marks each and closed at 1:45 PM, which meant they overlapped the maze.
2. **Division of labour.** One agent drives the maze in Chrome; the user plays the four webcam/microphone games in a
   second window and handles anything that needs a person (Google step-up, GitHub commits). Two agents on one maze
   would fight over position and cooldowns, so the "multi-agent" part ran inside the page as watchers instead.
3. **Bootstrap v3** = practice bootstrap v2 + an in-page watcher layer (`src/maze_bootstrap_v3.js`):
   alerts queue (new server text, chat, clock at 10/5/2 min; instruction-like chat marked `SUSPICIOUS` and never
   acted on), `mz.autopilot()` (explore → open → grind → park), `mz.unseen` (tasks with no solver, parked so the
   walker moves on), cooldown re-queue, `NEEDS-YOU` detection, `mz.digest()` as one cheap poll, and a localStorage
   snapshot every 15 s. Tested only against a mock maze before the exam.
4. Checked what else could reach the maze: the cloud sandbox and the desktop app's Linux sandbox both got no answer
   from the maze host. Only the browser can play; agents could only receive task text.

## 2. Timeline

| min | What happened |
|---|---|
| 0 | Clicked *Open the maze*; a duplicate maze tab opened and was closed. **Recorder hooked onto `WebSocket.prototype.onmessage` before clicking Enter**, so every message from the first one was captured. |
| 0–3 | Injected v3, started autopilot. It went idle at once: the explorer treated the closed **co-op door** (tile 5, a 4-person team door) as walkable and `travel` kept failing with "You do not know a way there yet". Fixed in the page: closed non-key doors are not walkable, frontier targets that fail go into `mz.bad`. |
| 3–5 | Exploring. First task seen was a group jigsaw (needs 4 people), then the deployment desk (needs GitHub Pages; GitHub repo creation from the session was refused, so it was parked until the user could do it). |
| 3.5, 4.4 | Traps: a meeting (−1 min) and a revolving door (teleport). |
| 5.7 | **API desk** found. Ticket taken on the spot, stream lab opened in a new tab through a localStorage hand-off (pop-ups are blocked), handler pasted, 77/77 samples right, deployed, started. |
| 6.8–7.4 | **Forensics desk**, 5 levels in 36 s, every answer right, all from the recorder (route, signs, look-arounds, hidden CO₂, announcements by time, elapsed seconds). Levels 4–5 were already past mastery. |
| 7–9 | API desk tab was in the background: Chrome throttled its timers → 10 missed replies. Asked the user to drag it into its own visible window; misses stopped. |
| 9.6 | Locksmith (0 marks, archive key). |
| 10–13 | Puzzle table (solo jigsaw) opened in a new tab; the user solved it by hand in 65 s while the agent was still measuring piece edges. |
| 13.6 | Puzzle L1 code handed in with `cmd({t:"token"})` from anywhere (+2). |
| 14.9–15.9 | **Food stall** L1–L4 through the JSON API: 84 %, 72 %, 88 %, 60 % (L4 has a 390-minute kitchen cap; first plan 47 %, a capacity-aware greedy plan 58 %). |
| 15–18 | API desk: rules for bundles (`mug-02` every 3rd free) and late orders (`placed_seq`) had arrived unhandled. Rewrote the handler with **versioned rules** (each notice stored with its `effective_from`). |
| 18.5 | **Observatory**: captured everything at the console (pressure in the display, 30 readings from the base64 `stream`, crew code from `skin`, calibration from `trace`, the `x-console-trace` header from `/maze/api/w/<world>/console`). |
| 18.8 | Answered *Debrief: calibration* (+2), then a scripted walk to look for the other desks **stepped onto the lift tile** and left the debrief room. Four desks (trace, pressure, peak, crew) were lost, about 8 marks, with all their answers already in hand. |
| 19.6 | Puzzle L2 handed in (+3). |
| 20.5–20.9 | Food stall L5–L7 (1.93, 0.91, 0.42): past mastery, about 10 % pay. |
| 21–24 | API desk: `correction` and `reconcile` message types had arrived; added them (code version 7). The stream ended at 15.56 / 24. Waited for Vercel team access. |
| 24.3–27 | **API service desk**: Vercel serverless function, redeployed for each level, 6 of 6 in under 3 minutes (+27). |
| 27–30 | Probed the deploy desk with a Vercel static site: rejected (`bad_url`, it must be a GitHub Pages address). The user created the repo and Pages. |
| 30.5–41 | **Deployment desk** L1–L4 (+21) and a partial L5 (+1.42). The agent computed each file, the user committed it in the GitHub web UI, the agent polled Pages and called verify. Each round trip took 2–4 minutes. |
| 42 | Time over. Total 106.17. |

## 3. What worked

- **Recorder from the first message.** Hooking the `WebSocket` prototype before Enter meant forensics had complete
  evidence. Forensics went 15/15 right in 36 seconds.
- **Lab JSON APIs instead of lab pages.** Food stall, service desk and deploy desk were all driven by
  `mz.lab(spot, "task" | "check" | "verify" | "submit")`; no fragile buttons, no confirm dialogs.
- **Tickets from anywhere.** After standing on a spot once (`cmd({t:"link"})`), the lab API and `cmd({t:"token"})`
  hand-ins worked from any square.
- **Serverless redeploys for the service desk.** One function file grown level by level; each deploy was live in
  about 10 seconds. Validation (L3), API key (L4), idempotent order store in module memory (L5) and the coupon change
  (L6) all passed on the first verify.
- **Human + agent split for web-UI steps.** The user did GitHub commits and the jigsaw; the agent computed contents
  and verified. That is how 26 deploy/jigsaw marks came in despite no repo push access.

## 4. What went wrong, and why

| # | Problem | Cost | Root cause |
|---|---|---|---|
| 1 | **Bug bounty never attempted** (9 desks, mastery 18, median of those who tried 20.6) | ~18–20 | Autopilot never surfaced it in `unseen` or alerts, and nobody checked the task list against the known catalogue. The practice notes said "advanced labs first"; the run did not enforce it. |
| 2 | **API desk 15.56 / 24** | ~8 | Wave 2 (67 %): background-tab throttling. Wave 6 (35 %): bundle and `placed_seq` rules arrived while the agent was busy on the food stall and observatory. Wave 8 (48 %): `correction` and `reconcile` types, same reason. Notices were polled, not pushed. |
| 3 | **Observatory debrief: 1 of 5 desks** | ~8 | A scripted multi-point walk inside the one-way debrief room crossed the lift tile (`Lift to the Atrium`). The walker did not avoid `exit`-type spots. Answers were ready; only the walk was wrong. |
| 4 | **Work past mastery** | ~0 marks, ~5 min | Food stall L5–L7 (15.48 marks of unpaid work), forensics L4–L5, service desk L5–L6. The spot payload shows `mastery` and `family_marks`; the agent did not stop on them. |
| 5 | Lost the first ~5 minutes | 0 marks until 5:45 | Explorer bug on co-op doors; v3 had only been tested against a mock. |
| 6 | **Deploy desk slow** (10 minutes for 5 levels) | L5 only partial | No push access from the session; every level needed the user to commit in the web UI and Pages to rebuild. The last commit edited `report.json` instead of `maze/data.json`, and time ran out. |
| 7 | Group jigsaw never joined | 0 of 15 | Needs 3–4 players; nobody queued early. |
| 8 | No gifts or lost-and-found | 0 extra minutes | Google step-up needs the person; the user was in the games. |
| 9 | Air Guitar 44 % | ~8 of 15 | First port ignored `AudioContext.outputLatency` (strikes early → 0 points). The fixed version hit 88/88, but an older scheduler was still installed and doubled every press (103 strikes with no note, streak 9). A third run was blocked by a capture guard that also blocked the good scheduler. Games closed at 1:45. |
| 10 | Agent's own process | – | Several long `sleep`-and-poll calls were interrupted by the user; long blocking calls hide new user messages. |

## 5. What to do better, and how

1. **Task checklist at minute 1.** After the 90 s sweep, compare `mz.seen()` labels with the catalogue
   (API desk, bug bounty, food stall, service desk, deploy desk, incident desk, forensics, observatory, puzzle,
   group jigsaw) and print what has not been opened. Start labs in value order: API desk → bug bounty → service desk →
   deploy desk → food stall.
2. **Stop at mastery automatically.** In `grind` and the lab loops: `if (s.family_marks >= s.mastery) skip`.
   Food stall alone would have freed about 5 minutes for bug bounty.
3. **API desk watcher in its own tab.** Poll the notice list every 5 s inside the stream page and raise an alert on
   any notice not matched by the handler's parsers. Keep the tab in its own visible window from the start.
   The versioned-rule handler (`src/api_desk_handler_v3.js`) already covers everything seen in three runs.
4. **Walker must avoid `exit` / lift / door-closing spots** unless the target is that spot, and the observatory flow
   should be one function: capture → walk to each debrief desk by exact coordinates → answer → only then leave.
5. **Pre-create the deploy targets before the exam:** a public GitHub Pages repo with push access for the session
   (Claude GitHub app installed on it), and the Vercel team authorised. That turns the deploy desk into the same
   2-minute loop as the service desk.
6. **Test the bootstrap on the practice maze the same morning,** not only on a mock. The co-op door bug would have
   shown in seconds.
7. **Queue for the group jigsaw early** (it pays 15 at the median) and let the user do one Google step-up at the
   start so gifts (extra time) can be collected inside the step-up window.
8. **Fun-game drivers: one scheduler, keyed on the game's own clock.** Read `AudioContext.currentTime` minus
   `outputLatency`, install once, and refuse to install twice (`src/air_guitar_keys.js`).
9. **Agent hygiene:** short polls (≤ 20 s) so the user can interject; never multi-hop walks inside one-way rooms.
