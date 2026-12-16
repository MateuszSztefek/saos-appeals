"""Download the list of judgments published on the Ministry of Justice court portal.

The portal (Portal Orzeczeń Sądów Powszechnych) is the source SAOS imports common
court judgments from. Its API lists every published judgment with its identifier,
case signature, dates, court, department and document type; the texts are not
needed for the source-quality report and are not downloaded.

The API returns at most 5,000 entries per request, so the list is fetched in
windows of judgment date (months from 2012 on, where most judgments are) and each
window is paged through. Every answer states how many entries match the window.
A window is written only when the number of distinct identifiers received equals
that total; otherwise it is fetched again and, if it still disagrees, the run
stops. Finally the window totals are compared with the total the API reports
without any date filter, which would reveal entries that no window can match.

Layout under ``MS_NCOURT_DIR`` (see :mod:`saos_appeals.config`)::

    judgment-ids-<date>.csv      one row per judgment
    judgment-ids-<date>.json     when it was taken, per-window counts, SHA-256
    judgment-ids-<date>.parts/   finished windows of a run in progress

A window file is written atomically, so a run can be resumed by re-running the
command with the same ``--stamp``.

Usage::

    saos-source-download
    saos-source-download --stamp 2026-12-16      # resume that run
"""

from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import json
import logging
import re
import shutil
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import NamedTuple

import httpx
from tqdm import tqdm

from saos_appeals import config

log = logging.getLogger(__name__)

API_URL = "https://apiorzeczenia.wroclaw.sa.gov.pl/ncourt-api/judgements"
PAGE_SIZE = 5000  # server-side maximum
USER_AGENT = "saos-appeals/0.1"
FIRST_MONTHLY_YEAR = 2012
COLUMNS = [
    "id",
    "signature",
    "judgment_date",
    "publication_date",
    "last_update",
    "court_id",
    "department_id",
    "type",
    "window",
]
# XML element of an entry -> (column, number of leading characters to keep)
_FIELDS = {
    "id": ("id", None),
    "signature": ("signature", None),
    "date": ("judgment_date", 10),
    "publicationDate": ("publication_date", 19),
    "lastUpdate": ("last_update", 19),
    "courtId": ("court_id", None),
    "departmentId": ("department_id", None),
    "type": ("type", None),
}
_TOTAL = re.compile(r'<judgements[^>]*\btotal="(\d+)"')


class Window(NamedTuple):
    """Inclusive range of judgment dates, as ISO strings."""

    start: str
    end: str

    @property
    def name(self) -> str:
        return f"{self.start}_{self.end}"


class Page(NamedTuple):
    total: int
    rows: list[dict[str, str]]


class IncompleteWindowError(RuntimeError):
    """The entries received for a window do not add up to the total the API reported."""


def windows(today: date) -> list[Window]:
    """Date ranges that together cover every possible judgment date exactly once.

    Wrong years exist at the source (208, 3013), hence the open-ended first and
    last windows.
    """
    out = [Window("0001-01-01", "1999-12-31")]
    out += [Window(f"{y}-01-01", f"{y}-12-31") for y in range(2000, FIRST_MONTHLY_YEAR)]
    for y in range(FIRST_MONTHLY_YEAR, today.year + 1):
        for m in range(1, 13):
            out.append(Window(f"{y}-{m:02d}-01", f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]}"))
    out.append(Window(f"{today.year + 1}-01-01", "9999-12-31"))
    return out


def parse_page(xml: str) -> Page:
    """Total number of matching entries and the entries of one API answer."""
    m = _TOTAL.search(xml)
    if not m:
        raise ValueError("answer has no <judgements total=...> element")
    rows = []
    for judgment in ET.fromstring(xml).iter("judgement"):
        row = {}
        for tag, (column, width) in _FIELDS.items():
            text = (judgment.findtext(tag) or "").strip()
            row[column] = text[:width] if width else text
        rows.append(row)
    return Page(int(m.group(1)), rows)


class PortalClient:
    """HTTP client for the portal API with retries and a pause between requests."""

    def __init__(self, timeout: float = 180.0, max_retries: int = 6, pause: float = 0.3) -> None:
        self._client = httpx.Client(
            timeout=timeout,
            # The API answers 406 unless XML is asked for.
            headers={"Accept": "text/xml", "User-Agent": USER_AGENT},
        )
        self.max_retries = max_retries
        self.pause = pause

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PortalClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def fetch(self, window: Window | None, offset: int, limit: int = PAGE_SIZE) -> Page:
        """One page of ``window`` (or of the whole list), retrying transient failures."""
        params: dict[str, str | int] = {"limit": limit, "sort": "signature-asc", "offset": offset}
        if window is not None:
            params |= {"dateFrom": window.start, "dateTo": window.end}
        delay = 5.0
        for attempt in range(1, self.max_retries + 1):
            time.sleep(self.pause)
            try:
                response = self._client.get(API_URL, params=params)
                response.raise_for_status()
                return parse_page(response.text)
            except (httpx.HTTPError, ET.ParseError, ValueError) as exc:
                if attempt == self.max_retries:
                    raise
                log.warning(
                    "%s offset %d failed (%r), retry %d/%d in %.0fs",
                    window.name if window else "whole list",
                    offset,
                    exc,
                    attempt,
                    self.max_retries,
                    delay,
                )
                time.sleep(delay)
                delay = min(delay * 2, 120.0)
        raise AssertionError("unreachable")


Fetch = Callable[[Window | None, int], Page]


def fetch_window(fetch: Fetch, window: Window, attempts: int = 3) -> tuple[int, list[dict]]:
    """Every entry of ``window`` and the total the API reported for it.

    Raises :class:`IncompleteWindowError` when, after ``attempts`` tries, the
    distinct identifiers received still do not match that total (the list
    changes while it is being read, so one retry usually settles it).
    """
    problem = ""
    for _ in range(attempts):
        rows: list[dict] = []
        totals = set()
        offset = 0
        while True:
            page = fetch(window, offset)
            totals.add(page.total)
            rows.extend(page.rows)
            offset += PAGE_SIZE
            if len(page.rows) < PAGE_SIZE:
                break
        unique = {r["id"] for r in rows}
        if len(totals) == 1 and len(rows) == len(unique) == page.total and "" not in unique:
            return page.total, [r | {"window": window.start} for r in rows]
        problem = f"totals reported {sorted(totals)}, rows {len(rows)}, distinct ids {len(unique)}"
        log.warning("window %s is inconsistent (%s), fetching it again", window.name, problem)
    raise IncompleteWindowError(f"window {window.name}: {problem}")


def _write_rows(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def _read_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def download(fetch: Fetch, out_dir: Path, stamp: str, today: date) -> dict:
    """Fetch every window into ``out_dir`` and assemble the list; returns its description."""
    parts = out_dir / f"judgment-ids-{stamp}.parts"
    parts.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC).isoformat(timespec="seconds")
    counts = []
    for window in tqdm(windows(today), desc="windows", unit="window"):
        part = parts / f"{window.name}.csv"
        if part.exists():
            rows = _read_rows(part)
            total = len(rows)
        else:
            total, rows = fetch_window(fetch, window)
            _write_rows(part, rows)
        counts.append({"from": window.start, "to": window.end, "rows": total})

    all_rows: list[dict] = []
    for window in windows(today):
        all_rows.extend(_read_rows(parts / f"{window.name}.csv"))
    distinct = len({r["id"] for r in all_rows})
    if distinct != len(all_rows):
        # A judgment whose date was corrected during the run shows up in two windows.
        raise IncompleteWindowError(
            f"{len(all_rows) - distinct} identifiers appear in more than one window; "
            "delete the .parts directory and run again"
        )
    unfiltered = fetch(None, 0).total

    target = out_dir / f"judgment-ids-{stamp}.csv"
    _write_rows(target, all_rows)
    meta = {
        "source": API_URL,
        "started": started,
        "finished": datetime.now(UTC).isoformat(timespec="seconds"),
        "rows": len(all_rows),
        "total_without_date_filter": unfiltered,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "columns": COLUMNS,
        "windows": counts,
    }
    target.with_suffix(".json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    shutil.rmtree(parts)
    return meta


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=config.MS_NCOURT_DIR, help="output directory")
    parser.add_argument(
        "--stamp",
        default=date.today().isoformat(),
        help="date in the file name; repeat it to resume an interrupted run",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per request otherwise

    with PortalClient() as client:
        meta = download(client.fetch, args.out, args.stamp, date.fromisoformat(args.stamp))
    log.info("%d judgments in %d windows", meta["rows"], len(meta["windows"]))
    if meta["rows"] != meta["total_without_date_filter"]:
        log.warning(
            "the API reports %d entries without a date filter, the windows hold %d",
            meta["total_without_date_filter"],
            meta["rows"],
        )


if __name__ == "__main__":
    main()
