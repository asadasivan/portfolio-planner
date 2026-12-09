from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from limit_price_planner.research import Plan, build_plan, parse_limit_overrides, parse_price_map, parse_watchlist


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the local Portfolio Entry Planner dashboard.")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), _RequestHandler)
    print(f"Portfolio Entry Planner: http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def _serve_request(request: BaseHTTPRequestHandler) -> None:
    parsed = urlparse(request.path)
    if parsed.path != "/":
        request.send_error(404)
        return
    query = parse_qs(parsed.query, keep_blank_values=True)
    symbols = query.get("symbols", [""])[0]
    cash = query.get("cash", [""])[0]
    limit_overrides = query.get("limit_overrides", [""])[0]
    last_purchase_rates = query.get("last_purchase_rates", [""])[0]
    currency = query.get("currency", ["USD"])[0].upper()
    plan: Plan | None = None
    error: str | None = None
    if symbols or cash:
        try:
            tickers, weights = parse_watchlist(symbols)
            plan = build_plan(tickers, Decimal(cash.replace(",", "")), currency, weights, parse_limit_overrides(limit_overrides))
            purchase_rates = parse_price_map(last_purchase_rates, "last purchase rate")
            unknown_history = sorted(set(purchase_rates) - set(tickers))
            if unknown_history:
                raise ValueError(f"Past prices include tickers not in the watchlist: {', '.join(unknown_history)}.")
        except (InvalidOperation, ValueError) as exc:
            error = str(exc)
    document = _render(plan, symbols, cash, currency, error, limit_overrides, last_purchase_rates).encode("utf-8")
    request.send_response(200 if error is None else 400)
    request.send_header("Content-Type", "text/html; charset=utf-8")
    request.send_header("Content-Length", str(len(document)))
    request.end_headers()
    request.wfile.write(document)


def _render(plan: Plan | None, symbols: str, cash: str, currency: str, error: str | None, limit_overrides: str = "", last_purchase_rates: str = "") -> str:
    display_currency = plan.currency if plan else currency
    if plan:
        available, planned, remaining = f"{plan.cash:,.2f}", f"{sum((row.planned for row in plan.rows)):,.2f}", f"{plan.remaining:,.2f}"
        rows = "".join(
            f"<tr><td><strong>{escape(row.symbol)}</strong></td><td>{row.current:,.2f}</td><td>{row.ranges['5d'][0]:,.2f}/{row.ranges['5d'][1]:,.2f}</td><td>{row.ranges['2w'][0]:,.2f}/{row.ranges['2w'][1]:,.2f}</td><td>{row.ranges['1mo'][0]:,.2f}/{row.ranges['1mo'][1]:,.2f}</td><td>{row.ranges['3mo'][0]:,.2f}/{row.ranges['3mo'][1]:,.2f}</td><td>{escape(row.trend)}{f' ({row.trend_pct:+.2f}%)' if row.trend_pct is not None else ''}</td><td>{row.allocation_pct:.2f}%</td><td>{row.allocation:,.2f}</td><td class=\"limit\">{row.limit:,.2f}</td><td>{row.shares}</td><td>{row.planned:,.2f} {escape(display_currency)}</td></tr>"
            for row in plan.rows
        ) or '<tr><td colspan="12" class="empty">No ticker returned usable historical data.</td></tr>'
        friday_rows = "".join(_friday_row(row) for row in plan.rows) or '<tr><td colspan="7" class="empty">No Friday closing history was returned.</td></tr>'
        purchase_rates = parse_price_map(last_purchase_rates, "last purchase rate") if last_purchase_rates.strip() else {}
        comparison_rows = "".join(_comparison_row(row.symbol, row.limit, purchase_rates.get(row.symbol)) for row in plan.rows if row.symbol in purchase_rates)
        comparison_rows = comparison_rows or '<tr><td colspan="5" class="empty">Enter last purchase rates above to compare them with the current suggested limits.</td></tr>'
        failures = "".join(f"<li>{escape(item)}</li>" for item in plan.errors)
    else:
        available = planned = remaining = "—"
        rows = '<tr><td colspan="12" class="empty">Enter tickers, cash available, then select Update investment plan.</td></tr>'
        friday_rows = '<tr><td colspan="7" class="empty">Enter tickers and update the plan to see Friday price movement.</td></tr>'
        comparison_rows = '<tr><td colspan="5" class="empty">Enter tickers and last purchase rates to see the comparison.</td></tr>'
        failures = ""
    message = f'<p class="error">{escape(error)}</p>' if error else ""
    unavailable = f'<section class="section-disclaimer"><h2>Unavailable tickers</h2><ul>{failures}</ul></section>' if failures else ""
    congressional_notice = """<section class="section-activity"><h2>Congressional trading activity</h2><p class="note">Top activity in the two-week transaction window, 12 Sep 2026–26 Sep 2026. Counts are public disclosures, ranked by trade count and then distinct reporting people. <a class="source-link" href="https://www.capitoltrades.com/trades?txType=buy&txType=sell&assetType=crypto&assetType=etf&assetType=stock&assetType=mutual-fund&txDate=2026-09-12%2C2026-09-26">View the source query</a>.</p><p class="note">Snapshot verified 26 Sep 2026. Capitol Trades blocks unattended requests, so this is intentionally a dated source snapshot, not a live feed. Activity is disclosure data, not an investment recommendation.</p></section>"""
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Portfolio Entry Planner</title><style>
:root{{--bg:#f6f7f9;--panel:#fff;--text:#17202a;--muted:#5f6b7a;--border:#d9dee7;--header:#203040;--brand:#1d4ed8;--brand-soft:#dbeafe;--good:#0f766e}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;line-height:1.45}}main{{max-width:1280px;margin:0 auto;padding:32px 24px 56px}}h1{{margin:0 0 20px;color:var(--brand);font-size:30px}}h2{{margin:0 0 14px;color:var(--section-color,var(--header));font-size:20px}}.generated{{margin:-12px 0 18px;font-size:13px;color:var(--muted)}}section{{--section-color:var(--header);background:var(--panel);border:1px solid var(--border);border-top:4px solid var(--section-color);border-radius:8px;margin:18px 0;padding:18px;overflow-x:auto}}.controls-section{{--section-color:#2563eb;overflow:visible}}.section-watchlist{{--section-color:#0369a1}}.section-activity{{--section-color:#7c3aed}}.section-disclaimer{{--section-color:#64748b}}.summary-grid{{display:grid;grid-template-columns:repeat(3,minmax(160px,1fr));gap:12px;margin:18px 0}}.card{{background:var(--panel);border:1px solid var(--border);border-top:3px solid var(--brand-soft);border-radius:8px;padding:14px}}.label{{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}}.value{{margin-top:6px;font-size:18px;font-weight:650}}form{{display:grid;grid-template-columns:2fr 1fr auto;gap:12px;align-items:end}}.limit-form{{grid-template-columns:repeat(3,minmax(180px,1fr)) auto}}label{{display:grid;gap:5px;color:var(--muted);font-size:12px;font-weight:650;text-transform:uppercase;letter-spacing:.04em}}textarea,input{{border:1px solid #d5dce6;border-radius:8px;background:#fff;color:var(--text);padding:9px 12px;font:inherit}}textarea{{min-height:76px;resize:vertical}}input{{height:38px;border-radius:999px}}button{{height:38px;min-width:150px;border:1px solid #1d4ed8;border-radius:999px;background:var(--brand);color:#fff;padding:0 16px;font:inherit;font-size:14px;font-weight:800;cursor:pointer}}table{{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap}}th,td{{border-bottom:1px solid var(--border);padding:9px 10px;text-align:right}}th:first-child,td:first-child{{text-align:left}}th{{background:#eaf2fb;color:#0f3f66;font-weight:750}}tr:last-child td{{border-bottom:0}}.limit{{color:var(--good);font-weight:650}}.empty{{color:var(--muted);text-align:left}}.note,.error{{color:var(--muted);font-size:13px;margin:8px 0}}.error{{color:#b42318;font-weight:650}}.source-link{{color:#5b21b6;font-weight:700}}ul{{margin:0;padding-left:20px}}@media(max-width:800px){{main{{padding:20px 12px 36px}}.summary-grid,form,.limit-form{{grid-template-columns:1fr}}button{{width:100%}}}}
</style></head><body><main><h1>Portfolio Entry Planner</h1><div class="generated">Generated {generated} · Daily Yahoo Finance data · {escape(display_currency)} quote currency</div>{message}<section class="controls-section"><h2>Watchlist inputs</h2><form method="get"><label>Ticker and allocation<textarea name="symbols" placeholder="VTI - 50%, QQQM - 40%, SCHD - 10%" required>{escape(symbols)}</textarea></label><label>Cash available<input name="cash" value="{escape(cash)}" inputmode="decimal" placeholder="5000" required></label><input type="hidden" name="currency" value="{escape(display_currency)}"><button>Update investment plan</button></form><p class="note">Separate entries with commas. Add a percentage after a dash for every ticker, or omit percentages for an equal allocation.</p><p class="note"><strong>Connectivity:</strong> Price research depends on access to the market-data provider. A VPN, proxy, or restricted network may prevent the planner from retrieving current prices and historical ranges. If a ticker fails, disconnect from the VPN and try again.</p></section><div class="summary-grid"><div class="card"><div class="label">Cash available</div><div class="value">{available} {escape(display_currency)}</div></div><div class="card"><div class="label">Planned investment</div><div class="value">{planned} {escape(display_currency)}</div></div><div class="card"><div class="label">Cash remaining</div><div class="value">{remaining} {escape(display_currency)}</div></div></div><section class="section-watchlist"><h2>Price research and draft limit orders</h2><form class="limit-form" method="get"><label>Suggested limit overrides<textarea name="limit_overrides" placeholder="VTI: 250, QQQM: 180">{escape(limit_overrides)}</textarea></label><label>Last purchase rates<textarea name="last_purchase_rates" placeholder="VTI: 240, QQQM: 175">{escape(last_purchase_rates)}</textarea></label><div><input type="hidden" name="symbols" value="{escape(symbols)}"><input type="hidden" name="cash" value="{escape(cash)}"><input type="hidden" name="currency" value="{escape(display_currency)}"><button>Recalculate draft orders</button></div></form><p class="note">Use <code>SYMBOL: PRICE</code>, separated by commas. The default suggested limit averages the lower-quarter prices from all four history windows and makes a modest adjustment for the Friday trend. Last purchase rates are optional and are used only for comparison.</p><table><thead><tr><th>Ticker</th><th>Current</th><th>1-week high/low</th><th>2-week high/low</th><th>1-month high/low</th><th>3-month high/low</th><th>Friday trend</th><th>Allocation</th><th>Cash allocation</th><th>Suggested limit</th><th>Shares</th><th>Planned amount</th></tr></thead><tbody>{rows}</tbody></table><h3>Friday price movement</h3><table><thead><tr><th>Ticker</th><th>Latest Friday</th><th>1 week ago</th><th>2 weeks ago</th><th>1 month ago</th><th>3 months ago</th><th>Trend</th></tr></thead><tbody>{friday_rows}</tbody></table></section><section class="section-watchlist"><h2>Past purchase comparison</h2><table><thead><tr><th>Ticker</th><th>Current suggested limit</th><th>Last purchase rate</th><th>Difference</th><th>Difference %</th></tr></thead><tbody>{comparison_rows}</tbody></table><p class="note">Positive difference means the current suggested limit is higher; negative means it is lower. This is a price comparison, not a gain/loss calculation or execution forecast.</p></section>{unavailable}{congressional_notice}<section class="section-disclaimer"><h2>Method</h2><p class="note">The default suggested limit averages the lower-quarter price from the 1-week, 2-week, 1-month, and 3-month windows. Friday closes are used to classify movement over the available history: rising or falling movement adjusts the limit by 1% to avoid chasing or to improve fill probability. This is a planning heuristic, not a live bid/ask or broker execution price.</p></section></main></body></html>"""


def _comparison_row(symbol: str, current_limit: Decimal, last_purchase: Decimal | None) -> str:
    purchase_difference = _difference(current_limit, last_purchase)
    return f"<tr><td><strong>{escape(symbol)}</strong></td><td>{current_limit:,.2f}</td><td>{_format_decimal(last_purchase)}</td><td>{_format_decimal(purchase_difference[0] if purchase_difference else None)}</td><td>{_format_percent(purchase_difference[1] if purchase_difference else None)}</td></tr>"


def _friday_row(row) -> str:
    prices = row.friday_prices
    return f"<tr><td><strong>{escape(row.symbol)}</strong></td><td>{_format_decimal(prices.get('latest'))}</td><td>{_format_decimal(prices.get('1w'))}</td><td>{_format_decimal(prices.get('2w'))}</td><td>{_format_decimal(prices.get('1mo'))}</td><td>{_format_decimal(prices.get('3mo'))}</td><td>{escape(row.trend)}{f' ({row.trend_pct:+.2f}%)' if row.trend_pct is not None else ''}</td></tr>"


def _difference(current: Decimal, previous: Decimal | None) -> tuple[Decimal, Decimal] | None:
    if previous is None:
        return None
    difference = (current - previous).quantize(Decimal("0.01"))
    return difference, (difference / previous * Decimal("100")).quantize(Decimal("0.01"))


def _format_decimal(value: Decimal | None) -> str:
    return f"{value:,.2f}" if value is not None else "—"


def _format_percent(value: Decimal | None) -> str:
    return f"{value:,.2f}%" if value is not None else "—"


class _RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        _serve_request(self)

    def log_message(self, format: str, *args: object) -> None:
        return
