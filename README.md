# Portfolio Entry Planner

Portfolio Entry Planner is a local-only stock-watchlist dashboard for planning potential entries. Provide ticker symbols, available cash, and optional target allocations; it retrieves daily market data and produces a transparent whole-share limit-order scenario.

The primary workflow is: start the local dashboard, enter a watchlist and cash amount, then review current prices, historical high/low windows, allocation, suggested limits, planned shares, and remaining cash before making any independent investment decision.

## What It Does

- Runs a local dashboard bound only to `127.0.0.1`.
- Retrieves daily price data from Yahoo Finance at run time.
- Shows current price plus 5-trading-day, 2-week, 1-month, and 3-month `high/low` ranges.
- Supports equal allocation for unweighted tickers or custom percentage allocations.
- Calculates cash allocation, a multi-window suggested limit, whole shares, planned investment, and remaining cash.
- Accepts optional per-ticker suggested-limit overrides and recalculates the draft order quantities.
- Reports ticker-specific errors when market data cannot be retrieved.
- Shows a dated Congressional trading activity notice with a Capitol Trades source link.

## What It Does Not Do

- It does not execute trades or connect to a brokerage account.
- It does not log in to brokerage, market-data, or Congressional disclosure accounts.
- It does not persist watchlists, cash inputs, or account data.
- It does not perform foreign-exchange conversion, fractional-share planning, market-hours checks, or broker order validation.
- It does not provide investment, tax, legal, or trading advice.
- It does not guarantee that a suggested limit will execute or that an investment will be profitable.

## Start Here

Install [`uv`](https://docs.astral.sh/uv/) first, then clone the repository and start the dashboard:

```bash
git clone https://github.com/asadasivan/portfolio-planner.git
cd portfolio-planner
uv sync --extra dev
uv run portfolio-entry-planner
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Keep the terminal running while using the dashboard; press `Ctrl+C` to stop it.

See the [Setup and Operations Guide](docs/SETUP.md) for installation, operation, testing, troubleshooting, and publishing guidance.

## Documentation

- [Setup and Operations Guide](docs/SETUP.md): installation, dashboard operation, validation, troubleshooting, and publishing hygiene.
- [Calculation Method](#calculation-method): allocation, suggested-limit, and whole-share calculations.
- [Security and Privacy](#security-and-privacy): local binding, market-data requests, and information handling.

## Project Structure

```text
src/limit_price_planner/  market research and local dashboard server
tests/                    focused behavior tests
docs/                     setup, operations, and publishing guidance
```

## Watchlist Input

Use a comma-separated list for equal allocation:

```text
VTI, QQQM, SCHD, AVUV
```

For custom allocations, supply a percentage for every ticker. The total must equal 100%:

```text
VTI - 30%, QQQM - 50%, SCHD - 10%, AVUV - 10%
```

The planner also accepts `VTI: 30%`, `30% VTI`, and `SCHD- 10%`.

Optional per-ticker suggested limits can be entered separately from the allocation input:

```text
VTI: 250, QQQM: 180
```

Leave the override input blank to use the reference-price offset heuristic. Overrides replace the heuristic for the specified tickers and recalculate shares, planned investment, and remaining cash while preserving the current-price and high/low research columns.

## Past Purchase Comparison

The dashboard can compare the current suggested limit with past values for each ticker. Enter comma-separated values in `SYMBOL: PRICE` format for the last purchase rate. The comparison table reports dollar and percentage differences.

## Calculation Method

1. Apply the custom allocation or divide cash equally among tickers with usable data.
2. Set a candidate price for each of the 5-day, 2-week, 1-month, and 3-month windows at its low plus 25% of that window's high/low range.
3. Average those four candidates and cap the result at the current price.
4. Compare the latest Friday close with the available prior Friday history. A rising trend makes the default limit 1% more patient; a falling trend makes it 1% more fill-oriented.
5. Round the purchase quantity down to whole shares.
6. Report unallocated cash after planned purchases.

This is a planning proxy modeled on reference-price and offset patterns used by broker order tools; it is not a live bid/ask or broker execution price. The 25% position within each short-term range is this planner's heuristic, not a universal industry formula. It is not a price target, forecast, recommendation, or guarantee. Review liquidity, spreads, fees, taxes, market conditions, and your own objectives before placing an order.

The model is informed by broker documentation: [Fidelity describes buy limits as a maximum price](https://www.fidelity.com/trading/faqs-order-types), [IBKR documents bid/ask/midpoint references with offsets](https://www.ibkrguides.com/traderworkstation/define-order-preset-value.htm), and [Schwab's walk-limit tool uses bid and ask prices as the default start and end boundaries](https://www.schwab.com/content/how-to-place-walk-limit-order).

## Security and Privacy

- The dashboard listens only on `127.0.0.1`.
- Tickers are sent to Yahoo Finance to retrieve market data.
- Cash and allocation values remain in the browser-to-local-server request and are not sent to Yahoo Finance.
- No broker credentials, account connection, database, or authentication are used.

Do not expose the service to a network or place secrets in the ticker input.

## Public Repository Safety

Before pushing changes publicly, run:

```bash
uv run pytest -q
uv run python -m compileall src
git status --ignored
```

Review the [publishing checklist](docs/SETUP.md#before-publishing). Never publish brokerage exports, account information, access tokens, or data identifying your financial positions.

## Known Limitations

- Yahoo Finance data may be delayed, unavailable, incomplete, or inconsistent with broker quotes.
- A VPN, proxy, firewall, or restricted network may prevent market-data retrieval.
- The tool assumes cash and tickers share a quote currency.
- The Congressional activity section is a dated source snapshot, not a live feed.
- Suggested limits are planning outputs, not forecasts or execution instructions.
- Broker tools commonly use live bid, ask, last, or midpoint prices with user-selected offsets; this local planner uses daily data and cannot reproduce a live NBBO calculation. The 3-month window is included in the averaged history model so longer-term ETF context is represented without dominating the shorter windows.

## Disclaimer

Portfolio Entry Planner is a local market-research and decision-support tool. It helps you explore watchlist prices and whole-share allocation scenarios using public market data. It does not provide investment, tax, legal, or trading advice. Validate data and calculations independently before making financial decisions.

## Getting Help

Contact Arunkumar Sadasivan at [contact.arunsec@gmail.com](mailto:contact.arunsec@gmail.com).

## License

This project is licensed under the [MIT License](LICENSE).
