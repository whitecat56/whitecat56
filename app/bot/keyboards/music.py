"""Inline keyboards for music search results."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.services.music import Track


def track_keyboard(track: Track) -> InlineKeyboardMarkup:
    """Build rich actions for a track card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="▶ Открыть", url=track.url),
                InlineKeyboardButton(text="❤️ Избранное", callback_data=f"fav:{track.key[:40]}"),
            ],
            [
                InlineKeyboardButton(
                    text="📤 Поделиться", switch_inline_query=f"{track.artist} - {track.title}"
                ),
                InlineKeyboardButton(text="🔎 Похожие", callback_data=f"sim:{track.artist[:30]}"),
            ],
        ]
    )
