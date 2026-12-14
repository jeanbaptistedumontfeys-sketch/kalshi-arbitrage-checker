# Kalshi arbitrage checker

[![tests](https://github.com/jeanbaptistedumontfeys-sketch/kalshi-arbitrage-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/jeanbaptistedumontfeys-sketch/kalshi-arbitrage-checker/actions/workflows/tests.yml)

A small Python tool that reads Kalshi's public prices and looks for events where you can buy a basket of brackets for less than it is sure to pay back, after fees. It only reads data: no account, no API key, no orders.

## The idea

A lot of Kalshi events are split into brackets, one market per bracket. For example, "Highest temperature in NYC today" might have 4 markets: below 40°F, 40 to 41, 42 to 43, and above 43. Kalshi's API flags an event as `mutually_exclusive` when at most one of its markets can resolve YES.

That gives two baskets to look at.

**NO basket.** Buy one NO contract in each of k brackets. At most one bracket resolves YES, so at least k - 1 of your NO contracts pay $1. If all the NO contracts together cost less than k - 1, you make money whatever happens. A NO costs `1 - (best YES bid)`, so the condition is the same as

```
sum of the best YES bids > 1
```

The bids are saying the outcomes have more than a 100% chance of happening between them, which can't be right if only one can happen. This only uses the mutually exclusive flag, so the profit is locked in (as long as you get filled at those prices). It also works on any subset of brackets, so brackets nobody is bidding on are left out.

**YES basket.** Buy one YES in every bracket. If one bracket has to win, this pays exactly $1, so it makes money when the YES asks add up to less than $1. The API doesn't say whether the brackets cover every possible outcome, so these show up with a note to check the market rules.

Worked example (event `TEST-NOARB` in the test data). Four brackets with YES bids of 0.35, 0.30, 0.25 and 0.20, which add up to 1.10. The NO asks are 0.65, 0.70, 0.75 and 0.80, so a set of four NOs costs 2.90 and pays at least 3. The smallest size on offer is 40 contracts, so 40 sets fit: 4.00 of edge, minus 2.21 of fees, is 1.79 profit on 118.21 of capital.

## Fees

Kalshi charges takers `round up(0.07 x contracts x price x (1 - price))`, rounded up to the next cent, per order. That's 1.75 on 100 contracts at 50 cents, and much less near 1 or 99 cents. Some series use a different multiplier, which the API gives per event (`fee_multiplier_override`), and the code uses it when it's there.

Fees matter a lot here. In the test event `TEST-THIN` the YES bids add up to 1.02, so there's 2 cents of edge per set, but the fees on three legs are bigger than that and the basket loses money.

## Running it

Python 3.10 or newer, and only the standard library. From the repository folder:

```
python -m kalshi_arb                        # scan every open event
python -m kalshi_arb --series KXHIGHNY      # one series only
python -m kalshi_arb --guaranteed-only      # hide YES baskets that depend on the rules
python -m kalshi_arb --min-profit 1         # hide anything under $1 of profit
python -m kalshi_arb --save events.json     # keep the raw data you fetched
python -m kalshi_arb --file events.json     # scan a saved file again, offline
```

Output on the test file (`python -m kalshi_arb --file tests/data/sample_events.json`), which is made-up events in the API's format:

```
Scanned 7 open events (6 mutually exclusive).
3 basket(s) with positive profit after fees, at the prices shown right now:

event                        basket legs    cost payout   sets    fees   profit  return  note
---------------------------------------------------------------------------------------------
TEST-NOARB                   NO        4    2.90      3     40    2.21     1.79   1.5%
TEST-MISSING                 NO        2    0.85      1     10    0.35     1.15  13.0%
TEST-YESCHEAP                YES       3    0.90      1     20    0.90     1.10   5.8%  only if one bracket must win, check the rules
```

On live data I'd expect it to find nothing most of the time, since gaps like these are what market makers look for too.

## Watching over time

One scan only tells you about one moment. To see how long gaps last, leave it running and log what it finds:

```
python -m kalshi_arb --watch 5 --log gaps.csv     # scan every 5 minutes, Ctrl+C to stop
python -m kalshi_arb --summary gaps.csv           # then see how long each gap stayed open
```

`--watch` prints one line per scan, and if the API can't be reached for a round it just tries again next time. `--log` adds one row per basket per scan to the CSV, with the time in UTC. `--summary` groups the rows by event and basket:

```
event                        basket first seen (UTC)  minutes open  scans best profit
-------------------------------------------------------------------------------------
TEST-NOARB                   NO     2026-12-14 12:00            10      3        1.79
TEST-MISSING                 NO     2026-12-14 12:00             0      1        1.15
TEST-YESCHEAP                YES    2026-12-14 12:00             0      1        1.10
```

(That's from the test data, logged three times 5 minutes apart with only `TEST-NOARB` still there in the later scans.) "Minutes open" is the time between the first and last scan that saw the gap, so with 5-minute scans anything that lasted less than 5 minutes shows up as 0.

## Limits

* It only looks at the best price in each market, so the size is capped at the smallest best-price size across the legs. Going deeper into the order book would need the orderbook endpoint.
* Prices from the API can lag a little, and by the time you place orders they may have moved. Buying the legs one by one also leaves you exposed while the basket is half done.
* Only taker fees are modelled. Kalshi's fee schedule changes from time to time, so check it before trusting the numbers.
* The return is not annualised. Your money is tied up until the event settles, which can be today or in months.
* YES baskets depend on the brackets covering every outcome. That's in each market's rules, not in the data.

## Code

| File | What it does |
|---|---|
| `kalshi_arb/api.py` | Fetches open events with their markets, follows the pagination cursor, parses prices |
| `kalshi_arb/fees.py` | Kalshi's taker fee, with Decimal so the rounding up is exact |
| `kalshi_arb/arb.py` | The NO and YES basket checks |
| `kalshi_arb/log.py` | The CSV log and the summary of how long gaps stayed open |
| `kalshi_arb/cli.py` | The `python -m kalshi_arb` command, including `--watch` |
| `tests/` | 39 tests with pytest, on a sample file so they never touch the network |

Run the tests with `pip install pytest` and then `python -m pytest`. GitHub Actions also runs them on every push.

## Ideas for later

* Use the order book to size baskets beyond the best price.
* Check the YES side against each event's rules automatically.

## Data source

Kalshi public API, [GET /events](https://docs.kalshi.com/api-reference/events/get-events) with `with_nested_markets=true`. Fee formula from Kalshi's fee schedule.

MIT license.
