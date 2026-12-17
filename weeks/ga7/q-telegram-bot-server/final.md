# Final — q-telegram-bot-server

> Goal: the answer can be reproduced from this file alone.
> Repo folder: [weeks/ga7/q-telegram-bot-server](https://github.com/christiano-developer/t326tdsiitmbs/tree/main/weeks/ga7/q-telegram-bot-server)

## How to solve (for a teammate)

1. In Telegram, open **@BotFather** (blue tick) and send `/newbot`.
2. Send any display name, without your name or roll number.
3. Send the username `tds_<tag>_bot`. It must start with a letter and be 5–32 letters, digits or underscores.
4. Open `https://t.me/tds_<tag>_bot` in a browser and look for the Start button.
5. Submit that link. The bot token is not needed: never share it.

## Final prompt

```text
None needed: the steps are manual.
```

- **Tool / model used:** none

## Reproduction steps

```bash
curl -s https://t.me/tds_<tag>_bot | grep -i 'start bot'
```

## Expected output

```
A line containing Start Bot
```

## Answer submitted

```
https://t.me/tds_<tag>_bot
```
