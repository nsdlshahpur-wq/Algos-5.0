# Algos 5.0 — Multi-Market Foundation

This package establishes a market-neutral contract for adding exchanges and asset classes without rewriting the existing US or India scanners.

## Scope
- Canonical instrument, quote and OHLCV candle models.
- Explicit market/asset-class registry with venue, timezone and currency metadata.
- Safe defaults: research mode; paper and live execution are not enabled by default.
- Provider-neutral interfaces; existing US and India modules remain separate until individually migrated and tested.

## Market families
- India: NSE and BSE; derivatives require validated contract masters, expiry and lot sizes.
- United States: NYSE and NASDAQ; options/futures require specialized contract feeds.
- Global equities: exchange-by-exchange enablement.
- FX: spot currency pairs.
- Digital assets: spot and derivatives, venue-specific.
- Commodities: spot/benchmark data and exchange-traded futures as distinct instrument types.

A registry entry describes platform scope. It does not prove a live feed, broker route, exchange entitlement or execution adapter exists.

## Safety
- No live order routing is implemented here.
- Do not infer tradability from a data symbol.
- Validate tick size, lot size, expiry, session calendar and currency before order consideration.
- Keep separate paper ledgers and risk limits per account, market and strategy.
- Credentials belong in server-side environment variables, never source control.
