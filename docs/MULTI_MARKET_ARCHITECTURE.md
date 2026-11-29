# Algos 5.0 — Multi-Market Architecture

## Objective
Build one research and paper-trading platform across asset classes while preserving market-specific data, calendars, contracts, risk and execution rules. An NSE equity, US option, FX pair, crypto perpetual and commodity future are not interchangeable.

## Target coverage

| Family | Initial scope | Market-specific requirements |
|---|---|---|
| India | NSE, BSE cash/index; derivatives after contract-master validation | IST sessions, exchange holidays, symbol/token master, tick/lot size, expiry, broker permissions |
| US | NYSE, NASDAQ equities/ETFs; options/futures separately | SIP vs IEX entitlement, US holidays, extended-hours flags, corporate actions |
| Global equities | Exchange-by-exchange | local timezone/currency, venue code, data entitlement, corporate actions |
| Forex | Major/minor spot pairs first | OTC sessions, pip precision, spread, base/quote currency |
| Crypto | Spot first; derivatives later | exchange-specific symbols, 24/7 calendar, funding, contract specifications |
| Commodities | Spot benchmarks and listed futures separately | contract month, expiry/roll, multiplier, tick value, delivery restrictions |

## Layered design
1. Market registry — countries, venues, sessions, currencies and supported instrument classes.
2. Instrument master — canonical IDs plus provider symbols, exchange tokens, tick/lot/multiplier/expiry.
3. Provider adapters — REST/WebSocket clients normalized into common models, retaining source timestamps and feed status.
4. Data quality gate — stale quotes, missing candles, bad OHLC, duplicates, out-of-order timestamps, market state and provider outages.
5. Storage and replay — raw feed archive plus normalized data for reproducible backtests.
6. Strategy layer — CSIF/CRT/SMC/ICT consumes normalized bars plus instrument/session metadata.
7. Risk engine — currency conversion, tick/lot rounding, contract multiplier, leverage/margin, fees and per-market exposure.
8. Execution adapters — paper broker first; live routes isolated by broker, venue and account.
9. Observability — feed health, latency, rejected data, order lifecycle, reconciliation and audit trail.

## Data-provider plan
Twelve Data is a candidate unified research-data adapter: its official documentation describes REST/WebSocket coverage for equities, forex, crypto, ETFs and commodities. Coverage and real-time status depend on instrument and subscription tier. Documentation: https://twelvedata.com/docs and https://twelvedata.com/market-data.

Use specialist/broker feeds where required:
- India: broker/exchange-authorized feed; evaluate Dhan API and exchange entitlements. A generic data vendor is not an order router.
- US: distinguish consolidated SIP from IEX-only feeds; label source and entitlement on every quote.
- Crypto: venue-native APIs; preserve venue and aggregation policy.
- FX/commodities: identify whether the instrument is OTC spot, benchmark, CFD or exchange-traded future.

## Non-negotiable safety gates
- Research is the default.
- Paper trading requires explicit selection and a separate ledger per market.
- Live execution remains disabled until broker integration, exchange permissions, instrument master, risk controls, kill switch, reconciliation and user authorization are independently tested.
- Gemini/LLM output is commentary only; it cannot change deterministic entry, stop, target, sizing or Guardian risk decisions.
- A data symbol does not establish legal availability or tradability in the user's jurisdiction.
- Never store API keys, broker tokens or static-IP credentials in source control.

## Delivery plan
- P0 Foundation: canonical models, registry, safety config and tests (this PR).
- P1 Data connectors: India/Dhan and US feed review; add Twelve Data research adapter behind feature flags.
- P2 Global instruments: forex, crypto spot, global equities and commodity reference feeds.
- P3 Backtest parity: fees, spread, slippage, currency conversion, corporate actions, expiry/roll and sessions.
- P4 Paper trading: fills, partial fills, rejects, disconnect recovery and reconciliation.
- P5 Live readiness: independent test evidence and explicit approval; no automatic promotion from paper to live.

## Acceptance criteria before calling a market supported
1. Provider and data license confirmed for intended use.
2. Live/delayed/historical status visible per instrument and quote.
3. Exchange calendar and timezone tests pass.
4. Tick size, lot size, expiry and multiplier validated.
5. Historical replay and out-of-sample backtest completed with realistic costs.
6. Paper fills, rejects, partial fills, disconnect recovery and reconciliation tested.
7. Market-specific risk limits and kill switch verified.
8. Exact provider, exchange coverage, limitations and subscription tier documented.

A market marked planned or foundation_only is not production-ready.
