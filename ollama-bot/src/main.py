"""Main entry point for the bot."""

import asyncio
import logging

from .bot import create_bot
from .ollama_client import ollama_client


async def main() -> None:
    """Run the bot."""
    logging.basicConfig(
        level=logging.ERROR,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    bot, dp = create_bot()

    try:
        await dp.start_polling(bot)
    finally:
        await ollama_client.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
