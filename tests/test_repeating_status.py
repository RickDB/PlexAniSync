import configparser
from unittest.mock import MagicMock, call

from plexanisync.anilist import Anilist
from plexanisync.custom_mappings import AnilistCustomMapping
from plexanisync.graphql import AnilistSeries
from plexanisync.plexmodule import PlexSeason, PlexWatchedSeries


def _make_anilist(custom_mappings=None):
    config = configparser.ConfigParser()
    config.read_dict(
        {
            "ANILIST": {
                "username": "tester",
                "access_token": "header.payload.sig",
                "sync_ratings": "false",
                "log_failed_matches": "false",
            }
        }
    )
    graphql = MagicMock()
    graphql.sync_ratings = False
    anilist = object.__new__(Anilist)
    anilist.anilist_settings = config["ANILIST"]
    anilist.custom_mappings = custom_mappings or {}
    anilist.graphql = graphql
    return anilist, graphql


def _make_series(status="REPEATING", progress=11, episodes=13):
    return AnilistSeries(
        anilist_id=4181,
        series_type="ANIME",
        series_format="TV",
        source="VISUAL_NOVEL",
        status=status,
        media_status="FINISHED",
        progress=progress,
        season="FALL",
        episodes=episodes,
        title_english="Clannad: After Story",
        title_romaji="CLANNAD: After Story",
        title_native="",
        synonyms=[],
        started_year=2008,
        ended_year=2009,
        score=0,
    )


def _make_plex_show(watched_episodes=13):
    return PlexWatchedSeries(
        title="Clannad",
        title_sort="Clannad",
        title_original="Clannad",
        guid="plex://show/0123456789abcdef01234567",
        year=2007,
        seasons=[PlexSeason(2, 0, watched_episodes, 1, watched_episodes)],
        anilist_id=None,
        rating=0,
    )


def test_repeating_show_not_marked_completed_when_reaching_total_episodes():
    mappings = {"clannad": [AnilistCustomMapping(season=2, anime_id=4181, start=1)]}
    anilist, graphql = _make_anilist(custom_mappings=mappings)
    series = _make_series(status="REPEATING", progress=11, episodes=13)

    anilist.match_to_plex([series], [_make_plex_show(watched_episodes=13)])

    assert graphql.update_series.call_args_list == [
        call(4181, 12, "REPEATING", 0),
        call(4181, 13, "REPEATING", 0),
    ]


def test_current_show_still_marked_completed_when_reaching_total_episodes():
    mappings = {"clannad": [AnilistCustomMapping(season=2, anime_id=4181, start=1)]}
    anilist, graphql = _make_anilist(custom_mappings=mappings)
    series = _make_series(status="CURRENT", progress=11, episodes=13)

    anilist.match_to_plex([series], [_make_plex_show(watched_episodes=13)])

    graphql.update_series.assert_called_once_with(4181, 13, "COMPLETED", 0)
