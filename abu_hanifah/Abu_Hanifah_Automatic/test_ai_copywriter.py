"""Unit tests for AI-generated ad copy (Variasi 3 hook clarity)."""

import unittest

from ai_copywriter import VARIATION_SPECS, _assemble_hook, validate
from templates_v3 import FIXED_BODY, FIXED_HOOK


class TestAiCopywriterHook(unittest.TestCase):
    """Ensure Variasi 3 hooks always state the topic ('English')."""

    def test_hook_without_english_is_rejected(self):
        vague_hooks = [
            "Hafal perkataan banyak tapi masih tergagap nak cakap?",
            "Nak tambah vocab tapi tak tahu nak mula dari mana?",
            "Duit kelas tuisyen tu, berbaloi ke dengan hasilnya?",
            "Kenapa hafal banyak perkataan tapi masih tak lancar cakap?",
        ]
        for hook in vague_hooks:
            ok, reason = validate(_assemble_hook(hook, FIXED_BODY), variation=3)
            self.assertFalse(ok, hook)
            self.assertIn("English", reason)

    def test_hook_with_english_is_accepted(self):
        clear_hooks = [
            "Nak fasih English tahun ni?",
            "Kekok cakap English? Cuba cara ni.",
            "Hafal banyak perkataan English tapi masih tak lancar?",
            "Masih blur nak mula belajar English dari mana?",
        ]
        for hook in clear_hooks:
            ok, _msg = validate(_assemble_hook(hook, FIXED_BODY), variation=3)
            self.assertTrue(ok, hook)

    def test_bahasa_inggeris_also_accepted(self):
        ok, _ = validate(_assemble_hook("Nak lancar cakap Inggeris?", FIXED_BODY), variation=3)
        self.assertTrue(ok)

    def test_fallback_hook_states_topic(self):
        """The template fallback must also be clear about the topic."""
        self.assertIn("english", FIXED_HOOK.lower())

    def test_v3_angles_mention_english(self):
        """Every generation angle must carry the English context."""
        for angle in VARIATION_SPECS[3]["angles"]:
            self.assertIn("english", angle.lower(), angle)

    def test_body_stays_intact(self):
        text = _assemble_hook("Nak fasih English?", FIXED_BODY)
        self.assertIn(FIXED_BODY.strip(), text)
        self.assertIn("vocarbulary", text)  # ejaan asal Tuan dikekalkan

    def test_v3_closing_text_updated(self):
        """Closing line must read 'Jemput singgah website:'."""
        self.assertIn("Jemput singgah website:", FIXED_BODY)
        self.assertNotIn("ni website nya", FIXED_BODY)


if __name__ == "__main__":
    unittest.main()
