import unittest
from datetime import datetime, timezone
from decimal import Decimal

from algos_multi_market.models import Candle, DataStatus
from algos_multi_market.registry import get_market, list_markets


class MultiMarketFoundationTests(unittest.TestCase):
    def test_registry_includes_market_families(self):
        ids = {item["id"] for item in list_markets()}
        self.assertTrue({"india", "united_states", "global_equities", "forex", "crypto", "commodities"} <= ids)

    def test_india_registry_has_nse_and_bse(self):
        self.assertEqual(get_market("india")["venues"], ["NSE", "BSE"])

    def test_candle_requires_timezone_aware_timestamp(self):
        with self.assertRaises(ValueError):
            Candle("AAPL", "5m", datetime(2026, 1, 1), Decimal("10"), Decimal("11"), Decimal("9"), Decimal("10"), Decimal("100"), "unit-test")

    def test_candle_rejects_inconsistent_ohlc(self):
        with self.assertRaises(ValueError):
            Candle("AAPL", "5m", datetime(2026, 1, 1, tzinfo=timezone.utc), Decimal("10"), Decimal("9"), Decimal("8"), Decimal("10"), Decimal("100"), "unit-test", DataStatus.HISTORICAL)


if __name__ == "__main__":
    unittest.main()
