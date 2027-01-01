import configparser
from unittest.mock import MagicMock

import pytest

from plexanisync.anilist import Anilist
from plexanisync.custom_mappings import AnilistCustomMapping
from plexanisync.graphql import AnilistSeries
from plexanisync.plexmodule import PlexSeason, PlexWatchedSeries


def _make_anilist(sync_ratings=True, custom_mappings=None):
    config = configparser.ConfigParser()
    config.read_dict(
        {
            "ANILIST": {
                "username": "tester",
                "access_token": "header.payload.sig",
                "sync_ratings": str(sync_ratings).lower(),
                "log_failed_matches": "false",
            }
        }
    )
    graphql = MagicMock()
    graphql.sync_ratings = sync_ratings
    anilist = object.__new__(Anilist)
    anilist.anilist_settings = config["ANILIST"]
    anilist.custom_mappings = custom_mappings or {}
    anilist.graphql = graphql
    return anilist, graphql


def _make_series(
    anilist_id=12345,
    progress=12,
    episodes=12,
    status="COMPLETED",
    score=60,
):
    return AnilistSeries(
        anilist_id=anilist_id,
        series_type="ANIME",
        series_format="TV",
        source="MANGA",
        status=status,
        media_status="FINISHED",
        progress=progress,
        season="SPRING",
        episodes=episodes,
        title_english="Example Show",
        title_romaji="Example Show",
        title_native="",
        synonyms=[],
        started_year=2024,
        ended_year=2024,
        score=score,
    )


def _make_plex_show(watched_episodes=12, rating=90, anilist_id=None, title="Example Show"):
    return PlexWatchedSeries(
        title=title,
        title_sort=title,
        title_original=title,
        guid="plex://show/0123456789abcdef01234567",
        year=2024,
        seasons=[PlexSeason(1, rating, watched_episodes, 1, 12)],
        anilist_id=anilist_id,
        rating=rating,
    )


@pytest.mark.parametrize("anilist_progress", [12, 15])
def test_custom_mapped_rating_updates_when_progress_not_behind(anilist_progress):
    mappings = {
        "example show": [AnilistCustomMapping(season=1, anime_id=12345, start=1)]
    }
    anilist, graphql = _make_anilist(sync_ratings=True, custom_mappings=mappings)
    series = _make_series(progress=anilist_progress, score=60)
    plex_show = _make_plex_show(watched_episodes=12, rating=90)

    anilist.match_to_plex([series], [plex_show])

    graphql.update_score.assert_called_once_with(12345, 90)
    graphql.update_series.assert_not_called()


def test_custom_mapped_rating_skipped_when_sync_ratings_disabled():
    mappings = {
        "example show": [AnilistCustomMapping(season=1, anime_id=12345, start=1)]
    }
    anilist, graphql = _make_anilist(sync_ratings=False, custom_mappings=mappings)
    series = _make_series(progress=12, score=60)
    plex_show = _make_plex_show(watched_episodes=12, rating=90)

    anilist.match_to_plex([series], [plex_show])

    graphql.update_score.assert_not_called()


def test_custom_mapped_rating_skipped_when_score_matches_or_unrated():
    mappings = {
        "example show": [AnilistCustomMapping(season=1, anime_id=12345, start=1)]
    }
    anilist, graphql = _make_anilist(sync_ratings=True, custom_mappings=mappings)
    series = _make_series(progress=12, score=80)

    anilist.match_to_plex([series], [_make_plex_show(watched_episodes=12, rating=80)])
    anilist.match_to_plex([series], [_make_plex_show(watched_episodes=12, rating=0)])

    graphql.update_score.assert_not_called()
