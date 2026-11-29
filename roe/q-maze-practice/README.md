# q-maze-practice

| Field     | Value |
|-----------|-------|
| Section   | roe |
| Marks     | 0 (practice, does not count; the page grades it out of 120) |
| Status    | solved |
| Deploy?   | no |
| Started   | 2026-11-28 |
| Closed    | 2026-11-28 |

## Question

Exam page: `https://exam.sanand.workers.dev/tds-2026-09-roe-practice` — "TDS 2026 Sep ROE: maze practice (does not count)".

> The ROE on Sunday 29 November has a maze. The maze is an office building on a map. You walk through it, find
> tasks and answer them. Practice mazes open at different times this week. One practice maze is open all week.
> The practice tasks are simple examples. They show each kind of task, gifts, traps, a locked door and doors
> that need other students. In the maze, get your result and paste it here.

What to do (from the question card):

1. Select **Open the maze** (a personal launch link, valid 20 minutes). Choose a maze world; about **45 minutes**
   start when you first enter it, and the clock does not stop if you close the tab.
2. In the maze, **?** at the top explains the rules. The maze may ask you to sign in with Google again
   ("checks that a person, not a program, is acting").
3. Come back, select **Get my result from the maze** (fills a signed receipt), then **Check** and **Save**.
   Do it again at the end; the last saved result counts.

## Inputs / given data

- Per student: the maze world is shared, but task numbers are seeded per student ("each student gets different
  numbers, so you cannot copy answers").
- Worlds open on 28 Nov: `practice-open`, `practice-labs` (until 23:59), `practice-v4` (until 29 Nov 12:00).
- The client exposes the agent command API in the page: `window.maze = { S, cmd }`.

## Final answer

```
Signed maze receipt (pasted via "Get my result from the maze"; contains the exam email, so not stored here).
Run 1 — practice-v4 sandbox:  60.98 marks · 6 kinds of task · 11 rooms · 23% of map   (cohort median 30)
Run 2 — practice-labs:       104.2 marks (provisional, 14 min still left) · rank ~15 · 13 kinds · 35 rooms · 58% of map
```

## Status notes

Practice only, used to build and test the automation for the graded ROE (see [final.md](final.md)).
Hints for the final ROE found in the maze ("secrets"): a celebrity selfie video, composing with given instruments,
and singing.

## Files

- [prompts.md](prompts.md) — every prompt tried, in order
- [approaches.md](approaches.md) — approaches considered, chosen one and why
- [final.md](final.md) — single prompt + steps that reproduce the answer
- `src/` — `maze_bootstrap.js` (paste into the maze tab's console), `api_desk_handler.js` (API desk code box),
  `lab_examples.js` (bug-bounty / forecast lab helpers)
