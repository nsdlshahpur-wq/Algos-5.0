"""Provider-neutral market data models used by Algos 5.0."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional


class AssetClass(str, Enum):
    EQUITY = "equity"
    INDEX = "index"
    ETF = "etf"
    OPTION = "option"
    FUTURE = "future"
    FOREX = "forex"
    CRYPTO_SPOT = "crypto_spot"
    CRYPTO_FUTURE = "crypto_future"
    COMMODITY_SPOT = "commodity_spot"
    COMMODITY_FUTURE = "commodity_future"


class DataStatus(str, Enum):
    REALTIME = "realtime"
    DELAYED = "delayed"
    HISTORICAL = "historical"
    SIMULATED = "simulated"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    symbol: str
    name: str
    asset_class: AssetClass
    market_id: str
    venue: str
    currency: str
    timezone: str
    tick_size: Optional[Decimal] = None
    lot_size: Optional[Decimal] = None
    expiry: Optional[datetime] = None
    contract_multiplier: Optional[Decimal] = None
    is_tradable: bool = False


@dataclass(frozen=True)
class Candle:
    instrument_id: str
    interval: str
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    source: str
    status: DataStatus = DataStatus.UNKNOWN

    def __post_init__(self) -> None:
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("Candle timestamp must be timezone-aware")
        if min(self.open, self.high, self.low, self.close) <= 0:
            raise ValueError("OHLC prices must be positive")
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("Candle high is inconsistent with OHLC values")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("Candle low is inconsistent with OHLC values")
        if self.volume < 0:
            raise ValueError("Candle volume cannot be negative")
        if not self.source.strip():
            raise ValueError("Candle source is required")


@dataclass(frozen=True)
class Quote:
    instrument_id: str
    timestamp: datetime
    bid: Optional[Decimal]
    ask: Optional[Decimal]
    last: Optional[Decimal]
    currency: str
    source: str
    status: DataStatus = DataStatus.UNKNOWN

    def __post_init__(self) -> None:
        if self.timestamp.tzinfo is None or self.timestamp.utcoffset() is None:
            raise ValueError("Quote timestamp must be timezone-aware")
        if self.bid is not None and self.ask is not None and self.bid > self.ask:
            raise ValueError("Quote bid cannot exceed ask")
        if self.last is not None and self.last <= 0:
            raise ValueError("Quote last price must be positive")
