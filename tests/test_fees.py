import pytest

from kalshi_arb.fees import taker_fee


# Rows from the table in Kalshi's fee schedule.
@pytest.mark.parametrize(
    "price, contracts, fee",
    [
        (0.01, 1, 0.01),
        (0.01, 100, 0.07),
        (0.05, 100, 0.34),
        (0.10, 100, 0.63),
        (0.20, 1, 0.02),
        (0.25, 100, 1.32),
        (0.50, 100, 1.75),
        (0.75, 100, 1.32),
    ],
)
def test_matches_fee_schedule(price, contracts, fee):
    assert taker_fee(price, contracts) == pytest.approx(fee)


def test_one_contract_always_costs_at_least_a_cent():
    assert taker_fee(0.99, 1) == pytest.approx(0.01)


def test_fee_is_symmetric_around_fifty_cents():
    assert taker_fee(0.30, 250) == taker_fee(0.70, 250)


def test_multiplier_scales_the_fee():
    assert taker_fee(0.50, 100, multiplier=0.5) == pytest.approx(0.88)  # 0.875 rounded up
