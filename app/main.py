"""Application entrypoint."""

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from app.bot.handlers import admin, user
from app.bot.middlewares.db import DatabaseMiddleware
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.services.music import DeezerProvider, MusicSearchService, SpotifyProvider, YouTubeProvider


async def main() -> None:
    """Start long-polling Telegram bot."""
    settings = get_settings()
    configure_logging(settings.log_level)
    bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    music = MusicSearchService(
        [SpotifyProvider(), DeezerProvider(), YouTubeProvider(settings.youtube_api_key)]
    )
    dp["music"] = music
    dp.update.middleware(DatabaseMiddleware(SessionLocal))
    dp.include_router(admin.router)
    dp.include_router(user.router)
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Запуск"),
            BotCommand(command="help", description="Помощь"),
            BotCommand(command="admin", description="Админ-панель"),
        ]
    )
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
