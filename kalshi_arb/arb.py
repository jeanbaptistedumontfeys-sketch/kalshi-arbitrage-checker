"""Basket arbitrage on mutually exclusive Kalshi events.

Many Kalshi events are split into brackets, one market per bracket (for
example "highest temperature in NYC today" in 2-degree ranges). The API
marks an event mutually_exclusive when at most one of its markets can
resolve YES. That gives two baskets worth pricing.

NO basket. Buy one NO contract in each of k markets of the event. At most
one of them resolves YES, so at least k - 1 of the NO contracts pay $1.
Since a NO costs no_ask = 1 - yes_bid, the basket makes money when

    (k - 1) - sum(no_ask) > 0,   which is the same as   sum(yes_bid) > 1.

In words: the best YES bids imply probabilities that add up to more than
100% for outcomes that can't happen together. This only relies on the
mutually exclusive flag, so the profit is locked in (if the fills happen at
those prices). It also works on any subset of the markets, so brackets
nobody is bidding on are just left out.

YES basket. Buy one YES in every market. If one bracket has to win (the
brackets cover every outcome), the basket pays exactly $1, so it makes
money when sum(yes_ask) < 1. The API does not say whether the brackets
cover every outcome, so these are flagged guaranteed=False: read the rules.

Fees are charged per order and rounded up to the cent, so they are worked
out for the actual number of contracts per leg. How many full sets you can
buy is capped by the smallest size shown at the best price.
"""

import math
from dataclasses import dataclass

from .api import parse_market
from .fees import taker_fee


@dataclass
class Opportunity:
    event_ticker: str
    title: str
    basket: str  # "NO" or "YES"
    legs: list  # Quote objects bought, one contract each per set
    cost_per_set: float  # sum of the asks paid
    payout_per_set: float  # what one set is sure to pay (k - 1 for NO, 1 for YES)
    sets: int  # full sets available at the best prices
    fees: float  # total fees for buying `sets` sets
    guaranteed: bool  # False when it depends on the brackets covering every outcome

    @property
    def edge_per_set(self):
        return self.payout_per_set - self.cost_per_set

    @property
    def profit(self):
        return self.sets * self.edge_per_set - self.fees

    @property
    def capital(self):
        return self.sets * self.cost_per_set + self.fees

    @property
    def return_on_capital(self):
        return self.profit / self.capital if self.capital else 0.0


def _is_quoted(price, size):
    return 0.0 < price < 1.0 and size >= 1.0


def _basket_fees(prices, sets, multiplier):
    return round(sum(taker_fee(p, sets, multiplier) for p in prices), 2)


def no_basket(event, quotes, multiplier=1):
    """Best NO basket for the event, or None if there are fewer than 2 usable legs."""
    legs = [q for q in quotes if _is_quoted(q.no_ask, q.no_ask_size)]
    # Drop legs that are worth less than their own fee. A leg adds 1 - no_ask
    # (= its YES bid) per set and costs its fee. Dropping a thin leg can
    # raise the number of sets, so check again until every leg pays its way.
    while len(legs) >= 2:
        sets = math.floor(min(q.no_ask_size for q in legs))
        worst = min(legs, key=lambda q: sets * (1 - q.no_ask) - taker_fee(q.no_ask, sets, multiplier))
        if sets * (1 - worst.no_ask) - taker_fee(worst.no_ask, sets, multiplier) > 0:
            break
        legs.remove(worst)
    if len(legs) < 2:
        return None

    sets = math.floor(min(q.no_ask_size for q in legs))
    prices = [q.no_ask for q in legs]
    return Opportunity(
        event_ticker=event["event_ticker"],
        title=event.get("title", ""),
        basket="NO",
        legs=legs,
        cost_per_set=round(sum(prices), 4),
        payout_per_set=float(len(legs) - 1),
        sets=sets,
        fees=_basket_fees(prices, sets, multiplier),
        guaranteed=True,
    )


def yes_basket(event, quotes, multiplier=1):
    """YES basket over every market, or None if any market can't be bought."""
    if len(quotes) < 2 or not all(_is_quoted(q.yes_ask, q.yes_ask_size) for q in quotes):
        return None
    sets = math.floor(min(q.yes_ask_size for q in quotes))
    prices = [q.yes_ask for q in quotes]
    return Opportunity(
        event_ticker=event["event_ticker"],
        title=event.get("title", ""),
        basket="YES",
        legs=list(quotes),
        cost_per_set=round(sum(prices), 4),
        payout_per_set=1.0,
        sets=sets,
        fees=_basket_fees(prices, sets, multiplier),
        guaranteed=False,
    )


def check_event(event, min_profit=0.0):
    """Return the profitable baskets (after fees) for one event from the API."""
    if not event.get("mutually_exclusive"):
        return []
    markets = [m for m in event.get("markets", []) if m.get("market_type", "binary") == "binary"]
    quotes = [parse_market(m) for m in markets]
    multiplier = float(event.get("fee_multiplier_override") or 1)

    found = []
    active = [q for q in quotes if q.status == "active"]
    no = no_basket(event, active, multiplier)
    if no is not None and no.profit > min_profit:
        found.append(no)
    # The YES basket needs every bracket, so skip it if any market isn't trading.
    if len(active) == len(quotes):
        yes = yes_basket(event, active, multiplier)
        if yes is not None and yes.profit > min_profit:
            found.append(yes)
    return found


def scan(events, min_profit=0.0):
    """Check every event and return the opportunities, best profit first."""
    found = [opp for event in events for opp in check_event(event, min_profit)]
    return sorted(found, key=lambda o: o.profit, reverse=True)
