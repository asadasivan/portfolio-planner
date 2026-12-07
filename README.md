# Portfolio Entry Planner

Portfolio Entry Planner is a local-only stock-watchlist dashboard for planning entries. Provide ticker symbols, cash available, and optional target allocations; it retrieves daily market data and produces a transparent whole-share limit-order scenario.

It is decision support—not a trading system. It does not access brokerage accounts, place orders, persist watchlists, or guarantee execution or profit.

## Features

- Local dashboard bound only to `127.0.0.1`.
- Current price plus 5-trading-day, 2-week, 1-month, and 3-month `high/low` ranges.
- A dated Congressional trading activity notice with a Capitol Trades source link.
- Equal allocation for unweighted tickers or custom percentage allocations.
- Cash allocation, suggested limit, whole shares, planned investment, and remaining cash.
- Per-ticker error reporting when market data cannot be retrieved.
- Python standard library at runtime; `uv` for development and environment management.

## Quick start

Prerequisites: Python 3.10 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/asadasivan/portfolio-planner.git
cd portfolio-planner
uv sync --extra dev
uv run portfolio-entry-planner
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Keep the terminal running while using the dashboard; press `Ctrl+C` to stop it.

See [Setup](docs/SETUP.md) for installation, testing, troubleshooting, and publishing guidance.

## Watchlist input

Use a comma-separated list for equal allocation:

```text
VTI, QQQM, SCHD, AVUV
```

For custom allocations, supply a percentage for every ticker. The total must equal 100%:

```text
VTI - 30%, QQQM - 50%, SCHD - 10%, AVUV - 10%
```

The planner also accepts `VTI: 30%`, `30% VTI`, and `SCHD- 10%`.

## Calculation method

1. Apply the custom allocation or divide cash equally among tickers with usable data.
2. Set the suggested limit to the 3-month low plus 25% of the 3-month high/low range, capped at the current price.
3. Round the purchase quantity down to whole shares.
4. Report unallocated cash after planned purchases.

This deterministic heuristic is not a price target, forecast, recommendation, or guarantee. Review liquidity, spreads, fees, taxes, market conditions, and your own objectives before placing an order.

## Market-data limitations

The application requests daily chart data from Yahoo Finance at run time. Data can be delayed, unavailable, incomplete, or different from a broker quote. The tool assumes cash and tickers share a quote currency; it does not perform FX conversion, fractional-share planning, market-hours checks, or broker order validation.

## Security and privacy

- The dashboard listens only on `127.0.0.1`.
- Tickers are sent to Yahoo Finance to retrieve market data.
- Cash and allocation values remain in the browser-to-local-server request and are not sent to Yahoo Finance.
- No broker credentials, account connection, database, or authentication are used.

Do not expose the service to a network or place secrets in the ticker input.

## Development

```bash
uv sync --extra dev
uv run pytest -q
uv run python -m compileall src
```

Before publishing, review [the setup checklist](docs/SETUP.md#before-publishing).

## Project layout

```text
src/limit_price_planner/  Market research and local dashboard server
tests/                    Focused behavior tests
docs/                     Setup and maintenance guidance
```

## License

No license has been selected. Add one before publishing if you want others to reuse or contribute to the project.
