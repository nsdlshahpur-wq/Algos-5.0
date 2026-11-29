# CSIF CRT-SMC-ICT Fusion Engine

An isolated strategy module for Scanner 5.0's NSE/BSE engine. The existing US
scanner is untouched. Initial execution mode is paper-only.

## Final configuration

- CRT reference windows: previous completed 15-minute and 1-hour candles.
- Intraday execution: completed 5-minute bars.
- Swing execution: completed 1-hour bars resampled from 5-minute source data.
- Directional filter: 1-hour 20/50 SMA alignment and fast-average slope.
- Sequence: CRT sweep and close back into range -> SMC MSS -> displacement ->
  three-candle FVG -> later FVG retest -> active Supply/Demand zone retest.
- Demand zone: last bearish candle before a confirmed bullish displacement;
  Supply zone: last bullish candle before a confirmed bearish displacement.
  Zone bounds use the candle wick and body edge, and a close through the distal
  boundary invalidates the zone.
- FVG and Supply/Demand ranges must overlap for a qualified entry. The signal
  payload returns `sd_zone_type`, `sd_zone_low`, `sd_zone_high`, and
  `sd_zone_created_at` so the chart layer can draw and label the rectangle.
- Stop is placed beyond the more conservative of the CRT sweep extreme and
  the relevant Supply/Demand zone edge.
- Entry reference: FVG midpoint. Historical simulation attempts a next-bar
  open fill only if that open remains inside the FVG.
- Minimum score: 80/100. Supply/Demand detection, active-zone retest and FVG
  overlap are mandatory sequence gates; a score cannot
  override a missing CRT sweep, MSS, displacement, FVG or retest.
- Minimum reward/risk: 1:2.
- Conservative research defaults: 0.5% capital risk per trade, 20% maximum
  notional, 1% daily realized loss stop, maximum two trades per day.
- Universe: validated NSE/BSE cash-equity symbols. Exclude suspended,
  stale-feed, SME/illiquid and invalid symbols from production scans.

## Multi-agent workflow and chart output

A deterministic QUANT PILOT-inspired orchestration layer is available in
`csif/agents.py`. It runs Scout, Cartographer, Hunter, Analyst, Guardian,
Executioner and Chronicler roles. In this first NSE/BSE adaptation, all
agents are deterministic and auditable; there is no external LLM dependency.
Guardian is a hard gate. Executioner can only write to the local PAPER_ONLY
ledger and is disabled unless explicitly requested.

The optional `csif/visualizer.py` renderer creates a self-contained HTML
candlestick chart with CRT range, FVG and Supply/Demand rectangles plus Entry,
Stop and Target levels.

CLI examples (from `scanner-core/trader-india`):

    python csif_cli.py --csv data/RELIANCE-5m.csv --symbol RELIANCE --exchange NSE --mode both --action scan --multi-agent --paper-journal output/csif-agent-journal.jsonl --output output/csif-agent-report.json

    python csif_cli.py --csv data/RELIANCE-5m.csv --symbol RELIANCE --exchange NSE --mode intraday --action scan --multi-agent --chart-output output/reliance-csif-chart.html --output output/reliance-csif-agent-report.json

    python csif_cli.py --csv data/RELIANCE-5m.csv --symbol RELIANCE --exchange NSE --mode intraday --action scan --paper-open-first-signal --paper-ledger output/csif-paper-ledger.json --paper-journal output/csif-agent-journal.jsonl

The last command requests a paper position, but only after Guardian approval.
It does not submit any live order. Supply today's realized P&L with
`--daily-realized-pnl` so the daily loss gate includes trades opened outside
this local session.

## Python interface

Run from the scanner-core directory with trader-india on PYTHONPATH:

- parse_bars(rows) validates and sorts OHLCV input.
- scan(bars, symbol, exchange, modes) returns signal dictionaries.
- run_backtest(...) returns trades, net P&L, win rate, profit factor and
  drawdown.
- open_paper_position(...), mark_paper_positions(...) and
  close_paper_position(...) manage a local JSON ledger.

Example:

    import csv
    from csif.engine import parse_bars, scan

    with open("trader/RELIANCE-5m.csv", newline="", encoding="utf-8-sig") as f:
        bars = parse_bars(csv.DictReader(f))
    signals = scan(bars, "RELIANCE", "NSE", modes=("intraday", "swing"))
    print(signals)

## CLI examples

Run from the scanner-core/trader-india directory:

    python csif_cli.py --csv data/RELIANCE-5m.csv --symbol RELIANCE --exchange NSE --mode both --action scan --output output/reliance-signals.json

    python csif_cli.py --csv data/RELIANCE-5m.csv --symbol RELIANCE --exchange NSE --mode intraday --action backtest --capital 100000 --risk-pct 0.5 --fee-bps 5 --slippage-bps 5 --output output/reliance-backtest.json

For a batch scan, put one symbol's timestamped 5-minute CSV in each file
inside a directory, using filenames such as RELIANCE-5m.csv and TCS-5m.csv:

    python csif_cli.py --data-dir data/nse-5m --exchange NSE --mode both --action scan --output output/nse-csif-signals.json

A batch backtest runs each symbol independently; it is not yet a combined
portfolio-level simulation with shared capital or correlation constraints.

To explicitly open the first qualified signal in the local paper ledger, add
--paper-open-first-signal to a scan command. This does not connect to Dhan or
send an order. CSV columns must include timestamp, open, high, low, close and
volume; timestamps must be timezone-consistent and bars must be 5-minute.

## Backtest protocol

1. Begin with the NIFTY 50 constituent universe and five years of 5-minute
   history where licensed and complete data is available.
2. Run intraday and swing modes separately, then combine only after each has
   independent results.
3. Test NSE and BSE separately with exchange-qualified instrument identifiers.
4. Use chronological train/validation/test periods. Freeze rules before the
   final out-of-sample test.
5. Model brokerage, STT, exchange charges, GST, stamp duty, slippage, gaps,
   corporate actions and delisted constituents. The fixed bps cost in this
   prototype is only a placeholder.
6. Report trade count, win rate, profit factor, expectancy, maximum drawdown,
   average holding time, exposure, symbol concentration, daily loss breaches
   and out-of-sample results.
7. Run parameter sensitivity and ablation tests. Do not optimize only for
   win rate.

## Limitations before production

- This is a deterministic research prototype, not a validated profitable
  strategy.
- Historical replay is computationally heavier than the existing daily
  breakout baseline; begin with a small symbol sample.
- The initial event model uses completed bars and next-bar FVG fills. It does
  not model queue priority, partial fills, market impact or intrabar ticks.
- If stop and target both touch in one OHLC bar, the backtest assumes the
  stop occurs first.
- Resampling assumes regular 5-minute bars anchored to the NSE/BSE 09:15
  session open. Missing bars can invalidate an aggregate candle.
- No WebSocket stream, automatic broker order or live execution is included.
