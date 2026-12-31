"""Parsing of Spotify privacy-export uploads (pure, no DB)."""

import io

import pytest

from app.imports import parse
from app.imports.parse import ImportFormatError, classify_name, parse_ts, parse_uploads
from tests.imports.conftest import as_json, basic, ext, make_zip

T1 = "spotify:track:aaa"
T2 = "spotify:track:bbb"


def up(*files: tuple[str, bytes]) -> list[tuple[str, io.BytesIO]]:
    return [(name, io.BytesIO(data)) for name, data in files]


def ms(iso: str) -> int:
    ts = parse_ts(iso)
    assert ts is not None
    return ts


def test_parse_ts_formats() -> None:
    assert parse_ts("1970-01-01T00:00:01Z") == 1000
    assert parse_ts("1970-01-01 00:01") == 60_000  # basic format: minutes, UTC
    assert parse_ts("1970-01-01T01:00:00+01:00") == 0
    assert parse_ts("yesterday") is None and parse_ts(None) is None


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Spotify Extended Streaming History/Streaming_History_Audio_2019-2021_0.json", "extended"),
        ("MyData/endsong_3.json", "extended"),
        ("MyData/StreamingHistory_music_0.json", "basic"),
        ("MyData/StreamingHistory0.json", "basic"),
        ("Spotify Extended Streaming History/Streaming_History_Video_2020-2024.json", "ignored"),
        ("MyData/StreamingHistory_podcast_0.json", "ignored"),
        ("MyData/Playlist1.json", None),
        ("MyData/Userdata.json", None),
    ],
)
def test_classify_name(name: str, kind: str | None) -> None:
    assert classify_name(name) == kind


def test_extended_filters_non_music_and_short_streams() -> None:
    entries = [
        ext("2024-01-01T10:00:00Z", T1),
        ext("2024-01-01T10:05:00Z", T2, ms=29_999),  # below threshold
        ext("2024-01-01T10:06:00Z", T2, ms=30_000),  # exactly the threshold counts
        ext(
            "2024-01-01T11:00:00Z",
            None,
            episode_name="Ep 1",
            episode_show_name="Show",
            spotify_episode_uri="spotify:episode:e1",
        ),
        ext(
            "2024-01-01T12:00:00Z",
            None,
            audiobook_title="Book",
            audiobook_uri="spotify:audiobook:b",
        ),
        ext("2024-01-01T13:00:00Z", None),  # no uri, no names
        ext(  # no uri but identifiable by name -> resolvable via search
            "2024-01-01T14:00:00Z",
            None,
            master_metadata_track_name="Local",
            master_metadata_album_artist_name="Someone",
        ),
        ext("not-a-date", T1),
    ]
    result = parse_uploads(up(("Streaming_History_Audio_2024.json", as_json(entries))))
    assert result.kind == "extended"
    assert result.entries == 8
    assert result.records == [
        (ms("2024-01-01T10:00:00Z"), T1, "Name aaa", "Artist of aaa"),
        (ms("2024-01-01T10:06:00Z"), T2, "Name bbb", "Artist of bbb"),
        (ms("2024-01-01T14:00:00Z"), None, "Local", "Someone"),
    ]
    assert (result.skipped_short, result.skipped_non_music, result.skipped_invalid) == (1, 3, 1)


def test_basic_format_has_no_uris() -> None:
    entries = [
        basic("2023-02-01 08:00", "Band", "Song A"),
        basic("2023-02-01 08:04", "Band", "Song B", ms=12_000),
        basic("2023-02-01 08:09", "Band", "Song A"),
    ]
    result = parse_uploads(up(("StreamingHistory_music_0.json", as_json(entries))))
    assert result.kind == "basic"
    assert result.records == [
        (ms("2023-02-01 08:00"), None, "Song A", "Band"),
        (ms("2023-02-01 08:09"), None, "Song A", "Band"),
    ]
    assert result.skipped_short == 1
    assert result.first_ts == ms("2023-02-01 08:00") and result.last_ts == ms("2023-02-01 08:09")


def test_zip_with_nested_folders_prefers_extended() -> None:
    audio = as_json([ext("2022-01-01T00:00:00Z", T1), ext("2021-01-01T00:00:00Z", T2)])
    older = as_json([ext("2020-01-01T00:00:00Z", T1)])
    blob = make_zip(
        {
            "Spotify Extended Streaming History/Streaming_History_Audio_2021-2022_1.json": audio,
            "Spotify Extended Streaming History/sub/endsong_0.json": older,
            "Spotify Extended Streaming History/Streaming_History_Video_2021.json": b"[{}]",
            "Spotify Extended Streaming History/ReadMeFirst_ExtendedStreamingHistory.pdf": b"%PDF",
            "MyData/StreamingHistory_music_0.json": as_json([basic("2022-01-01 00:00", "A", "B")]),
            "MyData/Playlist1.json": b'{"playlists": []}',
        }
    )
    result = parse_uploads(up(("my_spotify_data.zip", blob)))
    assert result.kind == "extended"
    assert [r[1] for r in result.records] == [T1, T2, T1]  # sorted by time
    assert len(result.files) == 2
    assert sorted(result.ignored_files) == [
        "MyData/StreamingHistory_music_0.json",
        "Spotify Extended Streaming History/Streaming_History_Video_2021.json",
    ]


def test_zip_member_names_are_only_matched_never_extracted(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    blob = make_zip(
        {"../../evil/Streaming_History_Audio_x.json": as_json([ext("2022-01-01T00:00:00Z", T1)])}
    )
    result = parse_uploads(up(("x.zip", blob)))
    assert len(result.records) == 1
    assert list(tmp_path.iterdir()) == [] and not (tmp_path.parent.parent / "evil").exists()


def test_zip_bomb_guard(monkeypatch) -> None:
    monkeypatch.setattr(parse, "MAX_MEMBER_BYTES", 1000)
    big = as_json([ext("2022-01-01T00:00:00Z", T1)] * 50)  # compresses to almost nothing
    with pytest.raises(ImportFormatError, match="too large"):
        parse_uploads(up(("x.zip", make_zip({"Streaming_History_Audio_0.json": big}))))


def test_total_budget_guard(monkeypatch) -> None:
    monkeypatch.setattr(parse, "MAX_TOTAL_BYTES", 1500)
    data = as_json([ext("2022-01-01T00:00:00Z", T1)] * 2)
    blob = make_zip({f"Streaming_History_Audio_{i}.json": data for i in range(5)})
    with pytest.raises(ImportFormatError, match="too large"):
        parse_uploads(up(("x.zip", blob)))


def test_duplicates_within_upload() -> None:
    a = as_json([ext("2022-01-01T00:00:00Z", T1), ext("2022-01-01T00:10:00Z", T2)])
    b = as_json([ext("2022-01-01T00:10:00Z", T2), ext("2022-01-01T00:20:00Z", T2)])
    result = parse_uploads(
        up(("Streaming_History_Audio_0.json", a), ("Streaming_History_Audio_1.json", b))
    )
    assert len(result.records) == 3 and result.duplicates == 1


def test_plain_json_upload_is_detected_by_content() -> None:
    result = parse_uploads(up(("history.json", as_json([basic("2022-01-01 00:00", "A", "B")]))))
    assert result.kind == "basic" and len(result.records) == 1


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ((("Streaming_History_Audio_0.json", b'[{"ts": '),), "invalid JSON"),
        ((("Streaming_History_Audio_0.json", b'{"a": 1}'),), "expected a JSON list"),
        ((("Streaming_History_Audio_0.json", b'[{"foo": 1}]'),), "not a Spotify streaming"),
        ((("x.zip", make_zip({"MyData/Userdata.json": b"{}"})),), "No streaming history"),
        ((("x.zip", b"PK\x03\x04garbage"),), "not a valid zip"),
    ],
)
def test_malformed_uploads(files: tuple[tuple[str, bytes], ...], message: str) -> None:
    with pytest.raises(ImportFormatError, match=message):
        parse_uploads(up(*files))
