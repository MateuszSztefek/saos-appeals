"""Parsing of the Ministry of Justice statistics; every table line below is copied from a report."""

import pandas as pd

from saos_appeals import ms_statistics as ms


def test_split_numbers_joins_spaced_thousands():
    assert ms.split_numbers(["3", "476", "3", "417"], 2) == [[3476, 3417]]


def test_split_numbers_returns_every_reading_when_ambiguous():
    assert ms.split_numbers(["1", "234", "567"], 2) == [[1, 234567], [1234, 567]]


def test_split_numbers_rejects_groups_that_are_not_thousands():
    assert ms.split_numbers(["12", "34"], 1) == []
    assert ms.split_numbers(["0", "123"], 1) == []


STABILITY_2015 = """[[p1]]
MS–T VIII STABILNOŚĆ ZAŁATWIANIA SPRAW W SĄDACH POWSZECHNYCH - ZA ROK 2015
Rodzaje repertorium Załatwiono Oddalono Wskaźnik STABILNOŚCI* (%)
0 1 2 3
OGÓŁEM 288 061 182 989 63,5 %
SPRAWY CYWILNE 165 216 102 792 62,2 %
W sądach apelacyjnych 34 824 21 686 62,3 %
apelacje (ACa) 14 861 8 866 59,7 %
[[p2]]
apelacje (ACa) 1 1 100,0 %
"""


def test_stability_rows_carry_section_level_and_code():
    rows, unparsed = ms.parse_stability(STABILITY_2015, 2015)
    assert unparsed == []
    assert [r["name"] for r in rows] == [
        "OGÓŁEM",
        "SPRAWY CYWILNE",
        "W sądach apelacyjnych",
        "apelacje (ACa)",
    ]
    assert rows[0] | {"sect": None, "lvl": None, "code": None} == rows[0]
    assert rows[1]["sect"] == "SPRAWY CYWILNE" and rows[1]["lvl"] is None
    assert rows[3] == {
        "year": 2015,
        "name": "apelacje (ACa)",
        "sect": "SPRAWY CYWILNE",
        "lvl": "W sądach apelacyjnych",
        "code": "ACa",
        "resolved": 14861,
        "dismissed": 8866,
        "pct": 59.7,
    }


def test_stability_row_that_contradicts_its_percentage_is_reported():
    rows, unparsed = ms.parse_stability("apelacje (ACa) 14 861 8 866 12,3 %\n", 2015)
    assert rows == []
    assert [u["reason"] for u in unparsed] == ["no consistent split"]


STABILITY_2022 = """[[p1]]
Wskaźnik stabilności spraw apelacyjnych w 2022 roku
OGÓŁEM 124 747 201 862 61,8 %
Apelacja Warszawska 15 754 26 408 59,7 %
Apelacja Rzeszowska 5 217 8 213 63,5 %
"""


def test_regional_edition_lists_dismissed_before_resolved():
    rows, unparsed = ms.parse_stability_regions(STABILITY_2022, 2022)
    assert unparsed == []
    assert [(r["region"], r["resolved"], r["dismissed"]) for r in rows] == [
        ("OGÓŁEM", 201862, 124747),
        ("Warszawska", 26408, 15754),
        ("Rzeszowska", 8213, 5217),
    ]


def test_repertory_edition_has_no_regional_rows():
    assert ms.parse_stability_regions(STABILITY_2015, 2015) == ([], [])


EWIDENCJA_2023 = """[[p5]]
TABL. II. EWIDENCJA SPRAW W POLSCE WEDŁUG DZIAŁÓW PRAWA I INSTANCYJNOŚCI w roku 2022 i w roku 2023
W sądach apelacyjnych - ogółem 129 372 160 844 124,3 115 458 128 502 111,3 64 392 96 734 150,2
- apelacje (AKa) 4 224 4 516 106,9 3 968 4 425 111,5 2 522 2 613 103,6
- apelacje (ACa) a) 29 365 45 704 155,6 17 674 22 729 128,6 25 411 48 386 190,4
skarga nadzwyczajna (WSNc) 2 3
[[p6]]
TABL. II. EWIDENCJA SPRAW W POLSCE WEDŁUG DZIAŁÓW PRAWA I INSTANCYJNOŚCI w roku 2022 i w roku 2023
W sądach rejonowych - ogółem 13 538 271 13 498 814 99,7 13 856 557 13 766 898 99,4 3 031 844 2 763 760 91,2
procesowe (C) 369 108 381 662 103,4 379 891 382 041 100,6 329 507 329 128 99,9
[[p15]]
TABL. IIA. ZAŁATWIENIA SPRAW W POLSCE w roku 2022 i w roku 2023
W sądach apelacyjnych - ogółem
- apelacje (ACa) a) 17 674 22 729 128,6 15 759 17 621 111,8 1 915 5 108 266,7 89,2 77,5 86,9
- apelacje (AKa) 3 968 4 425 111,5 3 894 3 979 102,2 74 446 602,7 98,1 89,9 91,6
skarga nadzwyczajna (WSNc) 2 3
[[p20]]
TABL. III. WSKAŹNIKI
- apelacje (ACa) a) 29 365 45 704 155,6 17 674 22 729 128,6 25 411 48 386 190,4
"""


def test_caseload_reads_three_blocks_per_repertory_and_tracks_the_court_level():
    rows, unparsed = ms.parse_caseload(EWIDENCJA_2023, 2023)
    assert [(r["level"], r["code"]) for r in rows] == [
        ("apelacyjnych", "AKa"),
        ("apelacyjnych", "ACa"),
        ("rejonowych", "C"),
    ]
    assert rows[1]["inflow"] == [29365, 45704]
    assert rows[1]["resolved"] == [17674, 22729]
    assert rows[1]["pending"] == [25411, 48386]
    assert [(u["reason"], u["line"]) for u in unparsed] == [
        ("not three indices", "skarga nadzwyczajna (WSNc) 2 3")
    ]


def test_caseload_stops_at_table_three_when_there_is_no_table_two_a():
    text = EWIDENCJA_2023.replace("TABL. IIA.", "TABL. III.")
    rows, _ = ms.parse_caseload(text, 2015)
    assert len(rows) == 3


def test_merits_gives_one_row_per_year():
    rows, unparsed = ms.parse_merits(EWIDENCJA_2023, 2023)
    assert rows[:2] == [
        {
            "fy": 2023,
            "level": "APPEAL",
            "code": "ACa",
            "y": 2022,
            "resolved": 17674,
            "merits": 15759,
            "name": "- apelacje (ACa) a)",
        },
        {
            "fy": 2023,
            "level": "APPEAL",
            "code": "ACa",
            "y": 2023,
            "resolved": 22729,
            "merits": 17621,
            "name": "- apelacje (ACa) a)",
        },
    ]
    assert [(r["code"], r["y"], r["merits"]) for r in rows[2:]] == [
        ("AKa", 2022, 3894),
        ("AKa", 2023, 3979),
    ]
    assert [u["reason"] for u in unparsed] == ["not six ratios"]


def test_merits_reports_an_edition_without_the_table():
    rows, unparsed = ms.parse_merits("TABL. II. EWIDENCJA\n", 2014)
    assert rows == []
    assert [u["reason"] for u in unparsed] == ["table IIA not found"]


def test_normalise_code_matches_case_signatures():
    assert ms.normalise_code("A Ca") == "ACa"
    assert ms.normalise_code("A Ca-gosp.") == "AGa"
    assert ms.normalise_code("C i RC") == "C"
    assert ms.normalise_code("WSC II inst.") == "WSC II inst."


def test_latest_edition_keeps_the_main_row_and_the_newer_report():
    merits = pd.DataFrame(
        [
            {"fy": 2017, "level": "APPEAL", "code": "ACa", "y": 2016, "merits": 30},
            {"fy": 2016, "level": "APPEAL", "code": "ACa", "y": 2016, "merits": 10},
            {"fy": 2016, "level": "APPEAL", "code": "ACa", "y": 2016, "merits": 4},
        ]
    )
    assert ms.latest_edition(merits).merits.tolist() == [30]


def test_caseload_long_marks_the_half_year_edition():
    row = {
        "level": "apelacyjnych",
        "name": "- apelacje (ACa)",
        "code": "ACa",
        "inflow": [1, 2],
        "resolved": [3, 4],
        "pending": [5, 6],
    }
    long = ms.caseload_long([row | {"file_year": 2019}, row | {"file_year": 2023}])
    assert long.period.tolist() == ["first_half", "first_half", "year", "year"]
    assert long.year.tolist() == [2018, 2019, 2022, 2023]
    assert long.level.unique().tolist() == ["APPEAL"]
    assert long.resolved.tolist() == [3, 4, 3, 4]
