"""Command line scanner.

    python -m kalshi_arb                        # scan every open event
    python -m kalshi_arb --series KXHIGHNY      # only one series
    python -m kalshi_arb --save events.json     # also keep the raw data
    python -m kalshi_arb --file events.json     # re-run on saved data, offline
    python -m kalshi_arb --log gaps.csv         # append what was found to a CSV
"""

import argparse
import json
import sys
import urllib.error
from datetime import datetime, timezone

from .api import iter_open_events
from .arb import scan
from .log import append_csv


def format_table(opportunities):
    header = f"{'event':<28} {'basket':<6} {'legs':>4} {'cost':>7} {'payout':>6} {'sets':>6} {'fees':>7} {'profit':>8} {'return':>7}  note"
    lines = [header, "-" * len(header)]
    for o in opportunities:
        note = "" if o.guaranteed else "only if one bracket must win, check the rules"
        lines.append(
            f"{o.event_ticker:<28.28} {o.basket:<6} {len(o.legs):>4} {o.cost_per_set:>7.2f} "
            f"{o.payout_per_set:>6.0f} {o.sets:>6} {o.fees:>7.2f} {o.profit:>8.2f} "
            f"{o.return_on_capital:>6.1%}  {note}"
        )
    return "\n".join(lines)


def load_events(args):
    if args.file:
        with open(args.file) as f:
            data = json.load(f)
        return data["events"] if isinstance(data, dict) else data
    return list(iter_open_events(series_ticker=args.series, max_pages=args.max_pages))


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m kalshi_arb",
        description="Look for Kalshi events where buying every bracket is cheaper than its sure payout.",
    )
    parser.add_argument("--series", help="only scan this series ticker, e.g. KXHIGHNY")
    parser.add_argument("--min-profit", type=float, default=0.0, help="hide anything below this profit in dollars")
    parser.add_argument("--max-pages", type=int, default=None, help="stop after this many pages of 200 events")
    parser.add_argument("--guaranteed-only", action="store_true", help="hide YES baskets that depend on the rules")
    parser.add_argument("--file", help="read events from a saved JSON file instead of the API")
    parser.add_argument("--save", help="write the events that were fetched to this JSON file")
    parser.add_argument("--log", help="append the baskets found to this CSV file, with the time")
    args = parser.parse_args(argv)

    when = datetime.now(timezone.utc)
    try:
        events = load_events(args)
    except urllib.error.URLError as e:
        print(f"Could not reach the Kalshi API: {e.reason}", file=sys.stderr)
        return 1

    if args.save:
        with open(args.save, "w") as f:
            json.dump({"events": events}, f)

    found = scan(events, min_profit=args.min_profit)
    if args.guaranteed_only:
        found = [o for o in found if o.guaranteed]
    if args.log:
        append_csv(args.log, found, when)

    n_me = sum(1 for e in events if e.get("mutually_exclusive"))
    print(f"Scanned {len(events)} open events ({n_me} mutually exclusive).")
    if not found:
        print("Nothing found after fees. That is the normal result: these gaps get closed quickly.")
        return 0
    print(f"{len(found)} basket(s) with positive profit after fees, at the prices shown right now:\n")
    print(format_table(found))
    return 0
