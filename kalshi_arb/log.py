"""Keep a CSV log of the gaps found, one row per basket per scan.

Running the scanner every few minutes and logging what it finds is the way
to see how long a gap stays open before someone trades it away.
"""

import csv
import os
from collections import defaultdict
from datetime import datetime

COLUMNS = [
    "time_utc",
    "event_ticker",
    "basket",
    "legs",
    "cost_per_set",
    "payout_per_set",
    "sets",
    "fees",
    "profit",
    "return_on_capital",
    "guaranteed",
]


def append_csv(path, opportunities, when):
    """Append one row per opportunity, writing the header if the file is new."""
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(COLUMNS)
        for o in opportunities:
            writer.writerow([
                when.strftime("%Y-%m-%dT%H:%M:%SZ"),
                o.event_ticker,
                o.basket,
                len(o.legs),
                f"{o.cost_per_set:.4f}",
                f"{o.payout_per_set:.0f}",
                o.sets,
                f"{o.fees:.2f}",
                f"{o.profit:.2f}",
                f"{o.return_on_capital:.4f}",
                int(o.guaranteed),
            ])


def summarise(path):
    """Group the log by event and basket.

    Returns a list of dicts with first and last time seen, how many scans it
    showed up in, and the best profit seen, longest-lived first.
    """
    groups = defaultdict(list)
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            groups[(row["event_ticker"], row["basket"])].append(row)

    out = []
    for (ticker, basket), rows in groups.items():
        times = sorted(datetime.strptime(r["time_utc"], "%Y-%m-%dT%H:%M:%SZ") for r in rows)
        out.append({
            "event_ticker": ticker,
            "basket": basket,
            "first_seen": times[0],
            "last_seen": times[-1],
            "minutes_open": (times[-1] - times[0]).total_seconds() / 60,
            "scans": len(rows),
            "best_profit": max(float(r["profit"]) for r in rows),
        })
    return sorted(out, key=lambda g: (g["minutes_open"], g["best_profit"]), reverse=True)
