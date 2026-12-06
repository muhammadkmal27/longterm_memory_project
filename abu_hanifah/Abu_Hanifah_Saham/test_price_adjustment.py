"""Unit tests for KLSE Screener Dividend & Corporate-Action Adjusted TV fetcher."""

import io
import json
import unittest
from unittest.mock import patch

import price_adjustment as pa


class FakeResponse:
    """Minimal HTTP response context manager for mocked urllib tests."""

    def __init__(self, payload):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestPriceAdjustment(unittest.TestCase):
    """Validate parameter validation, cookie headers, and TV fetch behavior."""

    def test_validate_tv_params_happy_and_invalid(self):
        self.assertEqual(pa.validate_tv_params("0217", "D", 100), ("0217", "D", 100))
        self.assertEqual(pa.validate_tv_params(" 6742 ", "5", 7), ("6742", "5", 7))
        for bad_sym in ("", "0217;DROP", "../etc", "TOO_LONG_SYMBOL_123"):
            with self.assertRaises(ValueError):
                pa.validate_tv_params(bad_sym, "D", 100)
        for bad_res in ("", "1H", "W2"):
            with self.assertRaises(ValueError):
                pa.validate_tv_params("0217", bad_res, 100)
        for bad_days in (0, -5, 20000):
            with self.assertRaises(ValueError):
                pa.validate_tv_params("0217", "D", bad_days)

    def test_build_tv_headers_sets_dividend_and_price_cookies(self):
        adj_headers = pa.build_tv_headers(adjusted=True)
        self.assertIn("klse.tradingview.adjusted=1", adj_headers["Cookie"])
        self.assertIn("klse.tradingview.adjusted_dividend=1", adj_headers["Cookie"])
        self.assertIn("klse.tradingview.rounded_price=1", adj_headers["Cookie"])

        raw_headers = pa.build_tv_headers(adjusted=False)
        self.assertIn("klse.tradingview.adjusted=0", raw_headers["Cookie"])
        self.assertIn("klse.tradingview.adjusted_dividend=0", raw_headers["Cookie"])

    def test_fetch_tv_history_sends_adjusted_cookies_and_parses_ok(self):
        sample = {"s": "ok", "t": [1700000000], "o": [1.0], "h": [1.1], "l": [0.9], "c": [1.05], "v": [1000]}
        seen = {}

        def fake_urlopen(req, timeout=15):
            seen["url"] = req.full_url
            seen["cookie"] = req.get_header("Cookie")
            return FakeResponse(sample)

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = pa.fetch_tv_history("0217", "D", 30, adjusted=True, now_ts=1700000000)

        self.assertEqual(res, sample)
        self.assertIn("symbol=0217", seen["url"])
        self.assertIn("resolution=D", seen["url"])
        self.assertIn("klse.tradingview.adjusted_dividend=1", seen["cookie"])
        self.assertIn("klse.tradingview.adjusted=1", seen["cookie"])

    def test_fetch_tv_history_retries_and_returns_none_on_failure(self):
        calls = {"n": 0}

        def always_fail(req, timeout=15):
            calls["n"] += 1
            raise OSError("network timeout")

        with patch("urllib.request.urlopen", side_effect=always_fail), patch("time.sleep"):
            res = pa.fetch_tv_history("0217", "5", 5, retries=2)

        self.assertIsNone(res)
        self.assertEqual(calls["n"], 2)

    def test_set_session_cookie_and_realtime_quote_1m(self):
        try:
            pa.set_session_cookie("klsescreener[User]=abc123")
            hdr = pa.build_cookie_header(adjusted=True)
            self.assertIn("klsescreener[User]=abc123", hdr)
            self.assertIn("klse.tradingview.adjusted=1", hdr)

            now_ts = 1796003400  # 2026-11-30 09:50:00
            sample_1m = {"s": "ok", "t": [1796003340, 1796003400], "o": [2.03, 2.02], "h": [2.04, 2.04], "l": [2.02, 2.01], "c": [2.03, 2.02]}
            with patch("price_adjustment.fetch_tv_history", return_value=sample_1m):
                c_px, l_px, b_ts = pa.fetch_realtime_quote_1m("4197", now_ts=now_ts)
            self.assertEqual((c_px, l_px, b_ts), (2.02, 2.01, 1796003400))
        finally:
            pa.set_session_cookie("")


if __name__ == "__main__":
    unittest.main()
