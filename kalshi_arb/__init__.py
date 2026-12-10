"""Look for simple arbitrage across the brackets of Kalshi events."""

from .api import Quote, get_json, iter_open_events, parse_market
from .arb import Opportunity, check_event, scan
from .fees import taker_fee

__all__ = [
    "Opportunity",
    "Quote",
    "check_event",
    "get_json",
    "iter_open_events",
    "parse_market",
    "scan",
    "taker_fee",
]
