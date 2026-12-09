from datetime import date
from decimal import Decimal

from limit_price_planner.research import PriceBar, build_plan, calculate_ranges, calculate_suggested_limit, friday_reference_prices, friday_trend, parse_limit_overrides, parse_price_map, parse_watchlist
from limit_price_planner.server import _render


def test_requested_ranges_are_high_low_pairs() -> None:
    bars = [
        PriceBar(date(2026, 1, 2), Decimal("120"), Decimal("80"), Decimal("100")),
        PriceBar(date(2026, 3, 31), Decimal("140"), Decimal("100"), Decimal("130")),
    ]
    ranges = calculate_ranges(bars)
    assert ranges["5d"] == (Decimal("140"), Decimal("80"))
    assert ranges["2w"] == (Decimal("140"), Decimal("100"))
    assert ranges["1mo"] == (Decimal("140"), Decimal("100"))
    assert ranges["3mo"] == (Decimal("140"), Decimal("80"))


def test_dashboard_has_editable_watchlist_inputs() -> None:
    page = _render(None, "", "", "USD", None)
    assert 'name="symbols"' in page
    assert 'name="cash"' in page
    assert 'name="limit_overrides"' in page
    assert 'name="last_purchase_rates"' in page
    assert 'name="last_limit_rates"' not in page
    assert page.index("Price research and draft limit orders") < page.index('name="limit_overrides"')
    assert "VTI - 50%" in page
    assert "1-week high/low" in page
    assert "2-week high/low" in page
    assert "1-month high/low" in page
    assert "3-month high/low" in page
    assert "5-month high/low" not in page


def test_weighted_watchlist_parses_and_requires_one_hundred_percent() -> None:
    symbols, weights = parse_watchlist("VTI 50%, QQQM:40, and 10 SCHD")
    assert symbols == ["VTI", "QQQM", "SCHD"]
    assert weights == {"VTI": Decimal("50"), "QQQM": Decimal("40"), "SCHD": Decimal("10")}


def test_weighted_watchlist_accepts_a_dash_without_a_leading_space() -> None:
    symbols, weights = parse_watchlist("VTI - 30%, QQQM - 50%, SCHD- 10%, AVUV - 10%")
    assert symbols == ["VTI", "QQQM", "SCHD", "AVUV"]
    assert weights == {"VTI": Decimal("30"), "QQQM": Decimal("50"), "SCHD": Decimal("10"), "AVUV": Decimal("10")}


def test_limit_overrides_parse_per_ticker() -> None:
    assert parse_limit_overrides("VTI: 250, QQQM = 180") == {"VTI": Decimal("250"), "QQQM": Decimal("180")}


def test_limit_override_recalculates_draft_order(monkeypatch) -> None:
    bars = [
        PriceBar(date(2026, 1, 2), Decimal("120"), Decimal("80"), Decimal("100")),
        PriceBar(date(2026, 3, 31), Decimal("140"), Decimal("100"), Decimal("130")),
    ]
    monkeypatch.setattr("limit_price_planner.research.fetch_history", lambda symbol: (Decimal("130"), bars))
    plan = build_plan(["VTI"], Decimal("1000"), limit_overrides={"VTI": Decimal("90")})
    assert plan.rows[0].limit == Decimal("90.00")
    assert plan.rows[0].shares == 11
    assert plan.rows[0].planned == Decimal("990.00")
    assert plan.remaining == Decimal("10.00")


def test_default_limit_uses_current_price_offset_floored_at_range_low() -> None:
    ranges = {
        "5d": (Decimal("110"), Decimal("90")),
        "2w": (Decimal("120"), Decimal("100")),
        "1mo": (Decimal("130"), Decimal("100")),
        "3mo": (Decimal("180"), Decimal("70")),
    }
    assert calculate_suggested_limit(Decimal("130"), ranges) == Decimal("101.25")
    assert calculate_suggested_limit(Decimal("85"), ranges) == Decimal("85")


def test_past_price_map_supports_purchase_data() -> None:
    assert parse_price_map("VTI: 240, QQQM = 175", "last purchase rate") == {"VTI": Decimal("240"), "QQQM": Decimal("175")}


def test_friday_history_classifies_movement() -> None:
    bars = [
        PriceBar(date(2026, 1, 2), Decimal("101"), Decimal("99"), Decimal("100")),
        PriceBar(date(2026, 1, 9), Decimal("106"), Decimal("104"), Decimal("105")),
        PriceBar(date(2026, 1, 16), Decimal("111"), Decimal("109"), Decimal("110")),
    ]
    prices = friday_reference_prices(bars)
    assert prices["latest"] == Decimal("110")
    assert prices["2w"] == Decimal("100")
    assert friday_trend(prices) == ("rising", Decimal("10.00"))


def test_dashboard_explains_vpn_limit_and_links_to_congressional_source() -> None:
    page = _render(None, "", "", "USD", None)
    assert "Congressional trading activity" in page
    assert "View the source query" in page
    assert "AbbVie Inc" not in page
    assert "VPN, proxy, or restricted network" in page
