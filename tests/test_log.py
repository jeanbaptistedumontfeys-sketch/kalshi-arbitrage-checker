import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from kalshi_arb.arb import scan
from kalshi_arb.log import COLUMNS, append_csv, summarise

EVENTS = json.loads((Path(__file__).parent / "data" / "sample_events.json").read_text())["events"]
FOUND = scan(EVENTS)  # TEST-NOARB, TEST-MISSING, TEST-YESCHEAP


def at(minute):
    return datetime(2026, 12, 14, 12, minute, tzinfo=timezone.utc)


def test_header_is_written_once(tmp_path):
    path = tmp_path / "gaps.csv"
    append_csv(path, FOUND, at(0))
    append_csv(path, FOUND, at(5))
    rows = list(csv.reader(path.open()))
    assert rows[0] == COLUMNS
    assert len(rows) == 1 + 2 * len(FOUND)
    assert sum(r == COLUMNS for r in rows) == 1


def test_row_contents(tmp_path):
    path = tmp_path / "gaps.csv"
    append_csv(path, FOUND[:1], at(0))
    row = next(csv.DictReader(path.open()))
    assert row["time_utc"] == "2026-12-14T12:00:00Z"
    assert row["event_ticker"] == "TEST-NOARB"
    assert row["profit"] == "1.79"
    assert row["guaranteed"] == "1"


def test_scan_with_nothing_found_still_creates_the_file(tmp_path):
    path = tmp_path / "gaps.csv"
    append_csv(path, [], at(0))
    assert list(csv.reader(path.open())) == [COLUMNS]


def test_summary_measures_how_long_a_gap_stayed_open(tmp_path):
    path = tmp_path / "gaps.csv"
    append_csv(path, FOUND, at(0))  # all three seen at 12:00
    append_csv(path, FOUND[:1], at(5))  # only TEST-NOARB still there at 12:05
    append_csv(path, FOUND[:1], at(10))  # and at 12:10

    summary = summarise(path)
    first = summary[0]
    assert (first["event_ticker"], first["basket"]) == ("TEST-NOARB", "NO")
    assert first["minutes_open"] == 10
    assert first["scans"] == 3
    assert {g["event_ticker"] for g in summary[1:]} == {"TEST-MISSING", "TEST-YESCHEAP"}
    assert all(g["minutes_open"] == 0 for g in summary[1:])
