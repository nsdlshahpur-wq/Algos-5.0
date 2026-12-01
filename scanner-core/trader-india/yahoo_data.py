"""Yahoo Finance OHLCV adapter for Algos 5.0 research workflows.

Yahoo Finance is an unofficial, best-effort data source. Intraday history,
availability and timestamps vary by symbol/interval. This module never
manufactures candles and never submits orders.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


try:
    import yfinance as yf
except ImportError:  # keep the rest of Algos 5.0 usable without this optional dependency
    yf = None

EXCHANGE_SUFFIX = {"NSE": ".NS", "BSE": ".BO"}
ALLOWED_INTERVALS = {
    "1m", "2m", "5m", "15m", "30m", "60m", "90m",
    "1h", "1d", "5d", "1wk", "1mo", "3mo",
}


class YahooDataError(RuntimeError):
    """Raised when Yahoo Finance cannot provide valid OHLCV data."""


@dataclass(frozen=True)
class YahooFetchConfig:
    symbol: str
    exchange: str = "NSE"
    interval: str = "5m"
    period: str = "5d"
    timezone: str | None = None


def yahoo_ticker(symbol: str, exchange: str = "NSE") -> str:
    clean = str(symbol).strip().upper()
    market = str(exchange).strip().upper()
    if not clean or any(ch.isspace() for ch in clean):
        raise ValueError("A valid ticker symbol is required")
    if market in EXCHANGE_SUFFIX:
        return clean if clean.endswith(EXCHANGE_SUFFIX[market]) else clean + EXCHANGE_SUFFIX[market]
    if market in {"US", "NYSE", "NASDAQ"}:
        return clean
    if market == "CRYPTO":
        return clean if "-" in clean else clean + "-USD"
    raise ValueError(f"Unsupported Yahoo market mapping: {exchange}")


def fetch_ohlcv(config: YahooFetchConfig, *, auto_adjust: bool = False) -> pd.DataFrame:
    """Fetch and normalize OHLCV; index is timezone-aware and sorted ascending."""
    if yf is None:
        raise YahooDataError("Install yfinance to use Yahoo Finance: pip install yfinance")
    try:
        import pandas as pd
    except ImportError as exc:
        raise YahooDataError("Install pandas to normalize Yahoo Finance data: pip install pandas") from exc
    if config.interval not in ALLOWED_INTERVALS:
        raise ValueError(f"Unsupported interval: {config.interval}")
    ticker = yahoo_ticker(config.symbol, config.exchange)
    try:
        frame = yf.download(
            ticker, period=config.period, interval=config.interval,
            auto_adjust=auto_adjust, progress=False, threads=False,
            group_by="column",
        )
    except Exception as exc:
        raise YahooDataError(f"Yahoo Finance request failed for {ticker}: {exc}") from exc
    if frame is None or frame.empty:
        raise YahooDataError(
            f"Yahoo Finance returned no candles for {ticker}; check symbol, interval and history limits"
        )
    if isinstance(frame.columns, pd.MultiIndex):
        # yfinance may return a ticker level even for a single symbol.
        frame.columns = frame.columns.get_level_values(0)
    frame = frame.rename(columns={str(c).title(): str(c).title() for c in frame.columns})
    required = ["Open", "High", "Low", "Close"]
    missing = [name for name in required if name not in frame.columns]
    if missing:
        raise YahooDataError(f"Yahoo response missing required columns: {missing}")
    if "Volume" not in frame.columns:
        frame["Volume"] = 0
    frame = frame[["Open", "High", "Low", "Close", "Volume"]].copy()
    frame.index = pd.to_datetime(frame.index, errors="coerce")
    frame = frame.loc[~frame.index.isna()]
    if frame.index.tz is None:
        # Yahoo normally supplies exchange-local/UTC-aware indices. If it does
        # not, do not silently claim an exchange timezone.
        if config.timezone is None:
            raise YahooDataError("Yahoo timestamps are timezone-naive; supply an explicit timezone")
        frame.index = frame.index.tz_localize(config.timezone)
    if config.timezone:
        frame.index = frame.index.tz_convert(config.timezone)
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    for col in required + ["Volume"]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    frame = frame.dropna(subset=required)
    frame = frame[(frame[required] > 0).all(axis=1) & (frame["Volume"] >= 0)]
    invalid_ohlc = (
        (frame["High"] < frame[["Open", "Close", "Low"]].max(axis=1))
        | (frame["Low"] > frame[["Open", "Close", "High"]].min(axis=1))
    )
    frame = frame.loc[~invalid_ohlc]
    if frame.empty:
        raise YahooDataError("No valid OHLCV candles remained after data-quality checks")
    frame.index.name = "timestamp"
    return frame


def to_csif_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert normalized data to the CSIF request contract without altering prices."""
    records = []
    for timestamp, row in frame.iterrows():
        ts = timestamp.to_pydatetime() if hasattr(timestamp, "to_pydatetime") else timestamp
        if not isinstance(ts, datetime) or ts.tzinfo is None:
            raise YahooDataError("CSIF requires timezone-aware candle timestamps")
        records.append({
            "timestamp": ts.isoformat(),
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "volume": float(row["Volume"]),
        })
    return records
