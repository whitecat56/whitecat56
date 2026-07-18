"""Async multi-provider music search, cache, typo correction, deduplication, and ranking."""

from __future__ import annotations

import base64
import json
from dataclasses import asdict, dataclass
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
    download_url: str | None = None
    score: float = 0

    @property
    def key(self) -> str:
        """Stable deduplication key based on case-insensitive artist and title."""
        return f"{self.artist}:{self.title}".casefold()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Track:
        """Restore a track from cached JSON."""
        return cls(**data)


class DeezerProvider:
    """Official Deezer public search API provider."""

    async def search(self, query: str, session: Any) -> list[Track]:
        async with session.get(
            "https://api.deezer.com/search", params={"q": query, "limit": 30}
        ) as resp:
            data = await resp.json(content_type=None)
        return [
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
                download_url=item.get("preview"),
            )
            for item in data.get("data", [])
        ]


class YouTubeProvider:
    """Official YouTube Data API provider for music discovery."""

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
            "maxResults": 25,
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
    """Official Spotify Web API provider using Client Credentials flow."""

    def __init__(self, client_id: str | None, client_secret: str | None) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self._token: str | None = None

    async def _access_token(self, session: Any) -> str | None:
        if self._token:
            return self._token
        if not self.client_id or not self.client_secret:
            return None
        auth = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        async with session.post(
            "https://accounts.spotify.com/api/token",
            data={"grant_type": "client_credentials"},
            headers={"Authorization": f"Basic {auth}"},
        ) as resp:
            if resp.status >= 400:
                return None
            data = await resp.json()
        self._token = data.get("access_token")
        return self._token

    async def search(self, query: str, session: Any) -> list[Track]:
        token = await self._access_token(session)
        if not token:
            return []
        async with session.get(
            "https://api.spotify.com/v1/search",
            params={"q": query, "type": "track", "limit": 30, "market": "US"},
            headers={"Authorization": f"Bearer {token}"},
        ) as resp:
            data = await resp.json(content_type=None)
        tracks = []
        for item in data.get("tracks", {}).get("items", []):
            album = item.get("album", {})
            release_date = album.get("release_date") or ""
            tracks.append(
                Track(
                    title=item.get("name", "Unknown"),
                    artist=", ".join(artist["name"] for artist in item.get("artists", [])),
                    album=album.get("name"),
                    duration_seconds=int(item.get("duration_ms", 0) / 1000) or None,
                    cover_url=(album.get("images") or [{}])[0].get("url"),
                    year=int(release_date[:4]) if release_date[:4].isdigit() else None,
                    genre=None,
                    url=item.get("external_urls", {}).get("spotify", "https://open.spotify.com"),
                    source="Spotify",
                )
            )
        return tracks


class MusicSearchService:
    """Search providers concurrently, cache results, and return ranked unique tracks."""

    def __init__(
        self, providers: list[object], redis: Any | None = None, cache_ttl: int = 900
    ) -> None:
        self.providers = providers
        self.redis = redis or _NullRedis()
        self.cache_ttl = cache_ttl

    async def search(self, query: str) -> list[Track]:
        """Search music providers and sort normalized tracks by fuzzy relevance."""
        normalized = query.casefold().strip()
        cache_key = f"music:search:{normalized}"
        cached = await self.redis.get(cache_key)
        if cached:
            return [Track.from_dict(item) for item in json.loads(cached)]
        try:
            import aiohttp
        except ModuleNotFoundError:
            provider_results = await _safe_gather(
                [provider.search(normalized, None) for provider in self.providers]
            )
        else:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as session:
                tasks = [provider.search(normalized, session) for provider in self.providers]
                provider_results = await _safe_gather(tasks)
        unique: dict[str, Track] = {}
        for track in [item for group in provider_results for item in group]:
            track.score = max(_ratio(normalized, track.title), _ratio(normalized, track.artist))
            if track.key not in unique or track.score > unique[track.key].score:
                unique[track.key] = track
        tracks = sorted(unique.values(), key=lambda item: item.score, reverse=True)[:50]
        await self.redis.set(
            cache_key, json.dumps([asdict(track) for track in tracks]), ex=self.cache_ttl
        )
        return tracks

    async def new_releases(self) -> list[Track]:
        """Return current popular releases from Deezer chart with shared caching."""
        cache_key = "music:new_releases"
        cached = await self.redis.get(cache_key)
        if cached:
            return [Track.from_dict(item) for item in json.loads(cached)]
        import aiohttp

        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as session:
            async with session.get(
                "https://api.deezer.com/chart/0/tracks", params={"limit": 30}
            ) as resp:
                data = await resp.json(content_type=None)
        tracks = [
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
                download_url=item.get("preview"),
            )
            for item in data.get("data", [])
        ]
        await self.redis.set(cache_key, json.dumps([asdict(track) for track in tracks]), ex=1800)
        return tracks


async def _safe_gather(tasks: list[Any]) -> list[list[Track]]:
    """Gather provider tasks and ignore failed providers without breaking UX."""
    import asyncio

    results = await asyncio.gather(*tasks, return_exceptions=True)
    return [result for result in results if isinstance(result, list)]


def _ratio(left: str, right: str) -> float:
    """Return case-insensitive fuzzy similarity using RapidFuzz when installed."""
    if fuzz is not None:
        return float(fuzz.WRatio(left, right.casefold()))
    return SequenceMatcher(None, left.casefold(), right.casefold()).ratio() * 100


class _NullRedis:
    """In-memory-free async cache facade for unit tests without Redis."""

    async def get(self, key: str) -> None:
        return None

    async def set(self, key: str, value: str, ex: int) -> None:
        return None
