# Algos 5.0 — 20-component CSIF QUANT PILOT integration

## Source packs

- Native CSIF engine and seven deterministic agents: `scanner-core/trader-india/csif/`.
- Vendored NSE Day Trader Skills (13 skill folders and their source utilities): `vendor/nse-day-trader-skills/`.
- Upstream: https://github.com/sanT-0/nse-day-trader-skills
- License: MIT. Upstream LICENSE and NOTICE files are retained in the vendored tree.
- The upstream PNG logo and upstream GitHub/plugin metadata are not copied; executable text sources, tests, manifests, reference lists, documentation and notices are included.

## Roster semantics

The target is 20 coordinated components, not 20 independent autonomous LLMs:
- 7 native CSIF deterministic agents: Scout, Cartographer, Hunter, Analyst, Guardian, Executioner, Chronicler.
- 13 upstream NSE skills: Router, Market, Scanner, Flows, News, Analyst, Entry, Exit, Time Machine, Budget, Risk, Broker Ticket, Alerts.

The NSE pack describes deterministic Python CLI skills. The Router is a dispatcher/instructions skill, not a separate process. The other 12 specialists are exposed through an allow-listed CLI bridge in `csif/agent_fusion.py`.

## Safety and execution boundaries

- CSIF Guardian remains the final deterministic gate for CSIF candidate/paper actions.
- NSE Risk skill remains the PASS/BLOCK gate before its portable manual broker-ticket workflow.
- The NSE Broker skill creates a broker-neutral manual ticket; it does not connect to or submit orders to Dhan.
- The existing Dhan tab is a separate, pre-existing integration and is not invoked by this bridge.
- No automatic live trading, auto-order routing, or AI override is added.
- NSE skills use a separate state folder: `scanner-core/trader-india/data/nse-day-trader-state/`.
- CLI calls use an allow-list and subprocess argument arrays (no shell execution). Timeouts are capped at five minutes.

## Dashboard

The dashboard adds a 20-Agent Command Center tab. It displays all 20 components and permits explicit invocation of one NSE specialist CLI with user-supplied arguments. It does not silently run all skills, and it does not fabricate market data or signals.

## Verification still required

Run the repository test suite and smoke-test each data-dependent NSE skill with live network access. Some upstream skills use public NSE/Yahoo/Screener sources whose endpoints can be delayed, rate-limited or changed. Historical simulations are not evidence of profitability.
