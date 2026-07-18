"""Spotify-like single-message user experience handlers."""

from dataclasses import asdict
from math import ceil

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callbacks import MenuCallback, SearchCallback, TrackCallback
from app.bot.keyboards.music import PAGE_SIZE, main_menu_keyboard, results_keyboard, track_keyboard
from app.bot.states.search import SearchStates
from app.models.entities import Favorite
from app.repositories.users import (
    add_favorite,
    add_search,
    favorites,
    profile_stats,
    recent_history,
    remove_favorite,
    stats,
    upsert_user,
)
from app.services.music import MusicSearchService, Track

router = Router()


def main_menu_text() -> str:
    """Return premium main menu copy."""
    return (
        "🎵 <b>Pulse Music</b>\n"
        "<i>Самый быстрый поиск музыки внутри Telegram.</i>\n\n"
        "<code>Найди трек • сохрани любимое • слушай без лишних сообщений</code>\n"
        "────────────────────\n"
        "Выберите действие ниже 👇"
    )


def fmt_duration(seconds: int | None) -> str:
    """Format seconds as mm:ss."""
    if not seconds:
        return "неизвестно"
    return f"{seconds // 60}:{seconds % 60:02d}"


def render_results(tracks: list[Track], page: int) -> str:
    """Render one paginated search results message."""
    total_pages = max(ceil(len(tracks) / PAGE_SIZE), 1)
    start = page * PAGE_SIZE
    lines = [f"🎵 <b>Найдено {len(tracks)} результатов</b>\n"]
    for offset, track in enumerate(tracks[start : start + PAGE_SIZE], start=1):
        lines.append(f"{start + offset}. <b>{track.artist}</b> — {track.title}")
    lines.extend(["", "────────────────────", f"Страница <b>{page + 1}</b> / <b>{total_pages}</b>"])
    return "\n".join(lines)


def render_track(track: Track) -> str:
    """Render detailed track screen."""
    return (
        f"🎵 <b>{track.artist} — {track.title}</b>\n\n"
        f"<b>Исполнитель:</b>\n{track.artist}\n\n"
        f"<b>Альбом:</b>\n{track.album or 'неизвестно'}\n\n"
        f"<b>Длительность:</b>\n{fmt_duration(track.duration_seconds)}\n\n"
        f"<b>Год:</b> {track.year or 'неизвестно'}\n"
        f"<b>Жанр:</b> {track.genre or 'неизвестно'}\n"
        f"<b>Источник:</b> <code>{track.source}</code>"
    )


def favorite_to_track(item: Favorite) -> Track:
    """Convert favorite ORM snapshot to normalized Track."""
    return Track(
        title=item.title,
        artist=item.artist,
        album=item.album,
        duration_seconds=item.duration_seconds,
        cover_url=item.cover_url,
        year=item.year,
        genre=item.genre,
        url=item.url,
        source=item.source,
        download_url=item.download_url,
    )


async def save_tracks(state: FSMContext, tracks: list[Track], query: str = "") -> None:
    """Save current screen tracks in FSM context."""
    await state.update_data(tracks=[asdict(track) for track in tracks], query=query)


async def load_tracks(state: FSMContext) -> list[Track]:
    """Load current screen tracks from FSM context."""
    data = await state.get_data()
    return [Track.from_dict(item) for item in data.get("tracks", [])]


@router.message(Command("start"))
async def start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    """Show the one-message main menu."""
    await state.clear()
    await upsert_user(session, message.from_user)
    await message.answer(main_menu_text(), reply_markup=main_menu_keyboard())


@router.callback_query(MenuCallback.filter(F.action == "home"))
async def home(callback: CallbackQuery, state: FSMContext) -> None:
    """Return to main menu using message editing."""
    await state.clear()
    await callback.message.edit_text(main_menu_text(), reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "search"))
async def ask_search(callback: CallbackQuery, state: FSMContext) -> None:
    """Ask for a search query in the existing screen."""
    await state.set_state(SearchStates.waiting_query)
    await callback.message.edit_text(
        "🔍 <b>Найти музыку</b>\n\nВведите название песни или исполнителя.",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.message(SearchStates.waiting_query, F.text)
async def search(
    message: Message,
    session: AsyncSession,
    music: MusicSearchService,
    state: FSMContext,
) -> None:
    """Run animated search and replace progress with paginated results."""
    user = await upsert_user(session, message.from_user)
    query = message.text.strip()
    progress = await message.answer(
        "🔍 <b>Ищу...</b>\n<code>Сканирую Spotify, Deezer и YouTube</code>"
    )
    tracks = await music.search(query)
    await add_search(session, user.id, query, len(tracks))
    await state.clear()
    await save_tracks(state, tracks, query)
    if not tracks:
        await progress.edit_text(
            "😔 <b>Ничего не нашёл</b>\nПопробуйте другое название или исполнителя.",
            reply_markup=main_menu_keyboard(),
        )
        return
    await progress.edit_text(render_results(tracks, 0), reply_markup=results_keyboard(tracks, 0))


@router.callback_query(SearchCallback.filter(F.action == "page"))
async def paginate(
    callback: CallbackQuery, callback_data: SearchCallback, state: FSMContext
) -> None:
    """Edit the same message to another results page."""
    tracks = await load_tracks(state)
    if not tracks:
        await callback.answer("Экран устарел. Запустите новый поиск.", show_alert=True)
        return
    await callback.message.edit_text(
        render_results(tracks, callback_data.page),
        reply_markup=results_keyboard(tracks, callback_data.page),
    )
    await callback.answer()


@router.callback_query(TrackCallback.filter(F.action == "open"))
async def open_track(
    callback: CallbackQuery, callback_data: TrackCallback, state: FSMContext
) -> None:
    """Open detailed track menu in the same message."""
    tracks = await load_tracks(state)
    if callback_data.index >= len(tracks):
        await callback.answer("Трек недоступен.", show_alert=True)
        return
    track = tracks[callback_data.index]
    await callback.message.edit_text(
        render_track(track),
        reply_markup=track_keyboard(track, callback_data.index, callback_data.page),
    )
    await callback.answer()


@router.callback_query(TrackCallback.filter(F.action == "add"))
async def add_track(
    callback: CallbackQuery,
    callback_data: TrackCallback,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    """Add selected track to favorites."""
    user = await upsert_user(session, callback.from_user)
    tracks = await load_tracks(state)
    if callback_data.index >= len(tracks):
        await callback.answer("Трек недоступен.", show_alert=True)
        return
    await add_favorite(session, user.id, tracks[callback_data.index])
    await callback.answer("❤️ Добавлено в избранное")


@router.callback_query(TrackCallback.filter(F.action == "remove"))
async def remove_track(
    callback: CallbackQuery,
    callback_data: TrackCallback,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    """Remove selected track from favorites."""
    user = await upsert_user(session, callback.from_user)
    tracks = await load_tracks(state)
    if callback_data.index < len(tracks):
        await remove_favorite(session, user.id, tracks[callback_data.index].key)
    await callback.answer("💔 Удалено")


@router.callback_query(TrackCallback.filter(F.action == "download"))
async def download(
    callback: CallbackQuery, callback_data: TrackCallback, state: FSMContext
) -> None:
    """Explain download availability without sending extra messages."""
    tracks = await load_tracks(state)
    track = tracks[callback_data.index] if callback_data.index < len(tracks) else None
    if track and track.download_url:
        await callback.answer("Ссылка доступна в кнопке ⬇ Скачать", show_alert=True)
    else:
        await callback.answer("📥 Этот источник не поддерживает скачивание.", show_alert=True)


@router.callback_query(MenuCallback.filter(F.action == "favorites"))
async def favorites_screen(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext
) -> None:
    """Show favorites as a paginated track list."""
    user = await upsert_user(session, callback.from_user)
    tracks = [favorite_to_track(item) for item in await favorites(session, user.id, 50)]
    await save_tracks(state, tracks, "favorites")
    text = (
        render_results(tracks, 0)
        if tracks
        else "❤️ <b>Избранное пусто</b>\nДобавьте треки из поиска."
    )
    await callback.message.edit_text(
        text, reply_markup=results_keyboard(tracks, 0) if tracks else main_menu_keyboard()
    )
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "history"))
async def history_screen(callback: CallbackQuery, session: AsyncSession) -> None:
    """Show recent user searches."""
    user = await upsert_user(session, callback.from_user)
    rows = await recent_history(session, user.id)
    text = "🕓 <b>История поиска</b>\n\n" + (
        "\n".join(f"• <code>{row}</code>" for row in rows) or "Пока пусто"
    )
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "popular"))
async def popular_screen(callback: CallbackQuery, session: AsyncSession) -> None:
    """Show globally popular search queries."""
    _, _, top = await stats(session)
    text = "🔥 <b>Популярное</b>\n\n" + (
        "\n".join(
            f"{idx}. <code>{query}</code> — {count}" for idx, (query, count) in enumerate(top, 1)
        )
        or "Пока пусто"
    )
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "new"))
async def new_releases(
    callback: CallbackQuery, music: MusicSearchService, state: FSMContext
) -> None:
    """Show latest popular releases."""
    await callback.message.edit_text("🔍 <b>Ищу новинки...</b>")
    tracks = await music.new_releases()
    await save_tracks(state, tracks, "new")
    await callback.message.edit_text(
        render_results(tracks, 0), reply_markup=results_keyboard(tracks, 0)
    )
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "profile"))
async def profile(callback: CallbackQuery, session: AsyncSession) -> None:
    """Show personal profile metrics."""
    user = await upsert_user(session, callback.from_user)
    searches, favs = await profile_stats(session, user.id)
    text = (
        "👤 <b>Профиль</b>\n\n"
        f"🔎 Поисков: <b>{searches}</b>\n"
        f"❤️ Любимых песен: <b>{favs}</b>\n"
        f"📅 Регистрация: <code>{user.created_at:%Y-%m-%d}</code>\n"
        f"🟢 Последний вход: <code>{user.last_seen_at:%Y-%m-%d %H:%M}</code>"
    )
    await callback.message.edit_text(text, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "help"))
async def help_screen(callback: CallbackQuery) -> None:
    """Show concise help."""
    await callback.message.edit_text(
        "ℹ <b>Помощь</b>\n\n"
        "Нажмите 🔍 и введите: <code>Eminem</code>, "
        "<code>Mockingbird</code> или <code>emnem</code>.\n"
        "Все экраны обновляются в одном сообщении, как мини-приложение.",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "settings"))
async def settings_screen(callback: CallbackQuery) -> None:
    """Show settings placeholder with real UX copy."""
    await callback.message.edit_text(
        "⚙ <b>Настройки</b>\n\nСейчас включены: HTML-оформление, кеш Redis, антиспам.",
        reply_markup=main_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(MenuCallback.filter(F.action == "close"))
async def close(callback: CallbackQuery, state: FSMContext) -> None:
    """Close the current app screen."""
    await state.clear()
    await callback.message.edit_text("✨ Pulse Music закрыт. Вернуться: /start")
    await callback.answer()
