# APEX QUANTUM — CSIF QUANT PILOT mode adapter

This directory defines the isolated integration boundary for adding Scanner 5.0's
CSIF engine as a **separate mode** inside APEX QUANTUM. It does not modify the
existing APEX mode, dashboard, strategy settings, or execution path.

## Integration status

- GitHub-side adapter contract: included in this repository.
- Algos 5.0 Streamlit dashboard: a separate `CSIF QUANT PILOT` tab is implemented for CSV-based research scans, historical backtests and explicit local paper-only execution.
- Google AI Studio APEX UI wiring: still pending access to the actual APEX app source/project; the preview URL alone is not enough to edit that host application.
- Market-data provider: supplied by the host app; this module does not invent prices.
- Execution: PAPER ONLY. No broker credentials, broker calls, or live-order endpoint.
- Strategy authority: CSIF engine owns signal, entry, stop, target and score.
  Gemini may explain/annotate a signal but must not rewrite these fields.

## Algos 5.0 dashboard mode

Open the Algos 5.0 dashboard and select the `CSIF QUANT PILOT` tab. Upload a timezone-aware 5-minute OHLCV CSV with `timestamp, open, high, low, close, volume` columns, select NSE/BSE and Intraday/Swing/Both, then run Research Scan or Backtest. Backtests require at least 700 bars. Paper opening is a separate explicit checkbox and writes only to a local CSIF JSON ledger; no broker order is transmitted. The dashboard integration is a CSV/research workflow, not a live market-data connector.

## Required host-app behavior

1. Add a mode selector with the existing APEX mode unchanged and a new
   `CSIF QUANT PILOT` mode.
2. Keep each mode's settings, watchlists, signals, journals and paper ledgers
   separate (namespace/prefix all CSIF state with `csif_`).
3. Send completed OHLCV bars to the Scanner API using the JSON contract below.
4. Display the returned agent trace, signal levels, risk decision and chart data.
5. Never expose API keys in browser code. If Gemini explanations are enabled,
   call Gemini from a server-side endpoint and treat its output as commentary only.
6. Keep the CSIF mode disabled or show a clear setup state until a trusted
   market-data feed is configured and validated.

## API contract

Request: `POST /api/v1/modes/csif/scan`

```json
{
  "symbol": "RELIANCE",
  "exchange": "NSE",
  "mode": "intraday",
  "capital": 100000,
  "execute_paper": false,
  "bars": [
    {
      "timestamp": "2026-11-27T09:15:00+05:30",
      "open": 1500.0,
      "high": 1505.0,
      "low": 1498.0,
      "close": 1503.0,
      "volume": 12000
    }
  ]
}
```

Response shape:

```json
{
  "mode": "CSIF_QUANT_PILOT",
  "execution": "PAPER_ONLY",
  "live_trading_enabled": false,
  "symbol": "NSE:RELIANCE",
  "agents": [],
  "signals": [],
  "risk": {
    "risk_per_trade_pct": 0.5,
    "max_notional_pct": 20,
    "max_total_open_risk_pct": 1,
    "daily_loss_limit_pct": 1,
    "min_reward_risk": 2,
    "min_score": 80
  }
}
```

The actual response must be produced by `run_multi_agent_scan`; the example
above documents the envelope, not a fabricated market result. Do not treat an
empty signal list as a buy/sell instruction.

## Default safety policy

- Research mode by default; paper execution requires an explicit user action.
- Per-trade risk <= 0.5% default and never above 1%.
- Maximum notional 20%; aggregate open risk <= 1%.
- Daily realized-loss stop <= 1%; minimum reward/risk 1:2; minimum score 80.
- At most two open paper positions (Guardian enforces the configured cap).
- No Dhan/MT5/other broker adapter in this integration.
- Do not claim profitability. Require real, timestamped NSE/BSE data and
  realistic fees/slippage for any performance assessment.

## Files

- `contract.json`: machine-readable request/response contract.
- `host-integration.md`: implementation checklist for the Google AI Studio host.
