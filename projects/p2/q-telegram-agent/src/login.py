"""One-time interactive Telegram login. Creates the session file used by agent.py."""
import asyncio, os
from telethon import TelegramClient


async def main():
    client = TelegramClient(os.environ.get("TG_SESSION", "/home/agent/tds"),
                            int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await client.start()   # asks for phone, the code Telegram sends, and 2FA password if set
    me = await client.get_me()
    bot = await client.get_entity(os.environ["COURSE_BOT"].lstrip("@"))
    print(f"\nLogged in as {me.first_name} (@{me.username}). Course bot found: @{bot.username}")
    await client.disconnect()

asyncio.run(main())
