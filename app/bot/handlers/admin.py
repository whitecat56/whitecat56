"""Admin panel handlers."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.repositories.users import stats

router = Router()


def _is_admin(user_id: int) -> bool:
    """Check configured admin access."""
    return user_id in get_settings().admin_ids


async def _send_stats(message: Message, session: AsyncSession, mode: str = "stats") -> None:
    """Render admin statistics for multiple commands."""
    if not _is_admin(message.from_user.id):
        await message.answer("⛔ Доступ только для администраторов.")
        return
    users, searches, top = await stats(session)
    top_text = (
        "\n".join(f"{idx}. {query} — {count}" for idx, (query, count) in enumerate(top, 1))
        or "пока пусто"
    )
    if mode == "users":
        text = f"👥 <b>Пользователей:</b> {users}"
    elif mode == "searches":
        text = f"🔎 <b>Поисков:</b> {searches}"
    elif mode == "top":
        text = f"🔥 <b>Топ запросов</b>\n\n{top_text}"
    else:
        text = (
            "🛡 <b>Админ-панель Pulse Music</b>\n\n"
            f"👥 Пользователей: {users}\n"
            f"🔎 Поисков: {searches}\n\n"
            f"🔥 Топ запросов:\n{top_text}"
        )
    await message.answer(text)


@router.message(Command("admin", "stats"))
async def admin(message: Message, session: AsyncSession) -> None:
    """Show full admin analytics dashboard."""
    await _send_stats(message, session)


@router.message(Command("users"))
async def users(message: Message, session: AsyncSession) -> None:
    """Show users count."""
    await _send_stats(message, session, "users")


@router.message(Command("searches"))
async def searches(message: Message, session: AsyncSession) -> None:
    """Show searches count."""
    await _send_stats(message, session, "searches")


@router.message(Command("top"))
async def top(message: Message, session: AsyncSession) -> None:
    """Show top search queries."""
    await _send_stats(message, session, "top")
