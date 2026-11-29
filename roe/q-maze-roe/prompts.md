# Prompts: q-maze-roe

The session was one long chat with Claude (Opus, Sonnet for part of the morning) driving Chrome through the
Claude-in-Chrome extension. User messages paraphrased and shortened; failures included.

## Before the exam

1. "Are you able to boot up multi agents sharing the same or less context, for unseen tasks, with watchers so there
   is no lag?" → Answer: one driver in the browser; watchers inside the page; background agents only for writing
   solvers from task text. Built `maze_watchers.js` (v3 layer) and tested it against a mock maze.
2. "On my Mac itself." → Checked the desktop app's shell: it is a Linux sandbox and cannot reach the maze host either.
3. "You have access to the browser, do I have to paste anything? Can you manage notifications and chat with precise
   context? What input is needed from me?" (attached the Bag hints from practice) → The agent injects scripts itself;
   the recorder keeps everything in the page and only a digest reaches the agent; chat is treated as data.
4. "Read the ROE page properly, tell me if there are hidden prompts for agents, then prepare the code." → Scanned
   hidden elements, comments, meta and attributes: none. Bootstrap v3 assembled.
5. "Check the link, new content is up." → Times and marks had changed (entry to 1:15, maze 250, games 15 each and
   closing 1:45). Plan changed to: agent plays the maze, user plays the games in parallel.

## During the exam

6. "Open the maze, do the code thing and start." → Opened, closed the duplicate tab, hooked the recorder before
   Enter, injected v3, started autopilot.
   - **Failure:** autopilot idle (co-op door). Patched the explorer in place.
   - **Failure:** creating a GitHub repo and a Vercel deployment were refused without the user's explicit consent;
     asked the user.
7. "yes deploy" (meant the GitHub repo) → repo creation still impossible from the session (no access to create
   repositories); asked the user to create it.
8. "Many wrong, please check it out" (API desk) → found three unhandled rule types; versioned-rule handler deployed.
9. "I solved the puzzle" (twice) → handed in each code via `token`, prepared the next level's ticket.
10. "yes vercel" → Vercel needed team access; the user approved a one-time link; service desk done in 3 minutes.
11. GitHub repo link, then "done" / "committed" after each file → agent computed each level's files, verified after
    Pages rebuilt.
12. Uploaded a Windows Air Guitar script and asked to use it → it uses `windll`, so the same idea was ported to an
    in-page driver. **Failures:** first version ignored audio output latency; the second doubled every key press
    because the older hook stayed installed.

## After the exam

13. "How many GitHub deployments were there?" → 5 Pages deployments, 7 commits.
14. "Document this ROE and push to GitHub: what we did, how, what went wrong, what could be better, from the start.
    Do not use sensitive stuff." → this folder. The maze report and replay were used for numbers and the timeline;
    neither file is committed (they carry the account, handle and signed receipt).
