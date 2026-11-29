import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trader-india"))
from csif.engine import Bar
from csif.agents import AgentPolicy, run_multi_agent_scan
from csif.visualizer import render_chart_html


class CSIFMultiAgentTests(unittest.TestCase):
    def make_bars(self):
        start = datetime(2026, 1, 1, 9, 15)
        return [Bar(start + timedelta(minutes=5*i), 100+i*.1, 101+i*.1, 99+i*.1, 100.2+i*.1, 100)
                for i in range(80)]

    def test_pipeline_is_research_only_by_default(self):
        result = run_multi_agent_scan(self.make_bars(), "RELIANCE", "NSE")
        self.assertEqual(result["mode"], "RESEARCH_ONLY")
        self.assertFalse(result["live_execution"])
        self.assertEqual(result["paper_opened_count"], 0)

    def test_policy_rejects_unsafe_risk_values(self):
        policy = AgentPolicy()
        self.assertEqual(policy.risk_per_trade_pct, 0.5)
        self.assertEqual(policy.max_total_open_risk_pct, 1.0)
        self.assertEqual(policy.max_open_positions, 2)
        with self.assertRaises(ValueError):
            AgentPolicy(risk_per_trade_pct=1.5)
        with self.assertRaises(ValueError):
            AgentPolicy(max_open_positions=3)

    def test_visualizer_renders_zone_chart(self):
        signal = {
            "symbol": "RELIANCE", "exchange": "NSE", "direction": "BULLISH",
            "timestamp": "2026-01-01T10:00:00", "entry_reference": 100,
            "stop": 98, "target": 104, "risk_reward": 2, "score": 90,
            "crt_source": "15M", "crt_high": 103, "crt_low": 99,
            "fvg_low": 99.5, "fvg_high": 100.5, "sd_zone_type": "DEMAND",
            "sd_zone_low": 98.5, "sd_zone_high": 100.2,
            "sd_zone_created_at": "2026-01-01T09:30:00",
        }
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "chart.html")
            render_chart_html(self.make_bars(), [signal], path)
            html = Path(path).read_text(encoding="utf-8")
            self.assertIn("Supply/Demand", html)
            self.assertIn("FVG", html)
            self.assertIn("DEMAND", html)
            self.assertIn("<svg", html)


if __name__ == "__main__":
    unittest.main()
