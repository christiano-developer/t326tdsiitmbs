# Prompt log — q-maze-practice

All prompts went to Claude (Opus 5.5) driving the user's Chrome (Claude in Chrome) and the built-in browser.

## P1

- **Tool / model:** Claude Opus 5.5 + built-in browser
- **Goal:** understand the page, the maze code, how to play, whether solving can be automated.

```text
https://exam.sanand.workers.dev/tds-2026-09-roe-practice open in browser, analyse what it is, open the maze,
check the code, source the code is needed, check out how to play, and if solvers can be automated
```

- **Result:** worked. Found the question module (`exam-tds-2026-09-roe-practice.js`), the maze client
  (`/maze/maze.js`, ~80 KB), the world schedule API, the help text, the WebSocket command list and
  `window.maze = { S, cmd }`. Wrote a BFS explorer; it found the Network desk in ~4 s.
- **Next:** the built-in browser had no Google sign-in → switched to the user's Chrome.

---

## P2

- **Tool / model:** Claude Opus 5.5 + Claude in Chrome
- **Goal:** play in the signed-in browser.

```text
use the browser that is open
```

- **Result:** partial. Entered the v4 sandbox; solved Network desk L1 via `cmd`. Reading `maze.js` through the
  Chrome tool failed ("BLOCKED: cookie/query string data"), so code was read in the built-in browser instead.
- **Next:** wrote `maze_explorer.js` for the user. First paste failed: `Identifier 'frontier' has already been declared`
  → wrapped everything in a block and exposed `window.mz`.

---

## P3

- **Tool / model:** Claude Opus 5.5 + Claude in Chrome
- **Goal:** let Claude play the rest of run 1.

```text
take over the browser and complete the game you have access to the console too
```

- **Result:** 60.98 marks. Bug bounty L1–4 via the lab API (100% except one survivor), forensics answered from the
  UI log + replay path (two guesses wrong), access log, food stall at 72%, API desk 13.97/24.
  Failures: lab page "Submit (final)" froze the extension (confirm dialog) — switched to the lab JSON API;
  explorer treated doors (code 3) as walls; API desk handler patched live after each notice (~6 wrong each);
  recorder started late, so CO₂ answers were guesses.
- **Next:** read the end-of-game report.

---

## P4

- **Tool / model:** Claude Opus 5.5
- **Goal:** find where marks were lost and what to automate for a different maze.

```text
we scored 50%, 60.98/120 — where did we struggle?
the ROE will be something like this but not this; given tomorrow to follow the same way of automation,
what areas can you improve?
```

- **Result:** report showed untried kinds (Incident desk, Deployment desk, Whiteboard cipher, Checksum, Sales ledger),
  23% map seen, 5.68 marks wasted past mastery on one task. Plan: bootstrap from second one (recorder, room-first
  explorer, auto look-around, solver registry, lab API client), API desk first, breadth over depth.
- **Next:** rebuild the bootstrap and replay a fresh practice world.

---

## P5

- **Tool / model:** Claude Opus 5.5 + Claude in Chrome
- **Goal:** replay `practice-labs` with the improvements.

```text
reopen the maze and try again with improvements
```

- **Result:** 104.2 marks (provisional, rank ~15, 13 kinds, 35 rooms, 58% seen). Forensics 12/12 from the recorded
  timeline; bug bounty 16.52 (100/88/100/100%); food stall 16 (77/73/63/86%); API desk 19.85/24; locksmith key opened
  the archive (+ archive ledger). Failures: `client` tasks need `client_ok`; key door tile code 4 blocked the explorer;
  explorer walked through the Observatory into the locked Debrief Room (~10 marks lost); API desk missed two late
  rules (`cancel`, `INVALID`) after polling stopped; forecast L3 over-inflated (63%).
- **Next:** fixed all of these in `src/maze_bootstrap.js` (v2) and `src/api_desk_handler.js`.
