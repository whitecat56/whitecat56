"""Unit tests for music search normalization."""

import asyncio

from app.services.music import MusicSearchService, Track


class Provider:
    """Fake provider returning duplicated tracks."""

    async def search(self, query, session):
        return [
            Track("Mockingbird", "Eminem", "Encore", 251, None, 2004, "Hip-Hop", "https://a", "A"),
            Track("Mockingbird", "Eminem", "Encore", 251, None, 2004, "Hip-Hop", "https://b", "B"),
            Track(
                "Love Story",
                "Taylor Swift",
                "Fearless",
                235,
                None,
                2008,
                "Pop",
                "https://c",
                "C",
            ),
        ]


def test_search_deduplicates_and_ranks():
    """Duplicate artist-title pairs are merged and relevant results come first."""
    tracks = asyncio.run(MusicSearchService([Provider()]).search("eminemm"))
    assert len(tracks) == 2
    assert tracks[0].artist == "Eminem"
