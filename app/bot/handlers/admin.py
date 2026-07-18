"""Admin panel handlers."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.repositories.users import stats

router = Router()


@router.message(Command("admin"))
async def admin(message: Message, session: AsyncSession) -> None:
    """Show compact admin analytics dashboard."""
    if message.from_user.id not in get_settings().admin_ids:
        await message.answer("⛔ Доступ только для администраторов.")
        return
    users, searches, top = await stats(session)
    top_text = (
        "\n".join(f"{idx}. {query} — {count}" for idx, (query, count) in enumerate(top, 1))
        or "пока пусто"
    )
    await message.answer(
        "🛡 <b>Админ-панель</b>\n\n"
        f"👥 Пользователей: {users}\n"
        f"🔎 Поисков: {searches}\n\n"
        f"🔥 Топ запросов:\n{top_text}"
    )
