import json
from pathlib import Path

import pytest

from kalshi_arb.arb import check_event, scan

EVENTS = {
    e["event_ticker"]: e
    for e in json.loads((Path(__file__).parent / "data" / "sample_events.json").read_text())["events"]
}


def test_fairly_priced_event_has_nothing():
    assert check_event(EVENTS["TEST-FAIR"]) == []


def test_no_basket_worked_example():
    # NO asks 0.65 + 0.70 + 0.75 + 0.80 = 2.90 for a sure payout of 3 (at most one YES).
    # 40 sets fit at the best prices; fees per leg at 40 contracts are
    # 0.64 + 0.59 + 0.53 + 0.45 = 2.21, so profit = 40 x 0.10 - 2.21 = 1.79.
    [opp] = check_event(EVENTS["TEST-NOARB"])
    assert opp.basket == "NO"
    assert opp.guaranteed
    assert opp.cost_per_set == pytest.approx(2.90)
    assert opp.payout_per_set == 3.0
    assert opp.sets == 40
    assert opp.fees == pytest.approx(2.21)
    assert opp.profit == pytest.approx(1.79)


def test_fees_eat_a_small_edge():
    # YES bids add up to 1.02: 2 cents per set before fees, negative after.
    assert check_event(EVENTS["TEST-THIN"]) == []


def test_cheap_yes_basket_is_not_guaranteed():
    [opp] = check_event(EVENTS["TEST-YESCHEAP"])
    assert opp.basket == "YES"
    assert not opp.guaranteed  # only works if one bracket has to win
    assert opp.sets == 20
    assert opp.profit == pytest.approx(20 * 0.10 - 3 * 0.30)


def test_events_that_are_not_mutually_exclusive_are_skipped():
    assert check_event(EVENTS["TEST-NOTME"]) == []


def test_bracket_with_no_orders_is_left_out_of_the_no_basket():
    [opp] = check_event(EVENTS["TEST-MISSING"])
    assert opp.basket == "NO"
    assert [q.name for q in opp.legs] == ["A", "B"]
    assert opp.payout_per_set == 1.0  # 2 legs, at most one YES


def test_closed_bracket_is_not_counted():
    # Without bracket D the YES bids only add up to 0.90, and the YES basket
    # can't be completed, so there is nothing left.
    assert check_event(EVENTS["TEST-CLOSED"]) == []


def test_min_profit_filter():
    assert check_event(EVENTS["TEST-NOARB"], min_profit=2.0) == []


def test_scan_sorts_by_profit():
    found = scan(EVENTS.values())
    assert [o.event_ticker for o in found] == ["TEST-NOARB", "TEST-MISSING", "TEST-YESCHEAP"]


def test_fee_multiplier_override_is_used():
    cheaper = dict(EVENTS["TEST-NOARB"], fee_multiplier_override=0.5)
    [opp] = check_event(cheaper)
    assert opp.fees < 2.21 / 2 + 0.04  # half the fee, plus at most a cent of rounding per leg
