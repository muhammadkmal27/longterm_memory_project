"""Unit tests for Snapshot on Demand (screen capture + DeepSeek vision)."""

import base64
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image

import vision_helper
from agent_brain import AgentBrain
from antigravity_bridge import AntigravityBridge
from persistent_memory import MemoryManager
from screen_capture import (
    active_monitor,
    capture_active_screen,
    encode_image,
    save_snapshot,
    to_png_base64,
)
from test_voice_assistant import _make_settings


class TestActiveMonitor(unittest.TestCase):
    """Pick the monitor under the cursor (2-monitor setups)."""

    def test_cursor_selects_correct_monitor(self):
        monitors = [(0, 0, 1920, 1080), (1920, 0, 3840, 1080)]
        self.assertEqual(active_monitor((500, 400), monitors), (0, 0, 1920, 1080))
        self.assertEqual(active_monitor((2500, 700), monitors), (1920, 0, 3840, 1080))

    def test_cursor_outside_all_monitors_falls_back_to_first(self):
        monitors = [(0, 0, 1920, 1080), (1920, 0, 3840, 1080)]
        self.assertEqual(active_monitor((9999, 9999), monitors), (0, 0, 1920, 1080))

    def test_no_monitors_returns_none(self):
        self.assertIsNone(active_monitor((0, 0), []))


class TestCaptureAndEncode(unittest.TestCase):
    def test_capture_resizes_to_max_width(self):
        fake = Image.new("RGB", (1920, 1080), (30, 30, 30))
        with (
            patch("screen_capture.active_monitor", return_value=(0, 0, 1920, 1080)),
            patch("PIL.ImageGrab.grab", return_value=fake),
        ):
            img, meta = capture_active_screen(max_width=800)
        self.assertEqual(img.width, 800)
        self.assertEqual(meta["original"], (1920, 1080))
        self.assertEqual(meta["sent"], (800, 450))

    def test_encode_image_is_smaller_than_png(self):
        img = Image.new("RGB", (1200, 800), (240, 240, 240))
        b64_webp, raw_webp, mime = encode_image(img, fmt="WEBP", quality=80)
        b64_png, raw_png = to_png_base64(img)
        self.assertEqual(mime, "image/webp")
        self.assertLess(len(raw_webp), len(raw_png))
        self.assertEqual(base64.b64decode(b64_webp)[:4], b"RIFF")
        self.assertEqual(base64.b64decode(b64_png)[:8], b"\x89PNG\r\n\x1a\n")

    def test_save_snapshot_prunes_old_files(self):
        img = Image.new("RGB", (40, 40), (0, 0, 0))
        _b64, raw = to_png_base64(img)
        with tempfile.TemporaryDirectory() as td:
            for _ in range(5):
                path = save_snapshot(raw, Path(td), keep=3)
            self.assertTrue(path.exists())
            self.assertEqual(len(list(Path(td).glob("snapshot_*.png"))), 3)


class TestVisionHelper(unittest.TestCase):
    def test_resolve_model_override_and_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            self.assertEqual(vision_helper.resolve_vision_model(cfg), "deepseek-chat")
            override = cfg.__class__(**{**cfg.__dict__, "vision_model": "deepseek/deepseek-flash"})
            self.assertEqual(vision_helper.resolve_vision_model(override), "deepseek-flash")

    def test_describe_screen_sends_image_payload(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "choices": [{"message": {"content": "Skrin menunjukkan VS Code."}}]
        }
        with patch("vision_helper.requests.post", return_value=response) as post:
            ok, reply = vision_helper.describe_screen("QUJD", "apa ini?", cfg, mime="image/webp")
        self.assertTrue(ok)
        self.assertIn("VS Code", reply)
        payload = post.call_args.kwargs["json"]
        content = payload["messages"][1]["content"]
        self.assertEqual(content[1]["image_url"]["url"], "data:image/webp;base64,QUJD")
        self.assertEqual(payload["thinking"], {"type": "disabled"})

    def test_describe_screen_retries_when_content_empty(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
        empty = MagicMock(status_code=200)
        empty.json.return_value = {"choices": [{"message": {"content": "", "reasoning_content": "..."}}]}
        good = MagicMock(status_code=200)
        good.json.return_value = {"choices": [{"message": {"content": "Biru."}}]}
        with patch("vision_helper.requests.post", side_effect=[empty, good]) as post:
            ok, reply = vision_helper.describe_screen("QUJD", "warna?", cfg)
        self.assertTrue(ok)
        self.assertEqual(reply, "Biru.")
        self.assertEqual(post.call_count, 2)

    def test_describe_screen_handles_401(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
        response = MagicMock(status_code=401)
        with patch("vision_helper.requests.post", return_value=response):
            ok, reply = vision_helper.describe_screen("QUJD", "apa?", cfg)
        self.assertFalse(ok)
        self.assertIn("401", reply)

    def test_describe_screen_without_key(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = _make_settings(Path(td))
            no_key = cfg.__class__(**{**cfg.__dict__, "deepseek_api_key": ""})
        ok, reply = vision_helper.describe_screen("QUJD", "apa?", no_key)
        self.assertFalse(ok)
        self.assertIn("Kunci", reply)


class TestSnapshotRouting(unittest.TestCase):
    """Snapshot phrases must capture the screen, not open the browser."""

    PHRASES = [
        "snapshot",
        "tengok skrin saya, ada error tak?",
        "tangkap skrin",
        "apa yang ada di skrin ni",
    ]

    def _brain(self, root: Path) -> AgentBrain:
        cfg = _make_settings(root)
        return AgentBrain(
            cfg,
            MemoryManager(cfg.memory_root, cfg.local_memory_file),
            AntigravityBridge(cfg.memory_root, cfg.workspace_root),
        )

    def test_phrases_route_to_snapshot_and_strip_question(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            brain = self._brain(root)
            fake_img = Image.new("RGB", (100, 60))
            fake_meta = {"monitor": None, "original": (100, 60), "sent": (100, 60)}
            for phrase in self.PHRASES:
                with (
                    patch("agent_brain.capture_active_screen", return_value=(fake_img, fake_meta)),
                    patch("agent_brain.describe_screen", return_value=(True, "OK")) as desc,
                    patch("agent_brain.open_in_plain_chrome") as plain,
                ):
                    self.assertEqual(brain._handle_memory_or_shortcut(phrase), "OK", phrase)
                    desc.assert_called_once()
                    plain.assert_not_called()

    def test_question_extraction(self):
        with tempfile.TemporaryDirectory() as td:
            brain = self._brain(Path(td))
        self.assertEqual(brain._snapshot_question("tengok skrin saya, ada error tak?"), "ada error tak")
        self.assertEqual(brain._snapshot_question("snapshot"), "")
        self.assertEqual(brain._snapshot_question("semak skrin saya"), "")

    def test_vision_disabled_returns_notice(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = _make_settings(root)
            cfg = cfg.__class__(**{**cfg.__dict__, "vision_enabled": False})
            brain = AgentBrain(
                cfg,
                MemoryManager(cfg.memory_root, cfg.local_memory_file),
                AntigravityBridge(cfg.memory_root, cfg.workspace_root),
            )
            with patch("agent_brain.capture_active_screen") as cap:
                reply = brain._handle_memory_or_shortcut("snapshot")
                cap.assert_not_called()
            self.assertIn("dimatikan", reply)

    def test_capture_failure_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as td:
            brain = self._brain(Path(td))
            with patch("agent_brain.capture_active_screen", side_effect=RuntimeError("tiada skrin")):
                reply = brain._handle_memory_or_shortcut("snapshot")
            self.assertIn("tak dapat tangkap skrin", reply)

    def test_snapshot_saved_for_telegram(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            brain = self._brain(root)
            with (
                patch("agent_brain.capture_active_screen") as cap,
                patch("agent_brain.describe_screen", return_value=(True, "OK")),
            ):
                cap.return_value = (
                    Image.new("RGB", (120, 80), (10, 20, 30)),
                    {"monitor": None, "original": (120, 80), "sent": (120, 80)},
                )
                brain._handle_memory_or_shortcut("snapshot")
            self.assertIsNotNone(brain.last_snapshot_path)
            self.assertTrue(Path(brain.last_snapshot_path).exists())
            self.assertIn("snapshots", brain.last_snapshot_path)


if __name__ == "__main__":
    unittest.main()
