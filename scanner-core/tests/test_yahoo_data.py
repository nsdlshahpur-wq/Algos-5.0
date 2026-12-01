import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trader-india"))
from yahoo_data import YahooDataError, YahooFetchConfig, to_csif_records, yahoo_ticker


class YahooDataTests(unittest.TestCase):
    def test_india_symbol_mapping(self):
        self.assertEqual(yahoo_ticker("reliance", "NSE"), "RELIANCE.NS")
        self.assertEqual(yahoo_ticker("TCS", "BSE"), "TCS.BO")
        self.assertEqual(yahoo_ticker("RELIANCE.NS", "NSE"), "RELIANCE.NS")

    def test_us_symbol_mapping(self):
        self.assertEqual(yahoo_ticker("aapl", "NASDAQ"), "AAPL")

    def test_unknown_market_rejected(self):
        with self.assertRaises(ValueError):
            yahoo_ticker("ABC", "UNKNOWN")

    def test_timezone_required_for_csif_records(self):
        frame = pd.DataFrame(
            [{"Open": 100, "High": 102, "Low": 99, "Close": 101, "Volume": 10}],
            index=pd.DatetimeIndex(["2026-12-01 09:15:00"]),
        )
        with self.assertRaises(YahooDataError):
            to_csif_records(frame)

    def test_fetch_config_defaults_to_nse_5m(self):
        config = YahooFetchConfig(symbol="RELIANCE")
        self.assertEqual((config.exchange, config.interval), ("NSE", "5m"))


if __name__ == "__main__":
    unittest.main()
