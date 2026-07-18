"""Repository functions for users, favorites, history, and analytics."""

from datetime import UTC, datetime

from aiogram.types import User as TgUser
from sqlalchemy import delete, desc, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Favorite, SearchHistory, User
from app.services.music import Track


async def upsert_user(session: AsyncSession, tg_user: TgUser) -> User:
    """Create or update a Telegram user and return the ORM object."""
    now = datetime.now(UTC)
    stmt = insert(User).values(
        telegram_id=tg_user.id,
        username=tg_user.username,
        first_name=tg_user.first_name,
        last_seen_at=now,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[User.telegram_id],
        set_={"username": tg_user.username, "first_name": tg_user.first_name, "last_seen_at": now},
    ).returning(User.id)
    user_id = (await session.execute(stmt)).scalar_one()
    await session.commit()
    user = await session.get(User, user_id)
    if user is None:
        raise RuntimeError("User upsert failed")
    return user


async def add_search(session: AsyncSession, user_id: int, query: str, results_count: int) -> None:
    """Persist a normalized search query and result count."""
    session.add(
        SearchHistory(user_id=user_id, query=query.casefold().strip(), results_count=results_count)
    )
    await session.commit()


async def add_favorite(session: AsyncSession, user_id: int, track: Track) -> None:
    """Save a track to favorites idempotently."""
    stmt = insert(Favorite).values(
        user_id=user_id,
        track_key=track.key,
        title=track.title,
        artist=track.artist,
        album=track.album,
        duration_seconds=track.duration_seconds,
        source=track.source,
        url=track.url,
        download_url=track.download_url,
        cover_url=track.cover_url,
        year=track.year,
        genre=track.genre,
    )
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[Favorite.user_id, Favorite.track_key],
            set_={"created_at": func.now()},
        )
    )
    await session.commit()


async def remove_favorite(session: AsyncSession, user_id: int, track_key: str) -> None:
    """Remove a track from favorites."""
    await session.execute(
        delete(Favorite).where(Favorite.user_id == user_id, Favorite.track_key == track_key)
    )
    await session.commit()


async def stats(session: AsyncSession) -> tuple[int, int, list[tuple[str, int]]]:
    """Return total users, total searches, and top search queries."""
    users = await session.scalar(select(func.count(User.id))) or 0
    searches = await session.scalar(select(func.count(SearchHistory.id))) or 0
    top = (
        await session.execute(
            select(SearchHistory.query, func.count(SearchHistory.id).label("cnt"))
            .group_by(SearchHistory.query)
            .order_by(desc("cnt"))
            .limit(10)
        )
    ).all()
    return users, searches, [(row[0], row[1]) for row in top]


async def recent_history(session: AsyncSession, user_id: int, limit: int = 10) -> list[str]:
    """Return a user's recent search queries."""
    rows = (
        (
            await session.execute(
                select(SearchHistory.query)
                .where(SearchHistory.user_id == user_id)
                .order_by(SearchHistory.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def favorites(session: AsyncSession, user_id: int, limit: int = 10) -> list[Favorite]:
    """Return a user's saved favorites."""
    return list(
        (
            await session.execute(
                select(Favorite)
                .where(Favorite.user_id == user_id)
                .order_by(Favorite.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )


async def profile_stats(session: AsyncSession, user_id: int) -> tuple[int, int]:
    """Return number of searches and favorites for a user."""
    searches = (
        await session.scalar(
            select(func.count(SearchHistory.id)).where(SearchHistory.user_id == user_id)
        )
        or 0
    )
    favs = (
        await session.scalar(select(func.count(Favorite.id)).where(Favorite.user_id == user_id))
        or 0
    )
    return searches, favs
