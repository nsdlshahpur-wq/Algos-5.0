"""Safe orchestration bridge for the seven CSIF agents and thirteen NSE skills.

The NSE skills are deterministic CLI tools, not autonomous LLM agents. This
module exposes them through an allow-listed runner and keeps their state local
to Algos 5.0. It never submits broker orders.
"""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILLS_ROOT = REPO_ROOT / "vendor" / "nse-day-trader-skills"
STATE_DIR = REPO_ROOT / "scanner-core" / "trader-india" / "data" / "nse-day-trader-state"

CSIF_AGENTS = (
    "Scout", "Cartographer", "Hunter", "Analyst",
    "Guardian", "Executioner", "Chronicler",
)

NSE_SKILLS: tuple[dict[str, Any], ...] = (
    {"id": "nse-trader", "name": "NSE Trader Router", "role": "workflow routing", "command": None},
    {"id": "nse-trader-market", "name": "Market", "role": "NIFTY, VIX, breadth, sectors, FII/DII", "command": "market"},
    {"id": "nse-trader-scanner", "name": "Scanner", "role": "NSE equity setup discovery", "command": "scanner"},
    {"id": "nse-trader-flows", "name": "Flows", "role": "FII/DII, bulk/block deals, delivery", "command": "flows"},
    {"id": "nse-trader-news", "name": "News", "role": "NSE filings and public headlines", "command": "news"},
    {"id": "nse-trader-analyst", "name": "Analyst", "role": "quarterly financial analysis", "command": "analyst"},
    {"id": "nse-trader-entry", "name": "Entry", "role": "completed 5-minute entry confirmation", "command": "entry"},
    {"id": "nse-trader-exit", "name": "Exit", "role": "stop, target, R multiple and flat-by", "command": "exit"},
    {"id": "nse-trader-timemachine", "name": "Time Machine", "role": "historical replay and bootstrap simulation", "command": "timemachine"},
    {"id": "nse-trader-budget", "name": "Budget", "role": "whole-share/lot position sizing", "command": "budget"},
    {"id": "nse-trader-risk", "name": "Risk", "role": "mandatory PASS/BLOCK ticket gate", "command": "risk"},
    {"id": "nse-trader-broker", "name": "Broker Ticket", "role": "portable manual ticket only", "command": "ticket"},
    {"id": "nse-trader-alerts", "name": "Alerts", "role": "local price/stop/target reminders", "command": "alerts"},
)

COMMAND_TO_SKILL = {item["command"]: item for item in NSE_SKILLS if item["command"]}


def agent_roster() -> dict[str, Any]:
    """Return the complete 20-component roster with truthful execution labels."""
    return {
        "total": len(CSIF_AGENTS) + len(NSE_SKILLS),
        "csif_agents": [{"name": name, "runtime": "native_csif_engine"} for name in CSIF_AGENTS],
        "day_trader_skills": [
            {**item, "runtime": "router_only" if item["command"] is None else "deterministic_cli"}
            for item in NSE_SKILLS
        ],
        "live_orders_enabled": False,
    }


def run_nse_skill(skill_id: str, args: list[str] | tuple[str, ...] = (), timeout: int = 180) -> dict[str, Any]:
    """Run one allow-listed NSE skill CLI without a shell or broker execution."""
    item = next((entry for entry in NSE_SKILLS if entry["id"] == skill_id), None)
    if item is None:
        raise ValueError(f"Unknown NSE skill: {skill_id}")
    if item["command"] is None:
        return {
            "skill_id": skill_id,
            "returncode": 0,
            "stdout": "Router only: select a specialist skill from the list.",
            "stderr": "",
            "command": None,
        }
    if not SKILLS_ROOT.is_dir():
        raise FileNotFoundError(f"Vendored skill pack not found: {SKILLS_ROOT}")
    manifest_entry = item["command"]
    manifest = SKILLS_ROOT / "skills-manifest.json"
    if not manifest.is_file():
        raise FileNotFoundError("NSE skills manifest is missing")
    import json
    data = json.loads(manifest.read_text(encoding="utf-8"))
    match = next((s for s in data["skills"] if s.get("command") == manifest_entry), None)
    if not match:
        raise ValueError(f"Command is not in the source manifest: {manifest_entry}")
    script = (SKILLS_ROOT / match["entrypoint"]).resolve()
    if SKILLS_ROOT.resolve() not in script.parents or not script.is_file():
        raise ValueError("Skill entrypoint failed path validation")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["NSE_TRADER_STATE_DIR"] = str(STATE_DIR)
    argv = [sys.executable, str(script), *[str(arg) for arg in args]]
    completed = subprocess.run(
        argv, cwd=SKILLS_ROOT, env=env, text=True,
        capture_output=True, timeout=max(1, min(int(timeout), 300)), check=False,
    )
    return {
        "skill_id": skill_id,
        "returncode": completed.returncode,
        "stdout": completed.stdout[-30000:],
        "stderr": completed.stderr[-12000:],
        "command": [Path(sys.executable).name, str(script.relative_to(SKILLS_ROOT)), *args],
    }
