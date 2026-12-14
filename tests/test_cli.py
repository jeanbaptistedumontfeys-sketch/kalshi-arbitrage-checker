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


def test_watch_scans_several_times(tmp_path, capsys):
    log = tmp_path / "gaps.csv"
    sleeps = []
    code = main(["--file", SAMPLE, "--watch", "5", "--rounds", "3", "--log", str(log)], sleep=sleeps.append)
    assert code == 0
    assert sleeps == [300, 300]  # 5 minutes between scans, none after the last one
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 3
    assert all("7 events, 3 basket(s) found, best: TEST-NOARB NO basket, profit 1.79" in line for line in out)
    assert len(log.read_text().splitlines()) == 1 + 3 * 3


def test_watch_stops_cleanly_on_ctrl_c(capsys):
    def interrupt(seconds):
        raise KeyboardInterrupt

    assert main(["--file", SAMPLE, "--watch", "1"], sleep=interrupt) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "Stopped."


def test_summary_reads_the_log(tmp_path, capsys):
    log = tmp_path / "gaps.csv"
    main(["--file", SAMPLE, "--watch", "5", "--rounds", "2", "--log", str(log)], sleep=lambda s: None)
    capsys.readouterr()
    assert main(["--summary", str(log)]) == 0
    out = capsys.readouterr().out
    assert "minutes open" in out
    assert "TEST-NOARB" in out and "TEST-YESCHEAP" in out


def test_summary_of_an_empty_log(tmp_path, capsys):
    log = tmp_path / "gaps.csv"
    log.write_text(",".join(["time_utc", "event_ticker", "basket"]) + "\n")
    main(["--summary", str(log)])
    assert "The log is empty." in capsys.readouterr().out
