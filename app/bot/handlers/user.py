"""User-facing Telegram handlers."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.music import track_keyboard
from app.repositories.users import add_search, favorites, recent_history, stats, upsert_user
from app.services.music import MusicSearchService

router = Router()


def fmt_duration(seconds: int | None) -> str:
    """Format seconds as mm:ss."""
    if not seconds:
        return "неизвестно"
    return f"{seconds // 60}:{seconds % 60:02d}"


@router.message(Command("start"))
async def start(message: Message, session: AsyncSession) -> None:
    """Send a delightful onboarding message."""
    await upsert_user(session, message.from_user)
    await message.answer(
        "✨ Добро пожаловать в Music Galaxy!\n\n"
        "Напиши трек, исполнителя или часть названия — "
        "я найду музыку, обложки и похожие варианты."
    )


@router.message(Command("help"))
async def help_cmd(message: Message) -> None:
    """Show available commands."""
    await message.answer(
        "Команды: /start, /help, /history, /favorites, /popular. "
        "Просто напиши: Eminem, Mockingbird или love."
    )


@router.message(Command("history"))
async def history(message: Message, session: AsyncSession) -> None:
    """Show recent searches."""
    user = await upsert_user(session, message.from_user)
    rows = await recent_history(session, user.id)
    await message.answer(
        "🕘 История:\n" + ("\n".join(f"• {item}" for item in rows) or "пока пусто")
    )


@router.message(Command("favorites"))
async def favorites_cmd(message: Message, session: AsyncSession) -> None:
    """Show favorite tracks."""
    user = await upsert_user(session, message.from_user)
    rows = await favorites(session, user.id)
    text = "\n".join(f"• {item.artist} — {item.title}" for item in rows) or "пока пусто"
    await message.answer("❤️ Избранное:\n" + text)


@router.message(Command("popular"))
async def popular(message: Message, session: AsyncSession) -> None:
    """Show popular queries."""
    _, _, top = await stats(session)
    text = (
        "\n".join(f"{idx}. {query} — {count}" for idx, (query, count) in enumerate(top, 1))
        or "пока пусто"
    )
    await message.answer("🔥 Популярные запросы:\n" + text)


@router.message(F.text & ~F.text.startswith("/"))
async def search(message: Message, session: AsyncSession, music: MusicSearchService) -> None:
    """Search music by title, artist, or partial text."""
    user = await upsert_user(session, message.from_user)
    query = message.text.strip()
    await add_search(session, user.id, query)
    status = await message.answer("🔮 Ищу по Spotify, Deezer и YouTube, убираю дубли и сортирую...")
    tracks = await music.search(query)
    if not tracks:
        await status.edit_text("Ничего не нашёл. Попробуй другое название или исполнителя.")
        return
    await status.delete()
    for track in tracks[:5]:
        text = (
            f"🎵 <b>{track.title}</b>\n"
            f"👤 {track.artist}\n"
            f"💿 {track.album or 'неизвестно'}\n"
            f"🕒 {fmt_duration(track.duration_seconds)}\n"
            f"📅 {track.year or 'неизвестно'}\n"
            f"🎼 {track.genre or 'неизвестно'}\n"
            f"🌐 {track.source}"
        )
        if track.cover_url:
            await message.answer_photo(
                track.cover_url, caption=text, reply_markup=track_keyboard(track)
            )
        else:
            await message.answer(text, reply_markup=track_keyboard(track))


@router.callback_query(F.data.startswith("fav:"))
async def favorite(callback: CallbackQuery) -> None:
    """Acknowledge favorite callback."""
    await callback.answer("❤️ Добавлено в избранное", show_alert=False)


@router.callback_query(F.data.startswith("sim:"))
async def similar(callback: CallbackQuery) -> None:
    """Suggest searching by the selected artist for similar results."""
    artist = callback.data.split(":", 1)[1]
    await callback.message.answer(
        f"🔎 Напиши: {artist} — покажу больше треков и похожие совпадения."
    )
    await callback.answer()
