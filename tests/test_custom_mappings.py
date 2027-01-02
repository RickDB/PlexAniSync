from typing import Dict, List

import pytest
from plexanisync import custom_mappings
from plexanisync.custom_mappings import AnilistCustomMapping
import logging
import tempfile

LOGGER = logging.getLogger(__name__)


def test_file_doesnt_exist(caplog):
    result: Dict[str, List[AnilistCustomMapping]]

    with caplog.at_level(logging.INFO):
        result = custom_mappings.read_custom_mappings("non_existent_file.yaml")
    assert result == {}
    assert "Custom map file not found: non_existent_file.yaml" in caplog.text


def test_broken_yaml_exits(caplog):
    result: Dict[str, List[AnilistCustomMapping]] = {}

    f = tempfile.NamedTemporaryFile(delete=False, mode="w+", encoding="utf-8")
    f.write("invalid_yaml_content...")

    with caplog.at_level(logging.INFO):
        with pytest.raises(SystemExit) as pytest_wrapped_e:
            result = custom_mappings.read_custom_mappings(f.name)

    assert pytest_wrapped_e.type is SystemExit
    assert pytest_wrapped_e.value.code == 1

    assert result == {}
    assert "Custom Mappings validation failed!" in caplog.text


def test_example_mapping(caplog):
    result: Dict[str, List[AnilistCustomMapping]]

    with caplog.at_level(logging.INFO):
        result = custom_mappings.read_custom_mappings("./custom_mappings.yaml.example")
    print(result.keys())
    re_zero_name = "Re:ZERO -Starting Life in Another World-".lower()
    assert re_zero_name in result

    re_zero: List[AnilistCustomMapping] = result[re_zero_name]
    assert len(re_zero) >= 2
    assert re_zero[0].anime_id == 108632
    assert re_zero[0].start == 1
    assert re_zero[1].anime_id == 119661
    assert re_zero[1].start == 14


def test_local_mapping_overrides_multiple_remote_guids(monkeypatch, tmp_path):
    tmdb_guid = "plex://show/aaaaaaaaaaaaaaaaaaaaaaaa"
    tvdb_guid = "plex://show/bbbbbbbbbbbbbbbbbbbbbbbb"
    remote_tmdb = f"""
entries:
  - title: "Example Show"
    guid: "{tmdb_guid}"
    seasons:
      - season: 1
        anilist-id: 100
"""
    remote_tvdb = f"""
entries:
  - title: "Example Show"
    guid: "{tvdb_guid}"
    seasons:
      - season: 1
        anilist-id: 200
"""
    local_yaml = """
remote-urls:
  - https://example.com/tmdb.yaml
  - https://example.com/tvdb.yaml
entries:
  - title: "Example Show"
    seasons:
      - season: 1
        anilist-id: 300
"""
    monkeypatch.setattr(
        custom_mappings,
        "__get_custom_mapping_remote",
        lambda _: [("tmdb.yaml", remote_tmdb), ("tvdb.yaml", remote_tvdb)],
    )

    local_path = tmp_path / "custom_mappings.yaml"
    local_path.write_text(local_yaml, encoding="utf-8")

    result = custom_mappings.read_custom_mappings(str(local_path))
    assert tmdb_guid not in result
    assert tvdb_guid not in result
    assert result["example show"] == [AnilistCustomMapping(1, 300, 1)]


def test_retrieve_season_mappings_falls_back_to_title_when_guid_lacks_season():
    from plexanisync.anilist import Anilist

    anilist = Anilist.__new__(Anilist)
    anilist.custom_mappings = {
        "plex://show/5d9c07f04eefaa001f5d1ab7": [AnilistCustomMapping(5, 131942, 1)],
        "jojo's bizarre adventure": [AnilistCustomMapping(6, 210482, 2)],
    }

    retrieve = anilist._Anilist__retrieve_season_mappings  # pylint: disable=no-member,protected-access
    assert retrieve("JoJo's Bizarre Adventure", "plex://show/5d9c07f04eefaa001f5d1ab7", 6) == [
        AnilistCustomMapping(6, 210482, 2)
    ]
    assert retrieve("JoJo's Bizarre Adventure", "plex://show/5d9c07f04eefaa001f5d1ab7", 5) == [
        AnilistCustomMapping(5, 131942, 1)
    ]


def test_retrieve_season_mappings_rejects_different_explicit_guid_on_title():
    from plexanisync.anilist import Anilist

    guid_a = "plex://show/aaaaaaaaaaaaaaaaaaaaaaaa"
    guid_b = "plex://show/bbbbbbbbbbbbbbbbbbbbbbbb"
    anilist = Anilist.__new__(Anilist)
    anilist.custom_mappings = {
        guid_a: [AnilistCustomMapping(1, 100, 1, guid_a)],
        guid_b: [AnilistCustomMapping(2, 200, 1, guid_b)],
        "shared show": [AnilistCustomMapping(2, 200, 1, guid_b)],
    }

    retrieve = anilist._Anilist__retrieve_season_mappings  # pylint: disable=no-member,protected-access
    assert retrieve("Shared Show", guid_a, 2) == []
    assert retrieve("Shared Show", guid_b, 2) == [AnilistCustomMapping(2, 200, 1, guid_b)]


def test_guidless_title_override_preserves_newer_local_guid_mapping(monkeypatch, tmp_path):
    guid_1 = "plex://show/111111111111111111111111"
    guid_2 = "plex://show/222222222222222222222222"
    remote_yaml = f"""
entries:
  - title: "Shared Show"
    guid: "{guid_1}"
    seasons:
      - season: 1
        anilist-id: 100
  - title: "Shared Show"
    guid: "{guid_2}"
    seasons:
      - season: 1
        anilist-id: 200
"""
    local_yaml = f"""
remote-urls:
  - https://example.com/remote.yaml
entries:
  - title: "Readable GUID Label"
    guid: "{guid_1}"
    seasons:
      - season: 1
        anilist-id: 400
  - title: "Shared Show"
    seasons:
      - season: 1
        anilist-id: 300
"""
    monkeypatch.setattr(
        custom_mappings,
        "__get_custom_mapping_remote",
        lambda _: [("remote.yaml", remote_yaml)],
    )
    local_path = tmp_path / "custom_mappings.yaml"
    local_path.write_text(local_yaml, encoding="utf-8")

    result = custom_mappings.read_custom_mappings(str(local_path))
    assert result[guid_1] == [AnilistCustomMapping(1, 400, 1, guid_1)]
    assert guid_2 not in result
    assert result["shared show"] == [AnilistCustomMapping(1, 300, 1)]


def test_local_guidless_override_removes_superseding_remote_guid_mapping(monkeypatch, tmp_path):
    guid = "plex://show/111111111111111111111111"
    remote_a = f"""
entries:
  - title: "Shared Show"
    guid: "{guid}"
    seasons:
      - season: 1
        anilist-id: 100
"""
    remote_b = f"""
entries:
  - title: "Alternative Show Title"
    guid: "{guid}"
    seasons:
      - season: 1
        anilist-id: 400
"""
    local_yaml = """
remote-urls:
  - https://example.com/remote_a.yaml
  - https://example.com/remote_b.yaml
entries:
  - title: "Shared Show"
    seasons:
      - season: 1
        anilist-id: 300
"""
    monkeypatch.setattr(
        custom_mappings,
        "__get_custom_mapping_remote",
        lambda _: [("remote_a.yaml", remote_a), ("remote_b.yaml", remote_b)],
    )
    local_path = tmp_path / "custom_mappings.yaml"
    local_path.write_text(local_yaml, encoding="utf-8")

    result = custom_mappings.read_custom_mappings(str(local_path))
    assert guid not in result
    assert result["shared show"] == [AnilistCustomMapping(1, 300, 1)]


def test_retrieve_season_mappings_allows_legacy_agent_guid_on_title_fallback():
    from plexanisync.anilist import Anilist

    guid_plex = "plex://show/bbbbbbbbbbbbbbbbbbbbbbbb"
    legacy_guid = "com.plexapp.agents.thetvdb://12345"
    anilist = Anilist.__new__(Anilist)
    anilist.custom_mappings = {
        guid_plex: [AnilistCustomMapping(2, 200, 1, guid_plex)],
        "shared show": [AnilistCustomMapping(2, 200, 1, guid_plex)],
    }

    retrieve = anilist._Anilist__retrieve_season_mappings  # pylint: disable=no-member,protected-access
    assert retrieve("Shared Show", legacy_guid, 2) == [
        AnilistCustomMapping(2, 200, 1, guid_plex)
    ]


def test_local_guidless_override_after_remote_guidless_removes_remote_guid(monkeypatch, tmp_path):
    guid = "plex://show/111111111111111111111111"
    remote_yaml = f"""
entries:
  - title: "Shared Show"
    guid: "{guid}"
    seasons:
      - season: 1
        anilist-id: 100
  - title: "Shared Show"
    seasons:
      - season: 1
        anilist-id: 200
  - title: "Alternative Show Title"
    guid: "{guid}"
    seasons:
      - season: 1
        anilist-id: 400
"""
    local_yaml = """
remote-urls:
  - https://example.com/remote.yaml
entries:
  - title: "Shared Show"
    seasons:
      - season: 1
        anilist-id: 300
"""
    monkeypatch.setattr(
        custom_mappings,
        "__get_custom_mapping_remote",
        lambda _: [("remote.yaml", remote_yaml)],
    )
    local_path = tmp_path / "custom_mappings.yaml"
    local_path.write_text(local_yaml, encoding="utf-8")

    result = custom_mappings.read_custom_mappings(str(local_path))
    assert guid not in result
    assert result["shared show"] == [AnilistCustomMapping(1, 300, 1)]
