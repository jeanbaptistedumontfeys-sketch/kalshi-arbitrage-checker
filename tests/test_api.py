from kalshi_arb.api import iter_open_events, parse_market

# A market as the API returns it (prices and sizes are strings).
MARKET = {
    "ticker": "KXELONMARS-99",
    "event_ticker": "KXELONMARS-99",
    "status": "active",
    "yes_sub_title": "Mars",
    "yes_bid_dollars": "0.1100",
    "yes_ask_dollars": "0.1300",
    "no_bid_dollars": "0.8700",
    "no_ask_dollars": "0.8900",
    "yes_bid_size_fp": "35.69",
    "yes_ask_size_fp": "1390.60",
}


def test_parse_market_converts_strings():
    q = parse_market(MARKET)
    assert q.yes_bid == 0.11 and q.yes_ask == 0.13
    assert q.no_ask == 0.89
    assert q.yes_ask_size == 1390.60


def test_no_ask_size_is_the_yes_bid_size():
    # Buying NO at 0.89 means hitting the YES bid at 0.11, so the size is the same.
    assert parse_market(MARKET).no_ask_size == 35.69


def test_missing_prices_mean_no_quote():
    q = parse_market({"ticker": "X", "status": "active"})
    assert q.yes_ask == 1.0 and q.no_ask == 1.0
    assert q.yes_ask_size == 0.0 and q.yes_bid_size == 0.0


def test_follows_the_cursor_until_it_is_empty():
    pages = [
        {"events": [{"event_ticker": "A"}, {"event_ticker": "B"}], "cursor": "page2"},
        {"events": [{"event_ticker": "C"}], "cursor": ""},
    ]
    calls = []

    def fake_get(path, params):
        calls.append((path, dict(params)))
        return pages[len(calls) - 1]

    events = list(iter_open_events(get=fake_get, pause=0))
    assert [e["event_ticker"] for e in events] == ["A", "B", "C"]
    assert calls[0] == ("/events", {"status": "open", "with_nested_markets": "true", "limit": 200})
    assert calls[1][1]["cursor"] == "page2"


def test_max_pages_stops_early():
    def fake_get(path, params):
        return {"events": [{"event_ticker": "X"}], "cursor": "more"}

    assert len(list(iter_open_events(get=fake_get, max_pages=3, pause=0))) == 3
