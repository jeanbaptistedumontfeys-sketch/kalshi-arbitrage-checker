"""Kalshi's trading fee.

From Kalshi's fee schedule, the general fee for an order that takes
liquidity (a taker order) is

    fee = round up(0.07 x C x P x (1 - P))

in dollars, where C is the number of contracts, P the price in dollars, and
"round up" means up to the next cent. The fee is largest at P = 0.50 and
small near 0.01 or 0.99. Some series use a different multiplier, which the
API reports per event as fee_multiplier_override.

Decimal is used on purpose: in floats, 0.07 x 100 x 0.5 x 0.5 comes out as
1.7500000000000002, and rounding that up would give 1.76 instead of 1.75.
"""

from decimal import ROUND_CEILING, Decimal

TAKER_RATE = Decimal("0.07")
CENT = Decimal("0.01")


def taker_fee(price, contracts, multiplier=1):
    """Fee in dollars for buying `contracts` contracts at `price` in one order."""
    p = Decimal(str(price))
    c = Decimal(str(contracts))
    m = Decimal(str(multiplier))
    raw = TAKER_RATE * m * c * p * (1 - p)
    return float(raw.quantize(CENT, rounding=ROUND_CEILING))
