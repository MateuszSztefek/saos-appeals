"""Official caseload statistics of the Ministry of Justice, read from its PDF reports.

The publication rates in ``docs/saos-jakosc-zrodla.md`` divide the number of
judgments on the court portal by the number of cases the courts resolved. The
denominators come from two series of yearly reports kept in
``sources/ms-statistics/`` (see the README there for titles and addresses):

* ``ewid_<year>.pdf`` -- "Ewidencja spraw według działów prawa i instancyjności":
  table II (inflow, resolved, pending per repertory) and table IIA (how many of the
  resolved cases ended with a decision on the merits),
* ``stab_<year>.pdf`` -- "Stabilność załatwiania spraw": appeals resolved and
  appeals dismissed per repertory; the 2022 edition lists appeal regions instead.

The PDFs print thousands with a space, the same character that separates the
columns, so a row is a flat list of digit groups. Every table also prints a ratio
of its own columns (an index or a percentage). A row is accepted only when exactly
one way of cutting the digit groups into numbers reproduces the printed ratio;
everything else that looks like a table row is written to ``unparsed-lines.csv``
instead of being guessed.

Usage::

    uv run saos-ms-statistics            # writes results/ms-statistics/*.csv
"""

from __future__ import annotations

import argparse
import logging
import re
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

from saos_appeals import config

log = logging.getLogger(__name__)

SOURCES_DIR = config.REPO_ROOT / "sources" / "ms-statistics"
TEXT_DIR = config.INTERIM_DIR / "ms-statistics"
OUT_DIR = config.RESULTS_DIR / "ms-statistics"

# The 2019 edition of "Ewidencja spraw" covers the first halves of 2018 and 2019.
HALF_YEAR_EDITIONS = {2019}
# A printed ratio has one decimal place, so it may differ from ours by rounding.
TOLERANCE = 0.06

LEVELS = {"apelacyjnych": "APPEAL", "okręgowych": "REGIONAL", "rejonowych": "DISTRICT"}

_LEVEL = re.compile(r"^W sądach (apelacyjnych|okręgowych|rejonowych)", re.I)
_REPERTORY_ROW = re.compile(r"^(.*?\(([A-Za-z][A-Za-z0-9 .\-]*)\).*?)\s+((?:[\d,]+ ?)+)$")
_STABILITY_ROW = re.compile(r"^(.*?)\s+((?:\d+ )+\d+) (\d+,\d) %$")
_REGION_ROW = re.compile(r"^(?:Apelacja )?(\S+) ((?:\d+ )+\d+) (\d+,\d) %$")
_CODE = re.compile(r"\(([^)]+)\)")


def split_numbers(tokens: list[str], count: int) -> list[list[int]]:
    """Every way of reading ``tokens`` as ``count`` integers printed with spaced thousands.

    ``["3", "476", "3", "417"]`` read as two numbers gives ``[[3476, 3417]]``:
    within a number only the first group may be shorter than three digits.
    """
    n = len(tokens)

    def rec(i: int, left: int) -> Iterator[list[int]]:
        if left == 0:
            if i == n:
                yield []
            return
        for j in range(i + 1, n + 1):
            group = tokens[i:j]
            if len(group[0]) > 3 or any(len(t) != 3 for t in group[1:]):
                break
            if len(group) > 1 and group[0] == "0":
                break
            for rest in rec(j, left - 1):
                yield [int("".join(group)), *rest]

    return list(rec(0, count))


def _ratio(text: str) -> float:
    return float(text.replace(",", "."))


def _close(value: float, printed: float) -> bool:
    return abs(value - printed) < TOLERANCE


def extract_text(pdf: Path, refresh: bool = False) -> str:
    """Text of ``pdf``, one ``[[pN]]`` marker line before each page; cached in ``data/interim``."""
    cached = TEXT_DIR / f"{pdf.stem}.txt"
    if cached.exists() and not refresh and cached.stat().st_mtime >= pdf.stat().st_mtime:
        return cached.read_text(encoding="utf-8")
    import pdfplumber

    with pdfplumber.open(pdf) as doc:
        text = "".join(
            f"[[p{i}]]\n{page.extract_text() or ''}\n" for i, page in enumerate(doc.pages, 1)
        )
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    cached.write_text(text, encoding="utf-8")
    return text


def _first_page(text: str) -> str:
    return text.split("[[p2]]")[0]


def _section(text: str, start: str, *ends: str) -> str | None:
    """Text from the heading ``start`` up to the nearest of the headings ``ends``.

    None if ``start`` is absent. A table that runs over several pages repeats its
    heading on each of them, so the section covers all of its pages.
    """
    a = text.find(start)
    if a < 0:
        return None
    stops = [b for b in (text.find(end, a + len(start)) for end in ends) if b > 0]
    return text[a : min(stops, default=len(text))]


def parse_stability(text: str, year: int) -> tuple[list[dict], list[dict]]:
    """Rows of a "Stabilność załatwiania spraw" table: appeals resolved and dismissed.

    Rows are nested: a section ("SPRAWY KARNE"), a court level within it, then
    repertories. Some editions print a third number between the two; the printed
    percentage then refers to resolved minus that number.
    """
    rows: list[dict] = []
    unparsed: list[dict] = []
    section = level = None
    for line in _first_page(text).splitlines():
        m = _STABILITY_ROW.match(line.strip())
        if not m:
            continue
        name, tokens, pct = m.group(1), m.group(2).split(), _ratio(m.group(3))
        best = None
        for count in (2, 3):
            for nums in split_numbers(tokens, count):
                resolved, dismissed = nums[0], nums[-1]
                if not resolved:
                    continue
                if _close(dismissed / resolved * 100, pct) or (
                    count == 3
                    and resolved > nums[1]
                    and _close(dismissed / (resolved - nums[1]) * 100, pct)
                ):
                    best = (resolved, dismissed)
        if best is None:
            unparsed.append({"table": "stability", "reason": "no consistent split", "line": line})
            continue
        if name.startswith("SPRAWY"):
            section = name
        if name.startswith("W sądach"):
            level = name
        code = _CODE.search(name)
        rows.append(
            {
                "year": year,
                "name": name,
                "sect": section,
                "lvl": None if name.startswith("SPRAWY") or name == "OGÓŁEM" else level,
                "code": code.group(1) if code else None,
                "resolved": best[0],
                "dismissed": best[1],
                "pct": pct,
            }
        )
    return rows, unparsed


def parse_stability_regions(text: str, year: int) -> tuple[list[dict], list[dict]]:
    """Rows of the edition that lists appeal regions: dismissed first, then resolved.

    Returns nothing for the other editions, which have no "Apelacja ..." rows.
    """
    rows: list[dict] = []
    unparsed: list[dict] = []
    lines = [line.strip() for line in _first_page(text).splitlines()]
    if not any(line.startswith("Apelacja ") for line in lines):
        return rows, unparsed
    for line in lines:
        m = _REGION_ROW.match(line)
        if not m:
            continue
        pct = _ratio(m.group(3))
        fits = [
            nums
            for nums in split_numbers(m.group(2).split(), 2)
            if nums[1] and _close(nums[0] / nums[1] * 100, pct)
        ]
        if len(fits) != 1:
            unparsed.append(
                {"table": "stability-regions", "reason": "no unique split", "line": line}
            )
            continue
        rows.append(
            {
                "year": year,
                "region": m.group(1),
                "resolved": fits[0][1],
                "dismissed": fits[0][0],
                "pct": pct,
            }
        )
    return rows, unparsed


def _repertory_rows(segment: str) -> Iterator[tuple[str | None, str, str, list[str], str]]:
    """Lines of a repertory table: (court level, row name, repertory code, tokens, line)."""
    level = None
    for line in segment.splitlines():
        s = line.strip()
        ml = _LEVEL.match(s)
        if ml:
            level = ml.group(1).lower()
        m = _REPERTORY_ROW.match(s)
        if m:
            yield level, m.group(1), m.group(2).strip(), m.group(3).split(), line


def parse_caseload(text: str, file_year: int) -> tuple[list[dict], list[dict]]:
    """Table II: inflow, resolved and pending for two consecutive periods per repertory.

    Each of the three blocks is "earlier, later, index" with index = later / earlier.
    """
    # Editions before 2016 have no table IIA; table III follows directly.
    segment = _section(text, "TABL. II.", "TABL. IIA", "TABL. III")
    if segment is None:
        return [], [{"table": "caseload", "reason": "table II not found", "line": ""}]
    rows: list[dict] = []
    unparsed: list[dict] = []
    for level, name, code, tokens, line in _repertory_rows(segment):
        ratios = [i for i, t in enumerate(tokens) if "," in t]
        if len(ratios) != 3:
            unparsed.append({"table": "caseload", "reason": "not three indices", "line": line})
            continue
        blocks: list[list[int]] = []
        start = 0
        for pos in ratios:
            index = _ratio(tokens[pos])
            fits = [
                nums
                for nums in split_numbers(tokens[start:pos], 2)
                if nums[0] and _close(nums[1] / nums[0] * 100, index)
            ]
            start = pos + 1
            if len(fits) != 1:
                break
            blocks.append(fits[0])
        if len(blocks) != 3 or start != len(tokens):
            unparsed.append({"table": "caseload", "reason": "no unique split", "line": line})
            continue
        rows.append(
            {
                "file_year": file_year,
                "level": level,
                "name": name[:80],
                "code": code,
                "inflow": blocks[0],
                "resolved": blocks[1],
                "pending": blocks[2],
            }
        )
    return rows, unparsed


def _split_pair(tokens: list[str]) -> list[tuple[int, int]]:
    """Ways of reading ``tokens`` as two numbers; unlike split_numbers, zero-padding is allowed."""
    out = []
    for j in range(1, len(tokens)):
        a, b = tokens[:j], tokens[j:]
        if (
            all(len(t) == 3 for t in a[1:])
            and all(len(t) == 3 for t in b[1:])
            and len(a[0]) <= 3
            and len(b[0]) <= 3
        ):
            out.append((int("".join(a)), int("".join(b))))
    return out


def normalise_code(code: str) -> str:
    """Repertory code as it appears in case signatures: ``A Ca`` -> ``ACa``, ``C i RC`` -> ``C``."""
    code = code.replace(" i RC", "").strip()
    if re.fullmatch(r"A [A-Z][a-z]+(-gosp.)?", code):
        code = code.replace(" ", "").replace("ACa-gosp.", "AGa")
    return code


def parse_merits(text: str, file_year: int) -> tuple[list[dict], list[dict]]:
    """Table IIA: resolved cases and those among them decided on the merits.

    Columns: resolved (earlier, later, index), on the merits (earlier, later, index),
    otherwise (earlier, later, index), share on the merits (earlier, later, index).
    One output row per repertory and year.
    """
    segment = _section(text, "TABL. IIA", "TABL. III")
    if segment is None:
        return [], [{"table": "merits", "reason": "table IIA not found", "line": ""}]
    rows: list[dict] = []
    unparsed: list[dict] = []
    for level, name, code, tokens, line in _repertory_rows(segment):
        ratios = [i for i, t in enumerate(tokens) if "," in t]
        if len(ratios) != 6:
            unparsed.append({"table": "merits", "reason": "not six ratios", "line": line})
            continue
        index = _ratio(tokens[ratios[0]])
        share_earlier, share_later = _ratio(tokens[ratios[3]]), _ratio(tokens[ratios[4]])
        resolved = [
            pair
            for pair in _split_pair(tokens[: ratios[0]])
            if pair[0] and _close(pair[1] / pair[0] * 100, index)
        ]
        if len(resolved) != 1:
            unparsed.append({"table": "merits", "reason": "no unique split", "line": line})
            continue
        res = resolved[0]
        merits = [
            pair
            for pair in _split_pair(tokens[ratios[0] + 1 : ratios[1]])
            if _close(pair[0] / res[0] * 100, share_earlier)
            and _close(pair[1] / res[1] * 100, share_later)
        ]
        if len(merits) != 1:
            unparsed.append({"table": "merits", "reason": "no unique split", "line": line})
            continue
        for k, year in enumerate((file_year - 1, file_year)):
            rows.append(
                {
                    "fy": file_year,
                    "level": LEVELS.get(level),
                    "code": normalise_code(code),
                    "y": year,
                    "resolved": res[k],
                    "merits": merits[0][k],
                    "name": name[:50].strip(),
                }
            )
    return rows, unparsed


def caseload_long(rows: list[dict]) -> pd.DataFrame:
    """One row per repertory row and period instead of one per repertory row."""
    out = []
    for r in rows:
        half = r["file_year"] in HALF_YEAR_EDITIONS
        for k, year in enumerate((r["file_year"] - 1, r["file_year"])):
            out.append(
                {
                    "file_year": r["file_year"],
                    "year": year,
                    "period": "first_half" if half else "year",
                    "level": LEVELS.get(r["level"]),
                    "code": r["code"],
                    "name": r["name"],
                    "inflow": r["inflow"][k],
                    "resolved": r["resolved"][k],
                    "pending": r["pending"][k],
                }
            )
    return pd.DataFrame(out)


def latest_edition(merits: pd.DataFrame) -> pd.DataFrame:
    """One row per level, repertory and year.

    A code repeats within a table when sub-rows ("w tym ...") follow the main row,
    so the first occurrence is kept; a year appears in two editions, and the later
    one carries the corrected figure.
    """
    return (
        merits.drop_duplicates(["level", "code", "y", "fy"], keep="first")
        .sort_values("fy", kind="stable")
        .drop_duplicates(["level", "code", "y"], keep="last")
        .reset_index(drop=True)
    )


def _year(pdf: Path) -> int:
    return int(pdf.stem.rsplit("_", 1)[1])


def build(sources: Path = SOURCES_DIR, refresh: bool = False) -> dict[str, pd.DataFrame]:
    """Parse every report in ``sources`` into the tables written by :func:`main`."""
    stability: list[dict] = []
    regions: list[dict] = []
    caseload: list[dict] = []
    merits: list[dict] = []
    unparsed: list[dict] = []
    summary: list[dict] = []

    def record(pdf: Path, table: str, rows: list[dict], bad: list[dict]) -> None:
        unparsed.extend({"file": pdf.name, **u} for u in bad)
        summary.append({"file": pdf.name, "table": table, "rows": len(rows), "unparsed": len(bad)})

    for pdf in sorted(sources.glob("stab_*.pdf")):
        text = extract_text(pdf, refresh)
        rows, bad = parse_stability(text, _year(pdf))
        region_rows, region_bad = parse_stability_regions(text, _year(pdf))
        if region_rows:
            # An edition by appeal region: its lines are not repertory rows.
            regions.extend(region_rows)
            record(pdf, "stability-regions", region_rows, region_bad)
            continue
        stability.extend(rows)
        record(pdf, "stability", rows, bad)

    for pdf in sorted(sources.glob("ewid_*.pdf")):
        text = extract_text(pdf, refresh)
        rows, bad = parse_caseload(text, _year(pdf))
        caseload.extend(rows)
        record(pdf, "caseload", rows, bad)
        if _year(pdf) in HALF_YEAR_EDITIONS:
            continue
        rows, bad = parse_merits(text, _year(pdf))
        merits.extend(rows)
        record(pdf, "merits", rows, bad)

    return {
        "stability": pd.DataFrame(stability),
        "stability-regions": pd.DataFrame(regions),
        "caseload": caseload_long(caseload),
        "merits": latest_edition(pd.DataFrame(merits)),
        "unparsed-lines": pd.DataFrame(unparsed, columns=["file", "table", "reason", "line"]),
        "summary": pd.DataFrame(summary),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--sources", type=Path, default=SOURCES_DIR, help="directory with the PDFs")
    parser.add_argument("--out", type=Path, default=OUT_DIR, help="directory for the CSV tables")
    parser.add_argument("--refresh", action="store_true", help="re-extract text from the PDFs")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    tables = build(args.sources, args.refresh)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(args.out / f"{name}.csv", index=False, lineterminator="\n")
    log.info(tables["summary"].to_string(index=False))
    log.info("wrote %d tables to %s", len(tables), args.out)


if __name__ == "__main__":
    main()
