"""Look for simple arbitrage across the brackets of Kalshi events."""

from .api import Quote, get_json, iter_open_events, parse_market
from .arb import Opportunity, check_event, scan
from .fees import taker_fee
from .log import append_csv, summarise

__all__ = [
    "Opportunity",
    "Quote",
    "append_csv",
    "check_event",
    "get_json",
    "iter_open_events",
    "parse_market",
    "scan",
    "summarise",
    "taker_fee",
]
