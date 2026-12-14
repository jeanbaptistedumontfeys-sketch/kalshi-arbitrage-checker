import json
from pathlib import Path

from kalshi_arb.cli import main

SAMPLE = str(Path(__file__).parent / "data" / "sample_events.json")


def test_scan_saved_file(capsys):
    assert main(["--file", SAMPLE]) == 0
    out = capsys.readouterr().out
    assert "Scanned 7 open events (6 mutually exclusive)." in out
    assert "TEST-NOARB" in out and "TEST-MISSING" in out and "TEST-YESCHEAP" in out
    assert "TEST-FAIR" not in out


def test_guaranteed_only_hides_yes_baskets(capsys):
    main(["--file", SAMPLE, "--guaranteed-only"])
    out = capsys.readouterr().out
    assert "TEST-YESCHEAP" not in out
    assert "TEST-NOARB" in out


def test_min_profit_can_hide_everything(capsys):
    main(["--file", SAMPLE, "--min-profit", "100"])
    assert "Nothing found after fees" in capsys.readouterr().out


def test_save_writes_the_events(tmp_path, capsys):
    out_file = tmp_path / "events.json"
    main(["--file", SAMPLE, "--save", str(out_file)])
    assert len(json.loads(out_file.read_text())["events"]) == 7


def test_log_appends_rows(tmp_path, capsys):
    log = tmp_path / "gaps.csv"
    main(["--file", SAMPLE, "--log", str(log)])
    main(["--file", SAMPLE, "--log", str(log), "--guaranteed-only"])
    lines = log.read_text().splitlines()
    assert len(lines) == 1 + 3 + 2  # header, first scan (3 baskets), second scan (2 guaranteed)
