from __future__ import annotations

import calendar
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from urllib.parse import quote
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class PriceBar:
    trading_date: date
    high: Decimal
    low: Decimal
    close: Decimal | None


@dataclass(frozen=True)
class TickerPlan:
    symbol: str
    current: Decimal
    ranges: dict[str, tuple[Decimal, Decimal]]
    limit: Decimal
    allocation_pct: Decimal
    allocation: Decimal
    shares: int
    planned: Decimal
    friday_prices: dict[str, Decimal | None]
    trend: str
    trend_pct: Decimal | None


@dataclass(frozen=True)
class Plan:
    cash: Decimal
    currency: str
    rows: list[TickerPlan]
    remaining: Decimal
    errors: list[str]


def parse_watchlist(value: str) -> tuple[list[str], dict[str, Decimal] | None]:
    """Parse `VTI 50%, QQQM 40%, SCHD 10%` or an unweighted ticker list."""
    entries = [re.sub(r"^and\s+", "", item.strip(), flags=re.IGNORECASE) for item in value.split(",") if item.strip()]
    if not entries:
        raise ValueError("Enter at least one ticker symbol.")
    weighted: dict[str, Decimal] = {}
    symbols: list[str] = []
    saw_weight = False
    for entry in entries:
        suffix = re.fullmatch(
            r"([A-Za-z0-9.]+(?:-[A-Za-z0-9.]+)*)\s*(?::\s*|-\s+|\s+)(\d+(?:\.\d+)?)\s*%?",
            entry,
        )
        prefix = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%?\s+([A-Za-z0-9.\-]+)", entry)
        if suffix or prefix:
            match = suffix or prefix
            assert match is not None
            symbol, weight = (match.group(1), match.group(2)) if suffix else (match.group(2), match.group(1))
            normalized = symbol.upper()
            if normalized in weighted:
                raise ValueError(f"Duplicate ticker: {normalized}.")
            weighted[normalized] = Decimal(weight)
            symbols.append(normalized)
            saw_weight = True
        else:
            normalized = entry.upper()
            if not re.fullmatch(r"[A-Z0-9.\-]+", normalized):
                raise ValueError(f"Invalid watchlist entry: {entry}.")
            if normalized in symbols:
                raise ValueError(f"Duplicate ticker: {normalized}.")
            symbols.append(normalized)
    if saw_weight and len(weighted) != len(symbols):
        raise ValueError("Specify a percentage for every ticker, or leave all tickers unweighted.")
    if saw_weight and sum(weighted.values(), Decimal("0")) != Decimal("100"):
        raise ValueError("Ticker percentages must total exactly 100%.")
    return symbols, weighted if saw_weight else None


def parse_limit_overrides(value: str) -> dict[str, Decimal]:
    """Parse optional per-ticker limits such as `VTI: 250, QQQM: 180`."""
    return parse_price_map(value, "suggested limit")


def parse_price_map(value: str, label: str) -> dict[str, Decimal]:
    """Parse a comma-separated `SYMBOL: PRICE` map for a named price field."""
    if not value.strip():
        return {}
    overrides: dict[str, Decimal] = {}
    for entry in value.split(","):
        item = entry.strip()
        match = re.fullmatch(r"([A-Za-z0-9.]+(?:-[A-Za-z0-9.]+)*)\s*(?::\s*|=\s*|-\s+)(\d+(?:\.\d+)?)", item)
        if not match:
            raise ValueError(f"Invalid {label}: {item}. Use SYMBOL: PRICE.")
        symbol, raw_limit = match.groups()
        normalized = symbol.upper()
        if normalized in overrides:
            raise ValueError(f"Duplicate {label}: {normalized}.")
        limit = Decimal(raw_limit)
        if limit <= 0:
            raise ValueError(f"{label.title()} for {normalized} must be greater than zero.")
        overrides[normalized] = limit
    return overrides


def build_plan(
    symbols: list[str],
    cash: Decimal,
    currency: str = "USD",
    weights: dict[str, Decimal] | None = None,
    limit_overrides: dict[str, Decimal] | None = None,
) -> Plan:
    if cash <= 0:
        raise ValueError("Cash available must be greater than zero.")
    limit_overrides = limit_overrides or {}
    unknown_overrides = sorted(set(limit_overrides) - set(symbols))
    if unknown_overrides:
        raise ValueError(f"Suggested limits include tickers not in the watchlist: {', '.join(unknown_overrides)}.")
    successes: list[tuple[str, Decimal, list[PriceBar]]] = []
    errors: list[str] = []
    for symbol in symbols:
        try:
            current, bars = fetch_history(symbol)
            successes.append((symbol, current, bars))
        except ValueError as exc:
            errors.append(f"{symbol}: {exc}")
    equal_weight = (Decimal("100") / len(successes)) if successes else Decimal("0")
    rows: list[TickerPlan] = []
    for symbol, current, bars in successes:
        ranges = calculate_ranges(bars)
        friday_prices = friday_reference_prices(bars)
        trend, trend_pct = friday_trend(friday_prices)
        base_limit = limit_overrides.get(symbol, calculate_suggested_limit(current, ranges))
        if symbol not in limit_overrides:
            if trend == "rising":
                base_limit *= Decimal("0.99")
            elif trend == "falling":
                base_limit *= Decimal("1.01")
        limit = min(current, base_limit).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        allocation_pct = weights[symbol] if weights else equal_weight
        allocation = (cash * allocation_pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
        shares = int(allocation // limit)
        planned = (limit * shares).quantize(Decimal("0.01"))
        rows.append(TickerPlan(symbol, current, ranges, limit, allocation_pct, allocation, shares, planned, friday_prices, trend, trend_pct))
    return Plan(cash, currency.upper(), rows, cash - sum((row.planned for row in rows), Decimal("0")), errors)


def calculate_suggested_limit(current: Decimal, ranges: dict[str, tuple[Decimal, Decimal]]) -> Decimal:
    """Average lower-quarter prices from all four displayed history windows."""
    candidates = []
    for window in ("5d", "2w", "1mo", "3mo"):
        high, low = ranges[window]
        candidates.append(low + (high - low) * Decimal("0.25"))
    return min(current, sum(candidates, Decimal("0")) / Decimal(len(candidates)))


def friday_reference_prices(bars: list[PriceBar]) -> dict[str, Decimal | None]:
    """Return closes for the latest Friday and approximate 1w/2w/1m/3m points."""
    ordered = sorted((bar for bar in bars if bar.close is not None and bar.trading_date.weekday() == 4), key=lambda item: item.trading_date)
    if not ordered:
        return {"latest": None, "1w": None, "2w": None, "1mo": None, "3mo": None}
    as_of = ordered[-1].trading_date
    targets = {"latest": as_of, "1w": as_of - timedelta(days=7), "2w": as_of - timedelta(days=14), "1mo": _months_before(as_of, 1), "3mo": _months_before(as_of, 3)}
    return {name: next((bar.close for bar in reversed(ordered) if bar.trading_date <= target), None) for name, target in targets.items()}


def friday_trend(friday_prices: dict[str, Decimal | None]) -> tuple[str, Decimal | None]:
    latest = friday_prices.get("latest")
    oldest = friday_prices.get("3mo") or friday_prices.get("1mo") or friday_prices.get("2w")
    if latest is None or oldest is None or oldest <= 0:
        return "insufficient history", None
    change = ((latest - oldest) / oldest * Decimal("100")).quantize(Decimal("0.01"))
    if change >= Decimal("2"):
        return "rising", change
    if change <= Decimal("-2"):
        return "falling", change
    return "flat", change


def fetch_history(symbol: str) -> tuple[Decimal, list[PriceBar]]:
    normalized = symbol.strip().upper()
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(normalized)}?range=1y&interval=1d"
    try:
        with urlopen(Request(url, headers={"User-Agent": "limit-price-planner/0.1"}), timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:  # Report network failures per ticker rather than stopping the dashboard.
        raise ValueError(str(exc)) from exc
    result = (payload.get("chart", {}).get("result") or [None])[0]
    if not result:
        raise ValueError((payload.get("chart", {}).get("error") or {}).get("description") or "No price data returned.")
    quote_data = (result.get("indicators", {}).get("quote") or [{}])[0]
    bars = [
        PriceBar(datetime.fromtimestamp(timestamp, timezone.utc).date(), high, low, _decimal(close))
        for timestamp, high_value, low_value, close in zip(result.get("timestamp") or [], quote_data.get("high") or [], quote_data.get("low") or [], quote_data.get("close") or [])
        if (high := _decimal(high_value)) is not None and (low := _decimal(low_value)) is not None
    ]
    bars.sort(key=lambda item: item.trading_date)
    meta = result.get("meta", {})
    current = next((value for value in (_decimal(meta.get(key)) for key in ("regularMarketPrice", "previousClose", "chartPreviousClose")) if value is not None), bars[-1].close if bars else None)
    if current is None or not bars:
        raise ValueError("No usable daily price data returned.")
    return current, bars


def calculate_ranges(bars: list[PriceBar]) -> dict[str, tuple[Decimal, Decimal]]:
    ordered = sorted(bars, key=lambda item: item.trading_date)
    if not ordered:
        raise ValueError("No daily price bars returned.")
    as_of = ordered[-1].trading_date
    return {
        "5d": _range(ordered[-5:]),
        "2w": _range([bar for bar in ordered if bar.trading_date >= as_of - timedelta(days=14)]),
        "1mo": _range([bar for bar in ordered if bar.trading_date >= _months_before(as_of, 1)]),
        "3mo": _range([bar for bar in ordered if bar.trading_date >= _months_before(as_of, 3)]),
    }


def _range(bars: list[PriceBar]) -> tuple[Decimal, Decimal]:
    return max(bar.high for bar in bars), min(bar.low for bar in bars)


def _months_before(value: date, months: int) -> date:
    index = value.year * 12 + value.month - 1 - months
    year, month_zero = divmod(index, 12)
    month = month_zero + 1
    return date(year, month, min(value.day, calendar.monthrange(year, month)[1]))


def _decimal(value: object) -> Decimal | None:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return result if result > 0 else None
