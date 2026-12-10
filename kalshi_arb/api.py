"""Small client for Kalshi's public market data API.

Events, markets and prices are public, so this needs no account and no API
key. Prices come back as dollar strings like "0.5600" and sizes as contract
counts like "10.00", so everything is converted to floats here.

Docs: https://docs.kalshi.com/api-reference/events/get-events
"""

import json
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass

BASE_URL = "https://external-api.kalshi.com/trade-api/v2"


def get_json(path, params=None, base_url=BASE_URL, timeout=20):
    """GET one endpoint and return the decoded JSON."""
    url = base_url + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "kalshi-arbitrage-checker"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def iter_open_events(series_ticker=None, page_size=200, max_pages=None, pause=0.1, get=get_json):
    """Yield every open event with its markets nested inside.

    The API returns at most 200 events per page plus a cursor for the next
    page, so this keeps asking until the cursor comes back empty. `get` can
    be swapped out in tests so nothing touches the network.
    """
    params = {"status": "open", "with_nested_markets": "true", "limit": page_size}
    if series_ticker:
        params["series_ticker"] = series_ticker

    pages = 0
    while True:
        data = get("/events", params)
        yield from data.get("events", [])
        pages += 1
        cursor = data.get("cursor") or ""
        if not cursor or (max_pages is not None and pages >= max_pages):
            return
        params["cursor"] = cursor
        time.sleep(pause)  # stay well under the public rate limit


def _num(value, default=0.0):
    """Turn "0.5600" or "10.00" into a float; missing or empty becomes default."""
    if value in (None, ""):
        return default
    return float(value)


@dataclass
class Quote:
    """Best prices for one market, in dollars per contract."""

    ticker: str
    name: str
    status: str
    yes_bid: float
    yes_ask: float
    no_bid: float
    no_ask: float
    yes_bid_size: float  # contracts; also the size you can buy NO at no_ask
    yes_ask_size: float  # contracts you can buy YES at yes_ask

    @property
    def no_ask_size(self):
        # Buying NO at no_ask = 1 - yes_bid means selling YES into the best YES bid.
        return self.yes_bid_size


def parse_market(market):
    """Pull the fields we need out of one market dict from the API."""
    return Quote(
        ticker=market["ticker"],
        name=market.get("yes_sub_title") or market.get("title") or market["ticker"],
        status=market.get("status", ""),
        yes_bid=_num(market.get("yes_bid_dollars")),
        yes_ask=_num(market.get("yes_ask_dollars"), default=1.0),
        no_bid=_num(market.get("no_bid_dollars")),
        no_ask=_num(market.get("no_ask_dollars"), default=1.0),
        yes_bid_size=_num(market.get("yes_bid_size_fp")),
        yes_ask_size=_num(market.get("yes_ask_size_fp")),
    )
