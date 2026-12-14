"""Command line scanner.

    python -m kalshi_arb                        # scan every open event
    python -m kalshi_arb --series KXHIGHNY      # only one series
    python -m kalshi_arb --save events.json     # also keep the raw data
    python -m kalshi_arb --file events.json     # re-run on saved data, offline
    python -m kalshi_arb --log gaps.csv         # append what was found to a CSV
    python -m kalshi_arb --watch 5 --log gaps.csv   # rescan every 5 minutes
    python -m kalshi_arb --summary gaps.csv     # how long each gap stayed open
"""

import argparse
import json
import sys
import time
import urllib.error
from datetime import datetime, timezone

from .api import iter_open_events
from .arb import scan
from .log import append_csv, summarise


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


def build_parser():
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
    parser.add_argument("--watch", type=float, metavar="MINUTES", help="scan again every MINUTES until you press Ctrl+C")
    parser.add_argument("--rounds", type=int, help="with --watch, stop after this many scans")
    parser.add_argument("--summary", metavar="CSV", help="summarise a log written with --log, then exit")
    return parser


def scan_once(args, when):
    """Fetch (or load), scan, and save/log once. Returns (events, found)."""
    events = load_events(args)
    if args.save:
        with open(args.save, "w") as f:
            json.dump({"events": events}, f)

    found = scan(events, min_profit=args.min_profit)
    if args.guaranteed_only:
        found = [o for o in found if o.guaranteed]
    if args.log:
        append_csv(args.log, found, when)
    return events, found


def print_report(events, found):
    n_me = sum(1 for e in events if e.get("mutually_exclusive"))
    print(f"Scanned {len(events)} open events ({n_me} mutually exclusive).")
    if not found:
        print("Nothing found after fees. That is the normal result: these gaps get closed quickly.")
        return
    print(f"{len(found)} basket(s) with positive profit after fees, at the prices shown right now:\n")
    print(format_table(found))


def print_summary(path):
    groups = summarise(path)
    if not groups:
        print("The log is empty.")
        return
    header = f"{'event':<28} {'basket':<6} {'first seen (UTC)':<17} {'minutes open':>12} {'scans':>6} {'best profit':>11}"
    print(header)
    print("-" * len(header))
    for g in groups:
        print(
            f"{g['event_ticker']:<28.28} {g['basket']:<6} {g['first_seen']:%Y-%m-%d %H:%M}  "
            f"{g['minutes_open']:>12.0f} {g['scans']:>6} {g['best_profit']:>11.2f}"
        )


def watch(args, sleep=time.sleep):
    """Scan every args.watch minutes, one line per scan, until Ctrl+C or args.rounds scans."""
    rounds = 0
    try:
        while True:
            when = datetime.now(timezone.utc)
            stamp = f"{when:%Y-%m-%d %H:%M:%S} UTC"
            try:
                events, found = scan_once(args, when)
            except urllib.error.URLError as e:
                print(f"{stamp}  could not reach the API ({e.reason}), trying again next round", flush=True)
            else:
                line = f"{stamp}  {len(events)} events, {len(found)} basket(s) found"
                if found:
                    best = found[0]
                    line += f", best: {best.event_ticker} {best.basket} basket, profit {best.profit:.2f}"
                print(line, flush=True)

            rounds += 1
            if args.rounds is not None and rounds >= args.rounds:
                return 0
            sleep(args.watch * 60)
    except KeyboardInterrupt:
        print("Stopped.")
        return 0


def main(argv=None, sleep=time.sleep):
    args = build_parser().parse_args(argv)
    if args.summary:
        print_summary(args.summary)
        return 0
    if args.watch:
        return watch(args, sleep)

    try:
        events, found = scan_once(args, datetime.now(timezone.utc))
    except urllib.error.URLError as e:
        print(f"Could not reach the Kalshi API: {e.reason}", file=sys.stderr)
        return 1
    print_report(events, found)
    return 0
