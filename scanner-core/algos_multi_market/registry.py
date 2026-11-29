"""Static market catalogue. Entries describe scope, not feed entitlement."""
from __future__ import annotations
from typing import Any

MARKETS: dict[str, dict[str, Any]] = {
    "india": {"name": "India", "country": "IN", "timezone": "Asia/Kolkata", "currency": "INR", "venues": ["NSE", "BSE"], "asset_classes": ["equity", "index", "etf", "option", "future"], "status": "foundation_only", "provider_adapters": []},
    "united_states": {"name": "United States", "country": "US", "timezone": "America/New_York", "currency": "USD", "venues": ["NYSE", "NASDAQ", "CBOE"], "asset_classes": ["equity", "index", "etf", "option", "future"], "status": "legacy_us_adapter_exists_review_required", "provider_adapters": ["yahoo_finance_unofficial"]},
    "global_equities": {"name": "Global Equities", "country": "GLOBAL", "timezone": "exchange_local", "currency": "instrument_currency", "venues": [], "asset_classes": ["equity", "index", "etf"], "status": "planned", "provider_adapters": []},
    "forex": {"name": "Foreign Exchange", "country": "GLOBAL", "timezone": "UTC", "currency": "quote_currency", "venues": ["OTC"], "asset_classes": ["forex"], "status": "planned", "provider_adapters": []},
    "crypto": {"name": "Digital Assets", "country": "GLOBAL", "timezone": "UTC", "currency": "quote_currency", "venues": [], "asset_classes": ["crypto_spot", "crypto_future"], "status": "planned", "provider_adapters": []},
    "commodities": {"name": "Commodities", "country": "GLOBAL", "timezone": "exchange_local", "currency": "contract_currency", "venues": [], "asset_classes": ["commodity_spot", "commodity_future"], "status": "planned", "provider_adapters": []},
}


def get_market(market_id: str) -> dict[str, Any]:
    try:
        return MARKETS[market_id.lower()]
    except KeyError as exc:
        raise KeyError(f"Unknown market_id: {market_id}") from exc


def list_markets() -> list[dict[str, Any]]:
    return [{"id": key, **value} for key, value in MARKETS.items()]
