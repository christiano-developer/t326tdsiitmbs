# Prompt log — q-telegram-agent

Chat logs are **intentionally not included** for Project 2.

- **Tool / model:** Claude Opus 5.5 (claude.ai agent with the AWS connector, a cloud shell and SSM access to the box).
- **What it did:** designed the architecture, wrote and tested the code, created the AWS resources through a
  restricted IAM user, deployed over SSM, debugged, and verified `/test_agent` end to end.
- **What the student did:** created the IAM user/role/policy in the console, typed the Telegram credentials and
  login code and the Claude login on the box (secrets never went through the chat), ran the live test.
- **Reusable prompt:** see [final.md → Final prompt](final.md#final-prompt).
- **The agent's own runtime prompt** (what Claude sees for every bot message) is `SYSTEM` in
  [src/brain.py](src/brain.py).
