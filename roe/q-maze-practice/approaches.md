# Approaches — q-maze-practice

## Problem in one line

Score as many marks as possible in 45 minutes in a fog-of-war office maze full of small tasks, then hand a
signed result receipt to the exam page.

## Grader (from quiz JS)

- Exam side (`exam-tds-2026-09-roe-practice.js`): the question card gets a launch link from `./questionData`,
  the result from `POST <maze>/maze/api/recover {launch_token}` → `best.receipt`, and **Check** posts the receipt
  to `/backendVerify`. The receipt is a server-signed JWT (`purpose: maze-receipt`, `sub` = email, world, per-task
  `[id, kind, status, marks, …]`, `total`, a hash-chained action log). It cannot be edited; the marks are whatever
  the maze server recorded.
- Maze side (`/maze/maze.js`): a thin client. All state lives on the server; the client talks over a WebSocket
  `wss://…/maze/api/w/<world>/ws` and exposes the same command API agents use as `window.maze = { S, cmd }`
  (comment: "exposed for browser checks and power users").
- Scoring rules (from the in-game help + responses): each level of a task pays a little less; each kind of task
  caps at about **3× its first-level marks** ("mastery"); past mastery a level pays 10%. Next levels open after
  a cooldown (15 → 30 → 45 → 60 → 75 s). Most tasks allow 3 tries.

## ⚠️ Distractors and hidden text

| Item | Type | Reality |
|------|------|---------|
| "Sign in with Google again … a person, not a program, is acting" | Genuine (scoped) | Only gifts, trades, bets and team doors need the step-up. Walking, reading and answering tasks do not. |
| "Each student gets different numbers, so you cannot copy answers" | Genuine | Numbers are per student; methods transfer. |
| Hidden CO₂ reading per room | Hidden data | Sent only over the WebSocket in `region` messages (`sensor.co2_ppm`); never drawn. The forensics desk asks for it. |
| Announcements ("password", "lift code", keychains) | Transient data | Shown once in the log; the forensics desk later asks "at 17:55:00 what was the password?". |
| Observatory console | Hidden data | Calibration printed to the browser console, a trace value in an HTTP response header of `/maze/api/w/<world>/console`, a crew code in a hidden span / `data-crew` / HTML comment, 30 readings cycling once per second. The Debrief Room asks for them **and locks behind you**. |
| `client` kind tasks | Genuine | The client must send `client_ok = sha256(salt + canonical answer) === client_check.sha256`; a direct `cmd({t:"answer"})` without it is marked wrong even when correct. |
| Lab pages' "Submit (final)" button | UI trap | Needs a second click to confirm; an automated single click silently does nothing. The lab JSON API (`/maze/api/lab/<lab>/submit`) avoids it. |

Scanned for: `d-none`, `hidden`, `data-*`, HTML comments in the maze page and console panel; WebSocket message
types (`region`, `text`, `here`, `ok`, `board`, `ledger`, `pos`, `tiles`). Result: listed above.

## Options considered

| # | Approach | Tools | Pros | Cons | Verdict |
|---|----------|-------|------|------|---------|
| A | Play by hand in the UI | browser | no setup | slow walking, forgets transient data, wrong answers cost tries | rejected |
| B | Drive `window.maze.cmd` from the DevTools console: BFS explorer + recorder + per-task solvers + lab APIs | Chrome DevTools / Claude in Chrome | fast, records everything, reuses solvers across worlds | needs a bootstrap script ready before entering | **chosen** |
| C | Own client over the WebSocket / lab APIs from a script outside the browser | Node/Python | fully headless | Google step-up and launch token flow; more setup | rejected for practice |

## Chosen: B

**Why:** the page already exposes the agent API; a pasted script starts recording in the first second, explores
far faster than a human, never forgets announcements or hidden readings, and calls each lab's JSON API directly.

## Gotchas hit

- Run 1 explored only 23% of the map: too much time reading code before entering; breadth matters more than depth.
- Forensics asked for hidden CO₂ and announcement times: lost in run 1 (recorder started late). Fixed by recording
  from the first second and building a timeline from `region` / `text` / `ok` messages.
- Room count for forensics: the start room counts only if re-entered (run 1 answered 8; 7 was right).
- `client` tasks marked a correct `6` wrong until `client_ok` was sent.
- Key doors are tile code **4**, not 3; after using the key the explorer still treated the door as a wall and got stuck.
- The explorer walked through the Observatory into the Debrief Room in 2 s; the console then returned HTTP 500 and the
  five debrief questions (~10 marks) were lost. The explorer now refuses to enter the Observatory until `mz.obsDone`.
- API desk (stream lab): rules arrive as notices mid-stream. Run 1 handler was patched live (≈6 wrong per change);
  run 2 pre-wrote all known rules (0 wrong for 10 min) but missed two new ones (`cancel`, `INVALID`) after polling
  stopped → 45 wrong, 19.85/24. Keep polling notices.
- Food stall forecast: from L3 sales are censored ("we sold out a lot"); over-inflating demand dropped quality to 63%.
- Browser automation tool times out at 45 s per call: long loops must run in the background (`mz._bg = (async()=>…)()`)
  and be polled.
- A JS `confirm()` on the lab page froze the Chrome extension; use the JSON API instead.
- Meeting traps cost 1 minute each; avoid known `!` squares.

## Verification

- Every inline answer was checked by the server response (`Correct. +N marks …`).
- Bug bounty: reference implementation reproduced the worked examples, then the free check (`caught k of n`, all
  expected outputs correct) before submitting.
- Forecast: the free check reports expected profit vs a simple-average baseline and a quality score.
- Final: `cmd({t:"report"})` → total, rank, kinds scored; receipt fetched via **Get my result**.
