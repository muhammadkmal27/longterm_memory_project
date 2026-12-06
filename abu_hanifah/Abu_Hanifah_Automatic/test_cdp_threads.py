"""Unit tests for Threads CDP Chrome helper (port 9223) enabling Playwright MCP reuse."""

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from cdp_helper import is_safe_threads_url, launch_or_reuse_threads, open_threads_context


class TestThreadsCdpBrowser(unittest.TestCase):
    """Covers Threads CDP URL validation, native DPI args, and port 9223 reuse."""

    def test_threads_url_validation_blocks_ssrf(self) -> None:
        self.assertTrue(is_safe_threads_url("https://www.threads.com/@abu"))
        self.assertFalse(is_safe_threads_url("http://127.0.0.1:8080/admin"))
        self.assertFalse(is_safe_threads_url("file:///C:/Windows/win.ini"))

    def test_open_threads_context_and_cdp_reuse(self) -> None:
        captured = {}
        fake_p = SimpleNamespace(
            chromium=SimpleNamespace(launch_persistent_context=lambda **kw: captured.update(kw) or "CTX")
        )
        with patch("cdp_helper.is_cdp_ready", return_value=False):
            out = open_threads_context(fake_p, headless=False)
        self.assertEqual(out, "CTX")
        self.assertTrue(captured.get("no_viewport"))
        self.assertIn("--remote-debugging-port=9223", captured.get("args", []))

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

        fake_browser = SimpleNamespace(contexts=[FakeCtx()], close=lambda: events.append(("close",)))
        fake_cdp_p = SimpleNamespace(chromium=SimpleNamespace(connect_over_cdp=lambda ep: (events.append(("cdp", ep)), fake_browser)[1]))
        with patch("cdp_helper.is_cdp_ready", return_value=True):
            reused = launch_or_reuse_threads(fake_cdp_p, "https://www.threads.com")
        self.assertTrue(reused)
        self.assertIn(("cdp", "http://127.0.0.1:9223"), events)
        self.assertIn(("new_page",), events)
        self.assertIn(("front",), events)
        self.assertIn(("close",), events)


if __name__ == "__main__":
    unittest.main()
