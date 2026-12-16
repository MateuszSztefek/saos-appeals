from datetime import date, timedelta

import pytest

from saos_appeals.data import source_list as sl

ANSWER = """<judgements total="13" results="2" offset="0" limit="2">
   <judgement>
      <id>152000000000503_I_ACa_001027_2023_Uz_2026-12-16_001</id>
      <signature>I ACa 1027/23</signature>
      <date>2026-12-16 01:00:00.0 CET</date>
      <publicationDate>2026-06-25 18:40:23.0 CEST</publicationDate>
      <lastUpdate>2026-06-25 16:10:16.0 CEST</lastUpdate>
      <courtId>15200000</courtId>
      <departmentId>503</departmentId>
      <type>SENTENCE, REASON</type>
      <excerpt>sygn. akt I ACa 1027/23 WYROK &amp; uzasadnienie</excerpt>
   </judgement>
   <judgement>
      <id>155515400000503_I_C_000383_2026_Uz_2026-12-01_001</id>
      <signature>I C 383/26</signature>
      <date>2026-12-01 01:00:00.0 CET</date>
      <publicationDate>2026-12-09 17:40:09.0 CET</publicationDate>
      <courtId>15551540</courtId>
      <departmentId>503</departmentId>
      <type>REASON</type>
   </judgement>
</judgements>"""


def test_parse_page_reads_total_and_trims_dates():
    page = sl.parse_page(ANSWER)
    assert page.total == 13
    assert page.rows[0] == {
        "id": "152000000000503_I_ACa_001027_2023_Uz_2026-12-16_001",
        "signature": "I ACa 1027/23",
        "judgment_date": "2026-12-16",
        "publication_date": "2026-06-25 18:40:23",
        "last_update": "2026-06-25 16:10:16",
        "court_id": "15200000",
        "department_id": "503",
        "type": "SENTENCE, REASON",
    }
    assert page.rows[1]["last_update"] == ""


def test_parse_page_rejects_an_answer_without_a_total():
    with pytest.raises(ValueError):
        sl.parse_page("<html>Service unavailable</html>")


def test_windows_cover_every_date_exactly_once():
    ws = sl.windows(date(2026, 12, 16))
    assert ws[0].start == "0001-01-01" and ws[-1].end == "9999-12-31"
    for earlier, later in zip(ws, ws[1:], strict=False):
        gap = date.fromisoformat(later.start) - date.fromisoformat(earlier.end)
        assert gap == timedelta(days=1)
    assert sl.Window("2024-02-01", "2024-02-29") in ws
    assert len(ws) == 1 + 12 + 15 * 12 + 1


def _rows(ids):
    return [{"id": i, "signature": f"I C {i}/20"} for i in ids]


def _fake_api(pages_by_call):
    """A fetch function answering successive calls from ``pages_by_call``."""
    calls = iter(pages_by_call)
    seen = []

    def fetch(window, offset):
        seen.append((window, offset))
        return next(calls)

    fetch.seen = seen
    return fetch


WINDOW = sl.Window("2020-01-01", "2020-01-31")


def test_fetch_window_pages_until_a_short_page(monkeypatch):
    monkeypatch.setattr(sl, "PAGE_SIZE", 2)
    fetch = _fake_api([sl.Page(3, _rows("ab")), sl.Page(3, _rows("c"))])
    total, rows = sl.fetch_window(fetch, WINDOW)
    assert total == 3
    assert [r["id"] for r in rows] == ["a", "b", "c"]
    assert {r["window"] for r in rows} == {"2020-01-01"}
    assert [offset for _, offset in fetch.seen] == [0, 2]


def test_fetch_window_fetches_again_when_rows_do_not_match_the_total(monkeypatch):
    monkeypatch.setattr(sl, "PAGE_SIZE", 2)
    fetch = _fake_api(
        [
            sl.Page(3, _rows("ab")),
            sl.Page(3, []),  # an empty answer where one more entry was promised
            sl.Page(3, _rows("ab")),
            sl.Page(3, _rows("c")),
        ]
    )
    total, rows = sl.fetch_window(fetch, WINDOW)
    assert (total, len(rows)) == (3, 3)


def test_fetch_window_gives_up_on_a_window_that_stays_incomplete():
    fetch = _fake_api([sl.Page(5, _rows("ab"))] * 3)
    with pytest.raises(sl.IncompleteWindowError, match="2020-01-01_2020-01-31"):
        sl.fetch_window(fetch, WINDOW)


def test_fetch_window_rejects_repeated_identifiers():
    fetch = _fake_api([sl.Page(2, _rows("aa"))] * 3)
    with pytest.raises(sl.IncompleteWindowError):
        sl.fetch_window(fetch, WINDOW)


def test_download_assembles_windows_and_resumes(tmp_path, monkeypatch):
    two = [sl.Window("0001-01-01", "2019-12-31"), sl.Window("2020-01-01", "9999-12-31")]
    monkeypatch.setattr(sl, "windows", lambda today: two)
    parts = tmp_path / "judgment-ids-2026-12-16.parts"
    parts.mkdir()
    done = [dict.fromkeys(sl.COLUMNS, "") | {"id": "old", "window": "0001-01-01"}]
    sl._write_rows(parts / f"{two[0].name}.csv", done)

    def fetch(window, offset):
        if window is None:
            return sl.Page(2, [])
        assert window == two[1], "a finished window must not be fetched again"
        return sl.Page(1, [dict.fromkeys(sl.COLUMNS[:-1], "") | {"id": "new"}])

    meta = sl.download(fetch, tmp_path, "2026-12-16", date(2026, 12, 16))
    rows = sl._read_rows(tmp_path / "judgment-ids-2026-12-16.csv")
    assert [r["id"] for r in rows] == ["old", "new"]
    assert meta["rows"] == meta["total_without_date_filter"] == 2
    assert [w["rows"] for w in meta["windows"]] == [1, 1]
    assert not parts.exists()
    assert (tmp_path / "judgment-ids-2026-12-16.json").exists()
