import os
import asyncio
from dotenv import load_dotenv
from telegram import Bot

load_dotenv()

async def main():
    bot = Bot(os.getenv("TELEGRAM_BOT_TOKEN"))
    await bot.delete_webhook(drop_pending_updates=True)
    print("cleared")

asyncio.run(main())