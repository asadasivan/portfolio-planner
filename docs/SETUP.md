# Setup and operations

This guide covers local setup, dashboard operation, validation, and GitHub publishing hygiene.

## Prerequisites

- Python 3.10 or later.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) for environment and dependency management.
- Internet access when refreshing a watchlist; market data is requested from Yahoo Finance.

Verify the tools are available:

```bash
python --version
uv --version
```

## Install

From a clone of the repository:

```bash
cd portfolio-planner
uv sync --extra dev
```

`uv sync` creates or updates the local `.venv` from `pyproject.toml` and `uv.lock`. Commit `uv.lock` so contributors and automated checks resolve the same dependency set.

## Run locally

```bash
uv run portfolio-entry-planner
```

Open `http://127.0.0.1:8765` in a browser. The process must remain running while the dashboard is in use. Stop it with `Ctrl+C`.

To use a different port:

```bash
uv run portfolio-entry-planner --port 8766
```

The application intentionally binds only to `127.0.0.1`. Do not expose it on a network without first adding authentication, transport security, input controls, and an appropriate threat-model review.

## Enter a watchlist

Equal allocation:

```text
VTI, QQQM, SCHD, AVUV
```

Custom allocation:

```text
VTI - 30%, QQQM - 50%, SCHD - 10%, AVUV - 10%
```

When percentages are used, provide one for every ticker and ensure the total is exactly 100%. If a ticker has no usable market data, its allocation is not reassigned automatically; review the remaining cash before relying on the plan.

Optional per-ticker suggested-limit overrides:

```text
VTI: 250, QQQM: 180
```

Leave this input blank to use the default multi-window heuristic: average the lower-quarter prices from the 1-week, 2-week, 1-month, and 3-month windows, capped at the current price. Friday closes classify recent movement; rising movement makes the limit 1% more patient, while falling movement makes it 1% more fill-oriented. An override replaces the heuristic for that ticker and recalculates whole shares, planned investment, and remaining cash. The price-research columns remain based on retrieved market data.

To compare against past data, enter optional last purchase rates and prior limit prices in the same `SYMBOL: PRICE` format. The dashboard reports dollar and percentage differences against the current suggested limit. This is a price comparison, not a realized gain/loss calculation.

## Test and validate

Run focused tests:

```bash
uv run pytest -q
```

Check source compilation:

```bash
uv run python -m compileall src
```

For a manual smoke test, start the server, enter a known ticker and a cash amount, and verify the current price, all four range columns, allocation, suggested limit, whole shares, planned investment, and remaining cash. Then enter a per-ticker override and confirm that the suggested limit and draft order totals recalculate.

## Troubleshooting

### The browser cannot reach the dashboard

Confirm that `uv run portfolio-entry-planner` is still running, then reload the local URL.

### A ticker reports an HTTP error or unavailable data

Check the ticker syntax and any required exchange suffix. External market-data responses can be delayed or unavailable, and broker quotes may differ.

### Allocation percentages are rejected

Use one percentage per ticker and make sure the total is exactly 100%. Both `SCHD - 10%` and `SCHD- 10%` are supported.

### Port 8765 is already in use

Start the server on another port, for example `uv run portfolio-entry-planner --port 8766`, then open `http://127.0.0.1:8766`.

## Before publishing

1. Run `uv run pytest -q` and `uv run python -m compileall src`.
2. Review `git status --short`; do not commit `.venv`, caches, logs, local service files, account data, or personal notes.
3. Review the README’s market-data and financial-decision limitations for accuracy.
4. Add a license that matches your intended reuse and contribution policy.
5. Enable GitHub secret scanning and dependency alerts after creating the repository.
6. Never publish brokerage exports, account information, access tokens, or data identifying your financial positions.

## Updating dependencies

After changing `pyproject.toml`:

```bash
uv sync --extra dev
uv lock
uv run pytest -q
```

Review the `uv.lock` diff before committing it.
