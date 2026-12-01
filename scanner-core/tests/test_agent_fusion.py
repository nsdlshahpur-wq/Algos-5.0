from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trader-india"))
from csif.agent_fusion import CSIF_AGENTS, NSE_SKILLS, agent_roster, run_nse_skill


def test_roster_has_seven_csif_and_thirteen_nse_skills():
    roster = agent_roster()
    assert len(CSIF_AGENTS) == 7
    assert len(NSE_SKILLS) == 13
    assert roster["total"] == 20
    assert roster["live_orders_enabled"] is False


def test_router_does_not_spawn_a_process():
    result = run_nse_skill("nse-trader")
    assert result["returncode"] == 0
    assert result["command"] is None
