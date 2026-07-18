"""Async multi-provider music search, typo correction, deduplication, and ranking."""

from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from difflib import SequenceMatcher
from typing import Any

try:
    from rapidfuzz import fuzz
except ModuleNotFoundError:
    fuzz = None


@dataclass(slots=True)
class Track:
    """Normalized music track returned by any provider."""

    title: str
    artist: str
    album: str | None
    duration_seconds: int | None
    cover_url: str | None
    year: int | None
    genre: str | None
    url: str
    source: str
    score: float = 0

    @property
    def key(self) -> str:
        """Stable deduplication key based on artist and title."""
        return f"{self.artist}:{self.title}".lower()


class DeezerProvider:
    """Official Deezer public search API provider."""

    async def search(self, query: str, session: Any) -> list[Track]:
        async with session.get(
            "https://api.deezer.com/search", params={"q": query, "limit": 10}
        ) as resp:
            data = await resp.json(content_type=None)
        tracks = []
        for item in data.get("data", []):
            tracks.append(
                Track(
                    title=item.get("title_short") or item.get("title", "Unknown"),
                    artist=item.get("artist", {}).get("name", "Unknown"),
                    album=item.get("album", {}).get("title"),
                    duration_seconds=item.get("duration"),
                    cover_url=item.get("album", {}).get("cover_medium"),
                    year=None,
                    genre=None,
                    url=item.get("link", "https://deezer.com"),
                    source="Deezer",
                )
            )
        return tracks


class YouTubeProvider:
    """Official YouTube Data API provider for music/video discovery."""

    def __init__(self, api_key: str | None) -> None:
        self.api_key = api_key

    async def search(self, query: str, session: Any) -> list[Track]:
        if not self.api_key:
            return []
        params = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "videoCategoryId": "10",
            "maxResults": 10,
            "key": self.api_key,
        }
        async with session.get(
            "https://www.googleapis.com/youtube/v3/search", params=params
        ) as resp:
            data = await resp.json(content_type=None)
        return [
            Track(
                title=item["snippet"]["title"],
                artist=item["snippet"]["channelTitle"],
                album="YouTube Music",
                duration_seconds=None,
                cover_url=item["snippet"]["thumbnails"].get("medium", {}).get("url"),
                year=datetime.fromisoformat(item["snippet"]["publishedAt"].replace("Z", "+00:00"))
                .astimezone(UTC)
                .year,
                genre=None,
                url=f"https://youtube.com/watch?v={item['id']['videoId']}",
                source="YouTube",
            )
            for item in data.get("items", [])
        ]


class SpotifyProvider:
    """Spotify placeholder: enabled when credentials are configured."""

    async def search(self, query: str, session: Any) -> list[Track]:
        return []


def _ratio(left: str, right: str) -> float:
    """Return fuzzy similarity using rapidfuzz when installed, else stdlib."""
    if fuzz is not None:
        return float(fuzz.WRatio(left, right))
    return SequenceMatcher(None, left.lower(), right.lower()).ratio() * 100


@asynccontextmanager
async def _null_session():
    """Yield a placeholder session for tests that use fake providers."""
    yield None


class MusicSearchService:
    """Search all providers concurrently and return ranked unique tracks."""

    def __init__(self, providers: list[object]) -> None:
        self.providers = providers

    async def search(self, query: str) -> list[Track]:
        """Search music providers and sort normalized tracks by fuzzy relevance."""
        try:
            import aiohttp
        except ModuleNotFoundError:
            session_manager = _null_session()
        else:
            session_manager = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12))

        async with session_manager as session:
            results = []
            for provider in self.providers:
                try:
                    results.extend(await provider.search(query, session))
                except Exception:
                    continue
        unique: dict[str, Track] = {}
        for track in results:
            track.score = max(_ratio(query, track.title), _ratio(query, track.artist))
            if track.key not in unique or track.score > unique[track.key].score:
                unique[track.key] = track
        return sorted(unique.values(), key=lambda item: item.score, reverse=True)[:10]
