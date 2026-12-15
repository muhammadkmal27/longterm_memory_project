"""Unit tests for headless web research (search + fetch + DeepSeek summary)."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import tempfile
import unittest

import research_helper as rh
from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge
from live_session_core import _run_tool_sync
from persistent_memory import MemoryManager
from test_voice_assistant import _make_settings


class TestResearchIntent(unittest.TestCase):
    def test_research_triggers_detected(self) -> None:
        for text in (
            "research cara kerja solar panel",
            "Tolong research harga emas terkini",
            "kaji selidik kesan AI pada pekerjaan",
            "cari maklumat tentang quantum computing",
            "google cara buat nasi lemak",
            "search web berita teknologi hari ini",
            "tanya google cuaca esok",
        ):
            self.assertTrue(rh.is_research_request(text), text)

    def test_open_browser_and_non_research_not_hijacked(self) -> None:
        for text in (
            "buka google",
            "buka google.com",
            "buka https://google.com",
            "buka WhatsApp",
            "buka gemini",
            "harga saham hari ini",
            "",
        ):
            self.assertFalse(rh.is_research_request(text), text)

    def test_extract_query_strips_trigger_and_fillers(self) -> None:
        self.assertEqual(
            rh.extract_research_query("research cara kerja solar panel"),
            "cara kerja solar panel",
        )
        self.assertEqual(
            rh.extract_research_query("Tolong kaji tentang harga emas terkini?"),
            "harga emas terkini",
        )
        self.assertEqual(
            rh.extract_research_query("cari maklumat pasal quantum computing di google"),
            "quantum computing",
        )
        self.assertEqual(rh.extract_research_query("research"), "")


class TestSearchResultFiltering(unittest.TestCase):
    def test_clean_results_filters_private_and_duplicates(self) -> None:
        items = [
            {"title": "A", "url": "http://127.0.0.1/admin", "snippet": "x"},
            {"title": "B", "url": "https://example.com/a", "snippet": "s1"},
            {"title": "B dup", "url": "https://example.com/a/", "snippet": "s2"},
            {"title": "Search", "url": "https://duckduckgo.com/x", "snippet": "s"},
            {"title": "C", "url": "https://other.org/b", "snippet": "s3"},
            {"title": "D", "url": "https://third.net/c", "snippet": "s4"},
        ]
        out = rh._clean_results(items, max_results=2, exclude_host="duckduckgo.com")
        self.assertEqual([r["title"] for r in out], ["B", "C"])

    def test_html_to_text_strips_markup(self) -> None:
        text = rh._html_to_text("<html><script>x()</script><h1>Tajuk</h1><p>Isi <b>penting</b>.</p></html>")
        self.assertIn("Tajuk", text)
        self.assertIn("Isi", text)
        self.assertNotIn("x()", text)
        self.assertNotIn("<", text)


class TestResearchSummarization(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = SimpleNamespace(
            deepseek_api_key="sk-test",
            deepseek_api_base="https://api.deepseek.com",
            deepseek_model="deepseek/deepseek-flash",
            research_enabled=True,
            research_max_sources=2,
        )
        self.sources = [
            {"title": "Solar 101", "url": "https://example.com/solar", "snippet": "s", "text": "Panel solar tukar cahaya kepada elektrik."},
            {"title": "Energy", "url": "https://other.org/energy", "snippet": "s2", "text": "Sel fotovoltaik."},
        ]

    def test_summary_success_uses_deepseek(self) -> None:
        resp = SimpleNamespace(
            status_code=200,
            json=lambda: {"choices": [{"message": {"content": "Panel solar tukar cahaya kepada elektrik. Sumber: example.com"}}]},
        )
        with patch.object(rh.requests, "post", return_value=resp) as post:
            ok, text = rh._summarize_with_deepseek("cara kerja solar", self.sources, self.settings)
        self.assertTrue(ok)
        self.assertIn("Panel solar", text)
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["thinking"], {"type": "disabled"})
        self.assertIn("example.com/solar", payload["messages"][1]["content"])

    def test_summary_retries_when_content_empty(self) -> None:
        empty = SimpleNamespace(status_code=200, json=lambda: {"choices": [{"message": {"content": ""}}]})
        good = SimpleNamespace(status_code=200, json=lambda: {"choices": [{"message": {"content": "Jawapan penuh"}}]})
        with patch.object(rh.requests, "post", side_effect=[empty, good]) as post:
            ok, text = rh._summarize_with_deepseek("soalan", self.sources, self.settings)
        self.assertTrue(ok)
        self.assertEqual(text, "Jawapan penuh")
        self.assertEqual(post.call_count, 2)

    def test_run_research_without_sources_is_honest(self) -> None:
        with patch.object(rh, "collect_research", return_value=[]):
            ok, text = rh.run_research("topik pelik", self.settings)
        self.assertFalse(ok)
        self.assertIn("tak jumpa hasil carian", text)

    def test_run_research_falls_back_to_raw_results_when_llm_fails(self) -> None:
        with (
            patch.object(rh, "collect_research", return_value=self.sources),
            patch.object(rh, "_summarize_with_deepseek", return_value=(False, "HTTP 500")),
        ):
            ok, text = rh.run_research("cara kerja solar", self.settings)
        self.assertTrue(ok)
        self.assertIn("hasil carian", text.lower())
        self.assertIn("Solar 101", text)
        self.assertIn("example.com", text)

    def test_collect_research_prefers_distinct_hosts_and_fetches_text(self) -> None:
        results = [
            {"title": "A1", "url": "https://a.com/1", "snippet": "sa"},
            {"title": "A2", "url": "https://a.com/2", "snippet": "sb"},
            {"title": "B1", "url": "https://b.com/1", "snippet": "sc"},
        ]
        with (
            patch.object(rh, "search_web", return_value=results),
            patch.object(rh, "fetch_page_text", side_effect=lambda u: f"teks {u}") as fetch,
        ):
            sources = rh.collect_research("topik", max_sources=2)
        self.assertEqual([s["url"] for s in sources], ["https://a.com/1", "https://b.com/1"])
        self.assertEqual(sources[0]["text"], "teks https://a.com/1")
        self.assertEqual(fetch.call_count, 2)


class TestResearchRouting(unittest.TestCase):
    def _brain(self, root: Path):
        cfg = _make_settings(root)
        mm = MemoryManager(cfg.memory_root, cfg.local_memory_file)
        bridge = AntigravityBridge(cfg.memory_root, cfg.workspace_root)
        return cfg, mm, bridge, AgentBrain(cfg, mm, bridge)

    def test_brain_routes_research_without_opening_browser(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _cfg, _mm, _bridge, brain = self._brain(Path(td))
            with (
                patch("agent_brain.run_research", return_value=(True, "Ringkasan solar.")) as run,
                patch("agent_brain.open_in_plain_chrome") as chrome,
                patch("agent_brain.launch_desktop_app") as desktop,
            ):
                reply = brain.process_command("research cara kerja solar panel")
            self.assertIn("Ringkasan solar", reply)
            run.assert_called_once()
            self.assertEqual(run.call_args[0][0], "cara kerja solar panel")
            chrome.assert_not_called()
            desktop.assert_not_called()

    def test_brain_research_empty_topic_asks_clarification(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _cfg, _mm, _bridge, brain = self._brain(Path(td))
            with patch("agent_brain.run_research") as run:
                reply = brain._handle_memory_or_shortcut("research")
            self.assertIn("Apa topik", reply)
            run.assert_not_called()

    def test_brain_research_failure_message_is_polite(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            _cfg, _mm, _bridge, brain = self._brain(Path(td))
            with patch("agent_brain.run_research", return_value=(False, "tak jumpa hasil carian")):
                reply = brain.process_command("research topik pelik")
            self.assertIn("Maaf Tuan", reply)
            self.assertIn("tak jumpa", reply)

    def test_live_research_tool_dispatches_to_brain(self) -> None:
        brain = SimpleNamespace(process_command=MagicMock(return_value="Rumusan web"))
        result = _run_tool_sync(
            "research_web", {"topik": "harga emas"}, brain, SimpleNamespace(), SimpleNamespace()
        )
        self.assertEqual(result, "Rumusan web")
        brain.process_command.assert_called_once_with("research harga emas")
        self.assertEqual(
            _run_tool_sync("research_web", {}, brain, SimpleNamespace(), SimpleNamespace()),
            "Tiada topik research dinyatakan, Tuan.",
        )


if __name__ == "__main__":
    unittest.main()
