# q-maze-roe: TDS 2026 Sep ROE, the graded maze (29 Nov 2026)

| | |
|---|---|
| Exam page | `https://exam.sanand.workers.dev/tds-2026-09-roe` |
| Maze | `https://tds-network-games.sanand.workers.dev/maze/` (world `roe-2026-11`) |
| Window | enter 1:00 PM – just before 1:15 PM IST (changed from 1:45 PM on the morning of the exam); 45 min from entry |
| Worth | maze up to 250 marks; four webcam/mic games 15 marks each (closed 1:45 PM); ROE = 20 % of course marks |
| Rules | AI agents, code and automation explicitly allowed; sharing solvers allowed; some tasks need a person (Google step-up, group games) |
| Result | **127.73 / 310** saved on the exam page (maze 106.17 / 250 + four games 21.56 / 60) |
| Maze rank | 42 of 806 on the final leaderboard (top ~5 %; top score 184.2). At time-up it showed ~30 of 806 (P50 19.83, P90 76.15, max 168.45) |
| Kinds with marks | 7 (median student: 2) · 175 rooms · 98.4 % of the map seen · 0 gifts |
| Status | done. Marks are kept on the maze server; the exam page Save only displays them |

## Marks by kind (from the maze report)

| Task | Marks | Mastery | Levels | Note |
|---|---|---|---|---|
| API service desk | 27 | 24 | 6/6 | Vercel serverless function, redeployed per level |
| Deployment desk | 22.42 | 20 | 4 + partial 5 | GitHub Pages; the user committed the files |
| Food stall | 19.38 | 16 | 7 | 15.48 marks of work unpaid (past mastery) |
| API desk (live stream) | 15.56 | 24 | 1 | missed and wrong replies in waves 2, 6, 8 |
| Forensics desk | 14.81 | 12 | 5 | all answers right, from the recorder |
| Puzzle table (solo jigsaw) | 5 | 8 | 2 | solved by hand by the user |
| Observatory debrief | 2 | – | 1 of 5 | lost 4 desks (see approaches.md) |
| Locksmith | 0 | 0 | 1 | gives the archive key only |
| Bug bounty | 0 | 18 | 0 | **never tried** (9 desks on the map) |
| Group jigsaw | 0 | 15 | 0 | needs 3 people, never joined |

Fun games (separate from the maze): Air Guitar best round 44 % (88 of 88 notes hit, streak only 9 because of
duplicate key presses; see approaches.md). The other three games need the player's own camera or voice.

## Files

- [final.md](final.md): the playbook for a teammate, with the scripts inline
- [approaches.md](approaches.md): timeline, what worked, what went wrong and why, what to do better
- [prompts.md](prompts.md): how the session was driven, including the failures
- [src/](src/): scripts actually used (bootstrap v3, API desk handler v3, food-stall planner, service-desk
  function, deploy-desk files, Air Guitar keyboard driver)
- `data/`: empty on purpose. The maze report and replay are personal (they carry the account and receipt) and stay
  out of git.

Practice runs that built the toolkit: [../q-maze-practice](../q-maze-practice/).
