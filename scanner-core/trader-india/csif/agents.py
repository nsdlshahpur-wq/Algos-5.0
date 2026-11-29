"""QUANT PILOT-inspired, deterministic multi-agent orchestration for CSIF.

Agents are deliberately rule-based in this first NSE/BSE implementation.
No LLM or broker call is made here. Guardian is a hard gate; Executioner
can only create a local PAPER_ONLY ledger position.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import math

from .engine import Bar, scan
from .paper import open_paper_position, _load as load_paper_ledger


@dataclass(frozen=True)
class AgentPolicy:
    risk_per_trade_pct: float = 0.5
    max_notional_pct: float = 20.0
    max_total_open_risk_pct: float = 1.0
    daily_loss_limit_pct: float = 1.0
    max_open_positions: int = 2
    min_reward_risk: float = 2.0
    min_score: int = 80

    def __post_init__(self) -> None:
        if not 0 < self.risk_per_trade_pct <= 1:
            raise ValueError("risk_per_trade_pct must be >0 and <=1%")
        if not 0 < self.max_notional_pct <= 20:
            raise ValueError("max_notional_pct must be >0 and <=20%")
        if not 0 < self.max_total_open_risk_pct <= 1:
            raise ValueError("max_total_open_risk_pct must be >0 and <=1%")
        if not 0 < self.daily_loss_limit_pct <= 1:
            raise ValueError("daily_loss_limit_pct must be >0 and <=1%")
        if not 1 <= self.max_open_positions <= 2:
            raise ValueError("max_open_positions must be 1 or 2")
        if self.min_reward_risk < 2:
            raise ValueError("min_reward_risk cannot be below 1:2")
        if not 80 <= self.min_score <= 100:
            raise ValueError("min_score must be between 80 and 100")


def _event(name: str, status: str, detail: str, **data: Any) -> dict[str, Any]:
    return {"agent": name, "status": status, "detail": detail, **data}


def _chronicle(path: str | None, record: dict[str, Any]) -> None:
    if not path:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def run_multi_agent_scan(
    bars: list[Bar],
    symbol: str,
    exchange: str = "NSE",
    modes: tuple[str, ...] = ("intraday", "swing"),
    *,
    policy: AgentPolicy | None = None,
    capital: float = 100000.0,
    daily_realized_pnl: float = 0.0,
    execute_paper: bool = False,
    paper_ledger: str = "trader/csif-paper-ledger.json",
    journal_path: str | None = None,
) -> dict[str, Any]:
    """Run Scout -> Cartographer -> Hunter -> Analyst -> Guardian -> Executioner -> Chronicler.

    Execution is disabled unless execute_paper=True. Even then, only the local
    PAPER_ONLY ledger is used. There is intentionally no live broker adapter.
    """
    rules = policy or AgentPolicy()
    if capital <= 0:
        raise ValueError("capital must be positive")
    if not bars:
        raise ValueError("at least one completed OHLCV bar is required")

    ordered = sorted(bars, key=lambda bar: bar.timestamp)
    events: list[dict[str, Any]] = [
        _event("Scout", "PASS", f"Validated {len(ordered)} bars for {exchange}:{symbol}",
               bar_count=len(ordered), last_bar=ordered[-1].timestamp.isoformat())
    ]
    candidates = scan(ordered, symbol, exchange, modes, rules.min_score, rules.min_reward_risk)
    events.append(_event("Cartographer", "PASS" if candidates else "INFO",
                         f"Mapped CRT, FVG and Supply/Demand context for {len(candidates)} candidate(s)",
                         zones=["CRT", "FVG", "SUPPLY_DEMAND"]))
    events.append(_event("Hunter", "PASS" if candidates else "NO_SETUP",
                         f"CSIF engine produced {len(candidates)} qualified setup(s)",
                         candidate_count=len(candidates)))

    results: list[dict[str, Any]] = []
    ledger = load_paper_ledger(paper_ledger, capital) if execute_paper else None
    for candidate in candidates:
        agent_log = list(events)
        required = {"1H bias aligned", "SMC MSS", "ICT displacement", "FVG retest"}
        confirmations = set(candidate.get("confirmations", []))
        sd_confirmation = any("zone retest + FVG overlap" in item for item in confirmations)
        analyst_ok = required.issubset(confirmations) and sd_confirmation and int(candidate["score"]) >= rules.min_score
        agent_log.append(_event("Analyst", "PASS" if analyst_ok else "REJECT",
                                "Deterministic checklist review; entry and stop remain pinned to CSIF engine values",
                                score=int(candidate["score"]), confirmations=candidate["confirmations"]))

        entry, stop, target = (float(candidate[k]) for k in ("entry_reference", "stop", "target"))
        direction = candidate["direction"]
        risk_per_share = entry - stop if direction == "BULLISH" else stop - entry
        reward = target - entry if direction == "BULLISH" else entry - target
        rr = reward / risk_per_share if risk_per_share > 0 else 0.0
        qty_by_risk = math.floor(capital * rules.risk_per_trade_pct / 100 / risk_per_share) if risk_per_share > 0 else 0
        qty_by_notional = math.floor(capital * rules.max_notional_pct / 100 / entry) if entry > 0 else 0
        quantity = min(qty_by_risk, qty_by_notional)
        existing_positions = ledger.get("positions", []) if ledger else []
        existing_risk = sum(float(p.get("max_loss_estimate", 0)) for p in existing_positions)
        candidate_risk = quantity * max(0.0, risk_per_share)
        daily_loss_hit = daily_realized_pnl <= -(capital * rules.daily_loss_limit_pct / 100)
        same_symbol_open = any(p.get("symbol") == symbol and p.get("exchange") == exchange
                               for p in existing_positions)
        guard_reasons = []
        if not analyst_ok:
            guard_reasons.append("Analyst checklist rejected the setup")
        if risk_per_share <= 0 or reward <= 0 or rr + 1e-9 < rules.min_reward_risk:
            guard_reasons.append(f"Invalid geometry or RR below 1:{rules.min_reward_risk:g}")
        if quantity < 1:
            guard_reasons.append("Position size is zero under risk/notional caps")
        if daily_loss_hit:
            guard_reasons.append("Daily realized-loss limit reached")
        if ledger is not None and len(existing_positions) >= rules.max_open_positions:
            guard_reasons.append("Maximum open paper positions reached")
        if ledger is not None and same_symbol_open:
            guard_reasons.append("An open paper position already exists for this symbol/exchange")
        if (candidate_risk + existing_risk) > capital * rules.max_total_open_risk_pct / 100 + 1e-9:
            guard_reasons.append("Aggregate open risk would exceed portfolio risk cap")
        approved = not guard_reasons
        agent_log.append(_event("Guardian", "APPROVED" if approved else "VETO",
                                "All hard risk gates passed" if approved else "; ".join(guard_reasons),
                                quantity=quantity, estimated_risk=round(candidate_risk, 2),
                                reward_risk=round(rr, 2), checks={
                                    "daily_loss_limit": not daily_loss_hit,
                                    "position_size": quantity >= 1,
                                    "max_open_positions": ledger is None or len(existing_positions) < rules.max_open_positions,
                                    "no_duplicate_symbol": ledger is None or not same_symbol_open,
                                    "aggregate_risk": candidate_risk + existing_risk <= capital * rules.max_total_open_risk_pct / 100 + 1e-9,
                                }))

        paper_position = None
        if execute_paper and approved:
            # The paper ledger repeats its own sizing and hard validation.
            paper_position = open_paper_position(
                paper_ledger, candidate, capital,
                risk_pct=rules.risk_per_trade_pct,
                max_notional_pct=rules.max_notional_pct,
                max_total_risk_pct=rules.max_total_open_risk_pct,
                max_open_positions=rules.max_open_positions,
            )
            ledger = load_paper_ledger(paper_ledger, capital)
            agent_log.append(_event("Executioner", "PAPER_OPENED",
                                    "Opened in local PAPER_ONLY ledger; no broker order was sent",
                                    position=paper_position))
        else:
            agent_log.append(_event("Executioner", "NOT_SENT",
                                    "Paper execution disabled or Guardian vetoed; no order was sent"))

        result = {"signal": candidate, "approved": approved,
                  "veto_reasons": guard_reasons, "paper_position": paper_position,
                  "agents": agent_log}
        results.append(result)
        journal_record = {
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "symbol": symbol, "exchange": exchange,
            "signal_id": f"{exchange}:{symbol}:{candidate['mode']}:{candidate['timestamp']}",
            "approved": approved, "paper_opened": paper_position is not None,
            "veto_reasons": guard_reasons, "score": candidate["score"],
            "direction": candidate["direction"], "entry": entry, "stop": stop,
            "target": target, "agents": agent_log,
        }
        _chronicle(journal_path, journal_record)

    if not candidates:
        _chronicle(journal_path, {
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "symbol": symbol, "exchange": exchange, "candidate_count": 0,
            "agents": events,
        })
    return {
        "system": "CSIF Multi-Agent",
        "mode": "PAPER_ONLY" if execute_paper else "RESEARCH_ONLY",
        "symbol": symbol, "exchange": exchange,
        "policy": rules.__dict__,
        "candidate_count": len(candidates),
        "approved_count": sum(1 for item in results if item["approved"]),
        "paper_opened_count": sum(1 for item in results if item["paper_position"]),
        "results": results,
        "agents": events,
        "live_execution": False,
    }
