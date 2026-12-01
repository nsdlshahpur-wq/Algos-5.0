import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trader-india"))
from yahoo_data import YahooDataError, YahooFetchConfig, to_csif_records, yahoo_ticker


class OneRowFrame:
    def iterrows(self):
        yield datetime(2026, 12, 1, 9, 15, tzinfo=timezone.utc), {
            "Open": 100, "High": 102, "Low": 99, "Close": 101, "Volume": 10
        }


class NaiveTimestampFrame:
    def iterrows(self):
        yield datetime(2026, 12, 1, 9, 15), {
            "Open": 100, "High": 102, "Low": 99, "Close": 101, "Volume": 10
        }


class YahooDataTests(unittest.TestCase):
    def test_india_symbol_mapping(self):
        self.assertEqual(yahoo_ticker("reliance", "NSE"), "RELIANCE.NS")
        self.assertEqual(yahoo_ticker("TCS", "BSE"), "TCS.BO")
        self.assertEqual(yahoo_ticker("RELIANCE.NS", "NSE"), "RELIANCE.NS")

    def test_us_symbol_mapping(self):
        self.assertEqual(yahoo_ticker("aapl", "NASDAQ"), "AAPL")

    def test_crypto_symbol_mapping(self):
        self.assertEqual(yahoo_ticker("BTC", "CRYPTO"), "BTC-USD")

    def test_unknown_market_rejected(self):
        with self.assertRaises(ValueError):
            yahoo_ticker("ABC", "UNKNOWN")

    def test_timezone_required_for_csif_records(self):
        with self.assertRaises(YahooDataError):
            to_csif_records(NaiveTimestampFrame())

    def test_timezone_aware_records_preserve_timestamp(self):
        records = to_csif_records(OneRowFrame())
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["open"], 100.0)
        self.assertTrue(records[0]["timestamp"].endswith("+00:00"))

    def test_fetch_config_defaults_to_nse_5m(self):
        config = YahooFetchConfig(symbol="RELIANCE")
        self.assertEqual((config.exchange, config.interval), ("NSE", "5m"))


if __name__ == "__main__":
    unittest.main()
