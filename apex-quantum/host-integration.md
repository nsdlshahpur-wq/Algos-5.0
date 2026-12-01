# Google AI Studio host integration checklist

Use this checklist when the APEX QUANTUM source project is available.

## UI isolation

- Add a top-level mode selector: `APEX ORIGINAL` | `CSIF QUANT PILOT`.
- Preserve the current APEX route/components as-is; add CSIF as a sibling route/component.
- Persist independent settings and state keys. Suggested prefix: `csif_`.
- Show execution badge `RESEARCH` or `PAPER ONLY`; do not show a Live mode.

## Server integration

- Implement a server-side proxy endpoint `POST /api/v1/modes/csif/scan`.
- Validate the request against `contract.json`.
- Convert validated OHLCV rows using `csif.engine.parse_bars`.
- Call `csif.agents.run_multi_agent_scan` with the requested symbol/exchange/mode.
- Set `execute_paper=false` unless the user explicitly selects paper mode.
- Keep the paper ledger and journal in a CSIF-specific storage namespace.
- Return the actual agent events and candidate signals. Do not fabricate signals.

## Gemini usage

Gemini is optional commentary, not the strategy authority:
- Provide the CSIF signal and agent trace as context.
- Ask for a concise explanation, risks, and missing confirmations.
- Validate output against a strict response schema.
- Ignore any suggested changes to entry, stop, target, direction, size or Guardian decision.
- Keep Gemini API credentials server-side only.

## Market data and deployment

- Configure a licensed/reliable NSE/BSE OHLCV provider in server-side secrets.
- Reject stale, incomplete, duplicate-timestamp or invalid OHLCV data.
- Use completed candles only; identify timezone and exchange session explicitly.
- Do not use sample/demo candles for real signals or performance claims.
- Before enabling paper trading, test feed outages, duplicate requests, restart recovery,
  ledger isolation, daily-loss stop, position caps and audit journaling.

## Acceptance tests

1. Existing APEX mode loads and behaves exactly as before.
2. Switching to CSIF does not alter APEX settings, trades or history.
3. Empty/invalid/stale bars are rejected safely.
4. CSIF scan response includes the seven-agent trace and Guardian outcome.
5. Research mode never writes a paper position.
6. Paper mode can write only to the CSIF local paper ledger.
7. No UI or API path can submit a live broker order.
