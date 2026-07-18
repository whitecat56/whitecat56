"""Typed callback payloads for all interactive bot screens."""

from aiogram.filters.callback_data import CallbackData


class MenuCallback(CallbackData, prefix="menu"):
    action: str


class SearchCallback(CallbackData, prefix="search"):
    action: str
    page: int = 0
    index: int = 0


class TrackCallback(CallbackData, prefix="track"):
    action: str
    index: int
    page: int = 0
