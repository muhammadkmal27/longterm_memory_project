"""Unit tests for Abu Hanifah Saham persistent CDP browser and chart drawing."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parent
ENGINE_DIR = ROOT_DIR / "engine"
for _p in (ROOT_DIR, ENGINE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from browser import hold_browser_open_until_closed, launch_or_reuse_browser, open_chart_context
from cdp_chart_tool import build_chart_url, draw_chart_line, get_price, resolve_stock_identity


class TestCdpBrowserAndCharting(unittest.TestCase):
    """Covers native DPI no_viewport, CDP reuse, page hold loop, and canvas drawing."""

    def test_hold_browser_open_until_closed_waits_for_all_pages(self):
        class FakePage:
            def __init__(self, on_wait):
                self._on_wait = on_wait

            def wait_for_timeout(self, ms):
                self._on_wait(ms)

        class FakeCtx:
            def __init__(self):
                self.waits = 0
                self.pages = [FakePage(self._step1), FakePage(self._step2)]

            def _step1(self, _ms):
                self.waits += 1
                self.pages.pop(0)
                raise RuntimeError("Target page, context or browser has been closed")

            def _step2(self, _ms):
                self.waits += 1
                self.pages.clear()

        ctx = FakeCtx()
        hold_browser_open_until_closed(ctx)
        self.assertEqual(ctx.waits, 2)

    def test_launch_or_reuse_browser_reuses_cdp_and_validates_url(self):
        with self.assertRaises(ValueError):
            launch_or_reuse_browser(SimpleNamespace(), "file:///C:/Windows/win.ini")

        events = []

        class FakePage:
            def goto(self, url, **_kw):
                events.append(("goto", url))

            def bring_to_front(self):
                events.append(("front",))

        class FakeCtx:
            pages = [FakePage()]

            def new_page(self):
                events.append(("new_page",))
                return FakePage()

        class FakeBrowser:
            contexts = [FakeCtx()]

            def close(self):
                events.append(("close_cdp",))

        fake_p = SimpleNamespace(
            chromium=SimpleNamespace(connect_over_cdp=lambda ep: (events.append(("cdp", ep)), FakeBrowser())[1])
        )
        with patch("browser.is_cdp_ready", return_value=True):
            reused = launch_or_reuse_browser(
                fake_p, "https://www.klsescreener.com/v2/screener", open_new_tab_when_reused=True
            )
        self.assertTrue(reused)
        self.assertIn(("new_page",), events)
        self.assertIn(("goto", "https://www.klsescreener.com/v2/screener"), events)
        self.assertIn(("front",), events)
        self.assertIn(("close_cdp",), events)

    def test_cdp_chart_tool_urls_and_canvas_drawing(self):
        self.assertEqual(resolve_stock_identity("NESTLE"), ("4707", "NESTLE"))
        self.assertEqual(build_chart_url("klse", "NESTLE"), "https://www.klsescreener.com/v2/charting/chart/4707")
        self.assertEqual(build_chart_url("tv", "NESTLE"), "https://www.tradingview.com/chart/?symbol=MYX%3ANESTLE")

        clicks, keys = [], []
        fake_canvas = SimpleNamespace(bounding_box=lambda: {"x": 100.0, "y": 100.0, "width": 800.0, "height": 500.0})
        fake_page = SimpleNamespace(
            url="https://www.tradingview.com/chart/?symbol=MYX%3ANESTLE",
            bring_to_front=lambda: None,
            locator=lambda _sel: SimpleNamespace(all=lambda: [fake_canvas]),
            keyboard=SimpleNamespace(press=lambda k: keys.append(k)),
            mouse=SimpleNamespace(click=lambda x, y: clicks.append((round(x), round(y)))),
            wait_for_timeout=lambda _ms: None,
            title=lambda: "NESTLE Chart",
        )
        fake_browser = SimpleNamespace(contexts=[SimpleNamespace(pages=[fake_page])], close=lambda: None)

        class FakeCtxMgr:
            def __enter__(self):
                return SimpleNamespace(chromium=SimpleNamespace(connect_over_cdp=lambda _ep: fake_browser))

            def __exit__(self, *args):
                return False

        with (
            patch("cdp_chart_tool.is_cdp_ready", return_value=True),
            patch("cdp_chart_tool.sync_playwright", return_value=FakeCtxMgr()),
        ):
            msg = draw_chart_line(0.25, 0.6, 0.75, 0.4, mode="trendline")
        self.assertIn("trendline dilukis", msg)
        self.assertEqual(keys, ["Alt+t"])
        self.assertEqual(clicks, [(300, 400), (700, 300)])

    def test_open_chart_context_uses_no_viewport_for_visual_native_dpi(self):
        captured = {}
        fake_p = SimpleNamespace(
            chromium=SimpleNamespace(launch_persistent_context=lambda **kw: captured.update(kw) or "CTX")
        )
        with patch("browser.is_cdp_ready", return_value=False):
            out = open_chart_context(fake_p, headless=False, viewport_size=None)
        self.assertEqual(out, "CTX")
        self.assertTrue(captured.get("no_viewport"))
        self.assertIn("--enable-unsafe-swiftshader", captured.get("ignore_default_args", []))

    def test_get_price_fetches_realtime_quote(self):
        with (
            patch("cdp_chart_tool.is_cdp_ready", return_value=False),
            patch("cdp_chart_tool.resolve_stock_identity", side_effect=lambda q: ("4707", "NESTLE") if q == "NESTLE" else ("", "")),
            patch("klse_session.load_klse_session_cookie", return_value="k=v"),
            patch("price_adjustment.fetch_realtime_quote_1m", return_value=(94.5, 93.8, 1700000000)),
        ):
            self.assertIn("NESTLE (4707): RM94.500 (Masa nyata 1m)", get_price("NESTLE"))
            self.assertIn("tidak dijumpai", get_price("UNKNOWN"))
        with (
            patch("cdp_chart_tool.is_cdp_ready", return_value=False),
            patch("cdp_chart_tool.resolve_stock_identity", return_value=("4707", "NESTLE")),
            patch("klse_session.load_klse_session_cookie", return_value=""),
            patch("price_adjustment.fetch_realtime_quote_1m", return_value=(None, None, None)),
            patch("price_adjustment.fetch_tv_history", return_value={"c": [94.2], "v": [15000]}),
        ):
            self.assertIn("NESTLE (4707): RM94.200 (Terkini/Tutup, Vol 15,000)", get_price("NESTLE"))


if __name__ == "__main__":
    unittest.main()
