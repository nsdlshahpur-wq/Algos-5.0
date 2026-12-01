# Yahoo Finance data provider — APEX QUANTUM

## Role
Yahoo Finance is the default research-data adapter for Algos 5.0 / CSIF QUANT PILOT. The adapter is in `scanner-core/trader-india/yahoo_data.py`. It retrieves OHLCV candles, normalizes timestamps and rejects malformed price rows. It does not create synthetic candles or execute trades.

## Market symbol mapping
- NSE: `RELIANCE` → `RELIANCE.NS`
- BSE: `RELIANCE` → `RELIANCE.BO`
- US: use the Yahoo ticker as supplied (for example `AAPL`, `MSFT`)
- Crypto: append `-USD` when no quote currency is supplied.

## Default CSIF feed
- Market: NSE
- Interval: 5 minutes
- History request: 5 days (Yahoo intraday history is restricted and may vary)
- Timestamp timezone: preserve Yahoo's timezone-aware index; convert to exchange timezone only when explicitly configured.
- Required fields: timestamp, open, high, low, close, volume.

## API handoff
The host backend should call `fetch_ohlcv(YahooFetchConfig(...))`, then `to_csif_records(frame)`, and pass the records to the CSIF scan service. The browser must not call Yahoo directly as a trusted source or hold provider credentials. Validate symbol, market, interval and maximum bar count server-side.

## Data quality gates
1. Reject empty responses, missing OHLC columns, invalid prices and negative volume.
2. Reject duplicate timestamps (keep the last provider row) and sort ascending.
3. Require timezone-aware timestamps before CSIF evaluation.
4. Require completed candles only; do not treat the currently forming candle as confirmed. The host must apply exchange-session and candle-close rules.
5. Record provider, ticker, retrieval time, interval, first/last candle and row count in every scan audit record.
6. If Yahoo returns stale, incomplete, throttled or unavailable data, show a data error and do not emit a trade signal.

## Important limitations
Yahoo Finance is an unofficial, best-effort source, not an exchange-authorized guaranteed real-time feed. Intraday retention, quote freshness, symbol coverage and adjusted-price behavior can change. Use this adapter for research and paper testing only. Validate against an approved market-data provider before operational use.

## Install
```bash
pip install yfinance pandas
```
