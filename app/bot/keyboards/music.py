"""Inline keyboards for Spotify-like Telegram UX."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.bot.callbacks import MenuCallback, SearchCallback, TrackCallback
from app.services.music import Track

PAGE_SIZE = 10


def main_menu_keyboard() -> InlineKeyboardMarkup:
    """Build main application menu."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔍 Найти музыку", callback_data=MenuCallback(action="search").pack()
                )
            ],
            [
                InlineKeyboardButton(
                    text="❤️ Избранное", callback_data=MenuCallback(action="favorites").pack()
                ),
                InlineKeyboardButton(
                    text="🕓 История", callback_data=MenuCallback(action="history").pack()
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔥 Популярное", callback_data=MenuCallback(action="popular").pack()
                ),
                InlineKeyboardButton(
                    text="🎧 Новинки", callback_data=MenuCallback(action="new").pack()
                ),
            ],
            [
                InlineKeyboardButton(
                    text="👤 Профиль", callback_data=MenuCallback(action="profile").pack()
                ),
                InlineKeyboardButton(
                    text="⚙ Настройки", callback_data=MenuCallback(action="settings").pack()
                ),
            ],
            [
                InlineKeyboardButton(
                    text="ℹ Помощь", callback_data=MenuCallback(action="help").pack()
                ),
                InlineKeyboardButton(
                    text="❌ Закрыть", callback_data=MenuCallback(action="close").pack()
                ),
            ],
        ]
    )


def results_keyboard(tracks: list[Track], page: int) -> InlineKeyboardMarkup:
    """Build paginated results keyboard with per-track selection buttons."""
    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, len(tracks))
    rows = [
        [
            InlineKeyboardButton(
                text=f"{idx + 1}. 🎵",
                callback_data=TrackCallback(action="open", index=idx, page=page).pack(),
            )
        ]
        for idx in range(start, end)
    ]
    max_page = max((len(tracks) - 1) // PAGE_SIZE, 0)
    nav = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="⬅️ Назад", callback_data=SearchCallback(action="page", page=page - 1).pack()
            )
        )
    if page < max_page:
        nav.append(
            InlineKeyboardButton(
                text="➡️ Вперёд", callback_data=SearchCallback(action="page", page=page + 1).pack()
            )
        )
    if nav:
        rows.append(nav)
    rows.extend(
        [
            [
                InlineKeyboardButton(
                    text="🎵 Открыть",
                    callback_data=TrackCallback(action="open", index=start, page=page).pack(),
                ),
                InlineKeyboardButton(
                    text="❤️ В избранное",
                    callback_data=TrackCallback(action="add", index=start, page=page).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📥 Скачать",
                    callback_data=TrackCallback(action="download", index=start, page=page).pack(),
                ),
                InlineKeyboardButton(
                    text="🔍 Новый поиск", callback_data=MenuCallback(action="search").pack()
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Главное меню", callback_data=MenuCallback(action="home").pack()
                ),
                InlineKeyboardButton(
                    text="❌ Закрыть", callback_data=MenuCallback(action="close").pack()
                ),
            ],
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def track_keyboard(
    track: Track, index: int, page: int, favorite: bool = False
) -> InlineKeyboardMarkup:
    """Build detailed track actions."""
    rows = [[InlineKeyboardButton(text="▶️ Прослушать", url=track.url)]]
    if favorite:
        rows.append(
            [
                InlineKeyboardButton(
                    text="💔 Удалить",
                    callback_data=TrackCallback(action="remove", index=index, page=page).pack(),
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text="❤️ Добавить",
                    callback_data=TrackCallback(action="add", index=index, page=page).pack(),
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="📤 Поделиться", switch_inline_query=f"{track.artist} - {track.title}"
            )
        ]
    )
    if track.download_url:
        rows.append([InlineKeyboardButton(text="⬇ Скачать", url=track.download_url)])
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text="⬇ Скачать",
                    callback_data=TrackCallback(action="download", index=index, page=page).pack(),
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="🔙 Назад", callback_data=SearchCallback(action="page", page=page).pack()
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
