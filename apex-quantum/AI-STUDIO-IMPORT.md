# Google AI Studio import package — Algos 5.0 / APEX QUANTUM

This repository is the algorithm/source package. Importing it into Google AI Studio does not itself deploy or run the Python engine. Keep the Python engine on a trusted backend and let the AI Studio-generated frontend call that backend over HTTPS.

## What the host app should expose
- Existing APEX ORIGINAL mode — unchanged.
- New CSIF QUANT PILOT mode — separate route, settings, watchlist, signals and paper ledger namespace.
- Yahoo Finance data-source selector/status (default for research), with provider, ticker, interval, last candle time and data-quality status visible.
- Strategy selector: CRT + SMC + ICT fusion; Intraday / Swing / Both.
- Agent trace: seven native CSIF agents and thirteen NSE skills. Clearly label the 13 as deterministic CLI Skills, not autonomous LLM agents.
- Output: direction, entry, stop, target, score, reward/risk, Supply/Demand zones, FVG, CRT range/sweep, MSS/displacement, Guardian PASS/BLOCK and audit trace.
- Backtest panel: trade count, net P&L, win rate, max drawdown, fees, slippage and equity curve.
- Paper portfolio: positions, exposure, daily loss, trade journal and close/exit reason.

## Backend boundary
Deploy the Python engine as a separate HTTPS service. Suggested endpoints:
- `GET /health`
- `GET /api/v1/markets`
- `GET /api/v1/data/ohlcv?symbol=RELIANCE&exchange=NSE&interval=5m&period=5d`
- `POST /api/v1/modes/csif/scan`
- `POST /api/v1/modes/csif/backtest`
- `GET /api/v1/modes/csif/agents`
- `POST /api/v1/modes/csif/skills/{skill_id}/run`

All endpoints must validate inputs, enforce rate limits, cap history and return source metadata. Run the strategy and risk gate server-side. Do not put Python source execution, Yahoo scraping, secrets or paper-ledger writes in browser code.

## Strategy and agent authority
- CSIF engine calculates signal direction, entry, stop, target, zones and score.
- Guardian is a mandatory deterministic risk gate. No model may override it.
- NSE Risk Skill is an additional PASS/BLOCK check where its workflow applies.
- Gemini may summarize/explain completed results only. It cannot invent prices, change signal levels, change sizing, bypass Guardian, or submit orders.
- The 13 upstream NSE components are deterministic Skills/CLIs. Orchestrate them as explicit workflow steps; do not present them as 13 autonomous Gemini agents.

## Safety defaults
- RESEARCH is default; PAPER_ONLY requires explicit user confirmation.
- Live order endpoints remain disabled and absent from the CSIF service.
- Enforce max 0.5% default risk per trade (hard cap 1%), max 20% notional, max 1% aggregate open risk, max 1% daily loss, maximum two paper positions, minimum 1:2 reward/risk and minimum score 80.
- Never make profitability or guaranteed-accuracy claims.

## Import sequence
1. Give Google AI Studio the repository URL and this file.
2. Ask it to build the frontend as a new CSIF mode while preserving APEX ORIGINAL.
3. Deploy the Python backend separately and configure its HTTPS base URL in server-side environment settings.
4. Connect frontend API calls to the backend endpoints above.
5. Run acceptance tests from `host-integration.md` before enabling paper mode.
