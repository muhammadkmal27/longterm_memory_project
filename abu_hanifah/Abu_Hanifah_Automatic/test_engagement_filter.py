"""Unit tests for Threads Campaign 2.0 — auto-like AI filter & runner."""

from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import json
import tempfile
import unittest

import config
from engagement_campaign import load_history, pick_queries, run_once
import engagement_filter as ef
from liker import clean_post_text, parse_based_in


class TestEngagementHelpers(unittest.TestCase):
    def test_parse_based_in_from_dialog(self) -> None:
        dialog = "Name\n𝒜𝐿𝒾𝓃 (@flwralinn_)\nJoined\nJuly 2025 · 100M+\nBased in\nMalaysia"
        self.assertEqual(parse_based_in(dialog), "Malaysia")
        self.assertEqual(parse_based_in("Name\nX\nJoined\nJan 2020\nBased in\nIndonesia"), "Indonesia")
        self.assertEqual(parse_based_in("Name\nX\nJoined\nJan 2020"), "")
        self.assertEqual(parse_based_in(""), "")

    def test_clean_post_text_removes_header_time_and_counts(self) -> None:
        lines = [
            "flwralinn_",
            "01/14/26",
            "Rasa macam nak ambil kelas english je, tapi takut.",
            "Translate",
            "197",
            "72",
            "22",
            "18",
        ]
        self.assertEqual(
            clean_post_text(lines),
            "Rasa macam nak ambil kelas english je, tapi takut.",
        )
        self.assertEqual(clean_post_text(["user", "9h", "Macam mana nak improve English?", "Translate"]),
                         "Macam mana nak improve English?")
        self.assertEqual(clean_post_text([]), "")

    def test_malaysia_content_heuristic(self) -> None:
        self.assertTrue(ef.content_looks_malaysian("nak cari kelas english area kulim ada tak"))
        self.assertFalse(ef.content_looks_malaysian("I want to find an English class in Jakarta"))
        self.assertFalse(ef.content_looks_malaysian("Mau nawarin kursus untuk TK, SD, SMP SMA"))

    def test_blank_based_in_is_unknown_not_other_country(self) -> None:
        """'Not shared' bukan negara lain — perlu jatuh ke heuristik kandungan BM."""
        from liker import _is_blank_based_in

        for blank in ("", "Not shared", "not set", "N/A", "-", "None"):
            self.assertTrue(_is_blank_based_in(blank), blank)
        for real in ("Malaysia", "Indonesia", "Georgia", "Singapore"):
            self.assertFalse(_is_blank_based_in(real), real)

    def test_parent_question_about_teaching_child_english(self) -> None:
        self.assertTrue(
            ef._SEEK_RE.search(
                "serious question. macam mana nak ajar anak membaca bahasa english ekkk . sape2 boleh share tak"
            )
        )
        self.assertFalse(
            ef.looks_like_ad(
                "serious question. macam mana nak ajar anak membaca bahasa english ekkk . sape2 boleh share tak"
            )
        )


class TestHeuristicFilter(unittest.TestCase):
    def test_like_examples_from_user(self) -> None:
        cases = [
            "okayyy haloo i nak cari cg personal bahasa englishhh area kulim ada tak ? nak improve bahaa english",
            "Rasa macam nak ambil kelas english je, tapi takut, takut yang mengajar nya mengata belakang, dah berumur pun tak pandai speaking, takpandai english. any suggestion tak ? I need to improve myself",
            "nak cari kelas untuk anak belajar english..speaking writing and reading",
            "Macam mana nak improve English in the fastest way?",
            "Ada ke english class utk dewasa ek? Rasa macam nak improve english utk diri sendiri. Online class pun boleh",
            # Contoh pengguna: ibu bapa bertanya cara ajar anak membaca English
            "serious question. macam mana nak ajar anak membaca bahasa english ekkk . sape2 boleh share tak",
            # Contoh pengguna: individu fluent minta cara improve english
            "Korang yang fluent english, tolong bagitau cara i nak improve english. Apa patut i buat. I ni faham je orang speak english, baca semua reti lah. Cuma kalau nak tulis dan speaking tu lah lemah sikit.",
        ]
        for text in cases:
            like, intent, _reason = ef.heuristic_like(text)
            self.assertTrue(like, f"sepatutnya LIKE: {text}")
            self.assertNotIn(intent, ("advertisement", "empty"))

    def test_skip_ad_examples_from_user(self) -> None:
        cases = [
            "Hi semua😊 Teacher dah buka slot pendaftaran kelas English untuk dewasa bagi bulan November. Khusus bg mereka yang nak perbaiki kefasihan & tingkatkan keyakinan bercakap English. Nak belajar basic grammar pun dialu-alukan. Boleh comment atau DM teacher ya. Jom belajar English!",
            "Siapa nak bertutur bahasa Inggeris, guna grammar yg betul dan fasih mcm Syed Saddiq, | Meh ! saya ajar . | 😄Saya memang bercakap bahasa Inggeris dari sekolah lagi",
            "Mau nawarin kursus untuk TK, SD, SMP SMA dan DEWASA / bimbel, bisa offline bisa online.",
            "Kelas English PERCUMA! Daftar sekarang, link in bio. 012-3456789",
        ]
        for text in cases:
            like, intent, _reason = ef.heuristic_like(text)
            self.assertFalse(like, f"sepatutnya SKIP: {text}")
            self.assertEqual(intent, "advertisement")

    def test_unrelated_posts_skip(self) -> None:
        for text in ("Cuaca hari ini panas sungguh.", "Jual baju raya murah!", ""):
            like, _intent, _reason = ef.heuristic_like(text)
            self.assertFalse(like)


class TestAiClassification(unittest.TestCase):
    def test_classify_posts_parses_fenced_json(self) -> None:
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "choices": [
                    {
                        "message": {
                            "content": "```json\n"
                            '{"decisions":[{"id":1,"like":true,"intent":"looking_for_class","reason":"Mencari kelas English."},'
                            '{"id":2,"like":false,"intent":"advertisement","reason":"Iklan kelas."}]}\n```'
                        }
                    }
                ]
            },
        )
        posts = [
            {"id": 1, "username": "a", "text": "nak cari kelas english area kulim ada tak"},
            {"id": 2, "username": "b", "text": "Teacher buka slot pendaftaran kelas English! DM sekarang"},
        ]
        with patch.object(ef.requests, "post", return_value=response):
            result = ef.classify_posts(posts, api_key="sk-test", model="deepseek-chat")
        self.assertTrue(result[1]["like"])
        self.assertEqual(result[1]["intent"], "looking_for_class")
        self.assertEqual(result[1]["source"], "ai")
        self.assertFalse(result[2]["like"])
        self.assertEqual(result[2]["intent"], "advertisement")

    def test_classify_posts_falls_back_to_heuristic_on_error(self) -> None:
        posts = [
            {"id": 1, "username": "a", "text": "Macam mana nak praktis english sendiri?"},
            {"id": 2, "username": "b", "text": "Boleh DM teacher untuk kelas English"},
        ]
        with patch.object(ef.requests, "post", side_effect=ef.requests.RequestException("network down")):
            result = ef.classify_posts(posts, api_key="sk-test", model="deepseek-chat")
        self.assertTrue(result[1]["like"])
        self.assertEqual(result[1]["source"], "heuristic")
        self.assertFalse(result[2]["like"])
        self.assertEqual(result[2]["source"], "heuristic")

    def test_classify_posts_without_api_key_uses_heuristic(self) -> None:
        posts = [{"id": 1, "username": "a", "text": "nak cari kelas english"}]
        with patch.object(ef.requests, "post") as post_mock:
            result = ef.classify_posts(posts, api_key="", model="deepseek-chat")
        post_mock.assert_not_called()
        self.assertTrue(result[1]["like"])
        self.assertEqual(result[1]["source"], "heuristic")


class TestCampaignRunner(unittest.TestCase):
    def test_pick_queries_rotates(self) -> None:
        data = {"run_count": 0}
        first = pick_queries(data, 2)
        self.assertEqual(first, config.LIKE_QUERIES[:2])
        second = pick_queries({"run_count": 1}, 2)
        self.assertEqual(second, config.LIKE_QUERIES[2:4])
        custom = pick_queries(data, 2, ["kelas english dewasa"])
        self.assertEqual(custom, ["kelas english dewasa"])

    def _run_with_mocks(self, tmp: Path, dry_run: bool, decisions: dict, malaysia: dict, max_likes=1):
        """Run run_once with mocked browser/AI and return (ok, like_mock, history)."""
        posts = [
            {
                "username": "candidate_ok",
                "post_url": "https://www.threads.com/@candidate_ok/post/OK",
                "key": "/@candidate_ok/post/OK",
                "text": "nak cari kelas english area kulim ada tak",
                "like_state": "Like",
                "query": "nak cari kelas english",
            },
            {
                "username": "candidate_ad",
                "post_url": "https://www.threads.com/@candidate_ad/post/AD",
                "key": "/@candidate_ad/post/AD",
                "text": "Teacher buka slot pendaftaran kelas English, DM sekarang",
                "like_state": "Like",
                "query": "nak cari kelas english",
            },
        ]

        @contextmanager
        def fake_context(headless=True, wait_seconds=0):
            page = SimpleNamespace(
                goto=MagicMock(), wait_for_timeout=MagicMock(), close=MagicMock(),
                evaluate=MagicMock(return_value=""), locator=MagicMock(),
            )
            yield SimpleNamespace(new_page=MagicMock(return_value=page), close=MagicMock())

        like_mock = MagicMock(return_value=(True, "like berjaya"))
        with (
            patch.object(config, "ENGAGEMENT_FILE", tmp / "history.json"),
            patch("engagement_campaign.logger") as logger_mock,
            patch("engagement_campaign.threads_context", fake_context),
            patch("engagement_campaign.collect_posts", return_value=posts),
            patch("engagement_campaign.get_own_username", return_value="saas_house_"),
            patch("engagement_campaign.classify_posts", return_value=decisions),
            patch("engagement_campaign.check_profile_based_in", return_value=malaysia),
            patch("engagement_campaign.open_post_and_like", like_mock),
            patch("engagement_campaign.time.sleep"),
            patch("builtins.print"),
        ):
            ok = run_once(
                dry_run=dry_run, max_likes=max_likes,
                custom_queries=["nak cari kelas english"], headless=True,
            )
            history = load_history()
        return ok, like_mock, history, logger_mock

    def test_dry_run_never_likes_and_records_history(self) -> None:
        decisions = {
            1: {"like": True, "intent": "looking_for_class", "reason": "Bertanya kelas", "source": "ai"},
            2: {"like": False, "intent": "advertisement", "reason": "Iklan", "source": "ai"},
        }
        with tempfile.TemporaryDirectory() as td:
            ok, like_mock, history, _logger = self._run_with_mocks(
                Path(td), dry_run=True, decisions=decisions, malaysia=("malaysia", "Malaysia")
            )
        self.assertTrue(ok)
        like_mock.assert_not_called()
        self.assertEqual(len(history["seen"]), 2)
        self.assertEqual(history["seen"]["/@candidate_ok/post/OK"]["action"], "akan LIKE (dry-run)")
        self.assertEqual(history["seen"]["/@candidate_ad/post/AD"]["action"], "")

    def test_live_likes_only_approved_malaysia_post(self) -> None:
        decisions = {
            1: {"like": True, "intent": "looking_for_class", "reason": "Bertanya kelas", "source": "ai"},
            2: {"like": False, "intent": "advertisement", "reason": "Iklan", "source": "ai"},
        }
        with tempfile.TemporaryDirectory() as td:
            ok, like_mock, history, logger_mock = self._run_with_mocks(
                Path(td), dry_run=False, decisions=decisions, malaysia=("malaysia", "Malaysia")
            )
        self.assertTrue(ok)
        like_mock.assert_called_once()
        self.assertEqual(like_mock.call_args.args[1], "https://www.threads.com/@candidate_ok/post/OK")
        self.assertEqual(len(history["likes"]), 1)
        self.assertEqual(history["likes"][0]["username"], "candidate_ok")
        # Log kempen 2.0 mesti melalui logger khas (bukan logging root -> bot_activity.log)
        logger_mock.info.assert_called_once()

    def test_live_skips_when_based_in_not_malaysia(self) -> None:
        decisions = {
            1: {"like": True, "intent": "looking_for_class", "reason": "Bertanya kelas", "source": "ai"},
            2: {"like": False, "intent": "advertisement", "reason": "Iklan", "source": "ai"},
        }
        with tempfile.TemporaryDirectory() as td:
            ok, like_mock, history, _logger = self._run_with_mocks(
                Path(td), dry_run=False, decisions=decisions, malaysia=("other", "Indonesia")
            )
        self.assertTrue(ok)
        like_mock.assert_not_called()
        self.assertEqual(history["likes"], [])
        self.assertIn("bukan Malaysia", history["seen"]["/@candidate_ok/post/OK"]["action"])

    def test_max_likes_zero_means_unlimited(self) -> None:
        decisions = {
            1: {"like": True, "intent": "looking_for_class", "reason": "Bertanya kelas", "source": "ai"},
            2: {"like": True, "intent": "looking_for_class", "reason": "Bertanya kelas", "source": "ai"},
        }
        with tempfile.TemporaryDirectory() as td:
            ok, like_mock, history, _logger = self._run_with_mocks(
                Path(td), dry_run=False, decisions=decisions,
                malaysia=("malaysia", "Malaysia"), max_likes=0,
            )
        self.assertTrue(ok)
        self.assertEqual(like_mock.call_count, 2)
        self.assertEqual(len(history["likes"]), 2)

    def test_engagement_logger_is_separate_from_posting_log(self) -> None:
        """Logger auto-like tidak boleh propagate ke root (bot_activity.log)."""
        import engagement_campaign as ec

        self.assertFalse(ec.logger.propagate)
        self.assertNotEqual(ec.logger.name, "root")
        self.assertTrue(str(ec.config.ENGAGEMENT_LOG_FILE).endswith("engagement_activity.log"))


if __name__ == "__main__":
    unittest.main()
