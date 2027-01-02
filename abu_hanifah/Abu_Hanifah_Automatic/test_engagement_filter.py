"""Unit tests for Threads Campaign 2.0 — auto-like AI filter & runner."""

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import json
import tempfile
import unittest

import config
from engagement_campaign import load_history, pick_queries, run_once
import engagement_filter as ef
from liker import (
    _search_url,
    clean_post_text,
    collect_posts,
    is_post_today,
    parse_based_in,
)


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

    def test_post_today_helpers(self) -> None:
        def iso_local(year: int, month: int, day: int, hour: int = 12) -> str:
            local = datetime(year, month, day, hour, 0).astimezone()
            return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

        now = datetime(2026, 12, 23, 18, 0)
        self.assertTrue(is_post_today({"date_iso": iso_local(2026, 12, 23)}, now=now))
        self.assertFalse(is_post_today({"date_iso": iso_local(2026, 12, 22)}, now=now))
        # fallback masa relatif bila <time> tiada datetime
        self.assertTrue(is_post_today({"date_text": "4m"}, now=now))
        self.assertTrue(is_post_today({"date_text": "3h"}, now=now))
        self.assertFalse(is_post_today({"date_text": "1d"}, now=now))
        self.assertFalse(is_post_today({}, now=now))
        # URL Recent mesti guna filter=recent
        self.assertIn("filter=recent", _search_url("kelas english", recent=True))
        self.assertNotIn("filter=recent", _search_url("kelas english"))

    def test_collect_posts_includes_today_posts_from_recent_search(self) -> None:
        """Carian Recent: hanya post hari ini diambil; carian Top kekal seperti biasa."""
        today_iso = datetime.now().astimezone().astimezone(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%S.000Z"
        )
        old_iso = "2026-07-13T04:16:21.000Z"

        def card(user: str, post_id: str, date_iso: str) -> dict:
            return {
                "userLink": f"/@{user}",
                "postLink": f"/@{user}/post/{post_id}",
                "lines": [user, "4m", f"nak cari kelas english {post_id}"],
                "likeTitle": "Like",
                "dateTime": date_iso,
                "dateText": "4m",
            }

        recent_cards = [card("today_user", "TODAY", today_iso), card("yesterday_user", "OLD", old_iso)]
        top_cards = [card("top_user", "TOP", old_iso)]

        class FakeCard:
            def __init__(self, data): self.data = data
            def evaluate(self, _js): return self.data

        class FakeCards:
            def __init__(self, datas): self.datas = datas
            def count(self): return len(self.datas)
            def nth(self, i): return FakeCard(self.datas[i])

        class FakePage:
            def __init__(self):
                self.urls: list[str] = []
                self.mouse = SimpleNamespace(wheel=MagicMock())
            def goto(self, url, **_kw):
                self.urls.append(url)
            def wait_for_timeout(self, _ms): pass
            def locator(self, _sel):
                recent = "filter=recent" in (self.urls[-1] if self.urls else "")
                return FakeCards(recent_cards if recent else top_cards)

        page = FakePage()
        posts = collect_posts(page, "kelas english", limit=10, scroll_rounds=0)
        self.assertTrue(any("filter=recent" in u for u in page.urls))
        self.assertTrue(any("filter=recent" not in u for u in page.urls))
        ids = [p["key"] for p in posts]
        self.assertEqual(ids, ["/@today_user/post/TODAY", "/@top_user/post/TOP"])
        self.assertEqual(posts[0]["source"], "recent")
        self.assertEqual(posts[0]["date_iso"], today_iso)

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

    def test_soft_promo_guard_overrides_ai_like(self) -> None:
        """AI tersalah lulus 'apps saya berbayar' -> pagar deterministik menolaknya."""
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "choices": [
                    {
                        "message": {
                            "content": '{"decisions":[{"id":1,"like":true,"intent":"seeking_recommendation","reason":"Bertanya apps."}]}'
                        }
                    }
                ]
            },
        )
        posts = [{
            "id": 1,
            "username": "learnwithsyaaa",
            "text": "Nak tanya ada ke apps belajar anak percuma? Manalah tahu boleh share sebab apps saya berbayar sebab sentiasa up-to-date \U0001F60A",
        }]
        with patch.object(ef.requests, "post", return_value=response):
            result = ef.classify_posts(posts, api_key="sk-test", model="deepseek-chat")
        self.assertFalse(result[1]["like"])
        self.assertEqual(result[1]["intent"], "soft_promotion")

    def test_soft_promo_detector(self) -> None:
        self.assertTrue(ef.looks_like_soft_promo("sebab apps saya berbayar sebab sentiasa up-to-date"))
        self.assertTrue(ef.looks_like_soft_promo("Jom join kelas saya, ada 3 slot lagi"))
        self.assertTrue(ef.looks_like_soft_promo("produk kami membantu anak membaca"))
        self.assertFalse(ef.looks_like_soft_promo("nak cari apps belajar english yang percuma"))
        self.assertFalse(ef.looks_like_soft_promo("macam mana nak ajar anak baca english"))
        like, intent, _r = ef.heuristic_like("Nak tanya ada ke apps belajar anak percuma? sebab apps saya berbayar")
        self.assertFalse(like)
        self.assertEqual(intent, "soft_promotion")


class TestCampaignRunner(unittest.TestCase):
    def test_pick_queries_rotates(self) -> None:
        data = {"run_count": 0}
        first = pick_queries(data, 2)
        self.assertEqual(first, config.LIKE_QUERIES[:2])
        second = pick_queries({"run_count": 1}, 2)
        self.assertEqual(second, config.LIKE_QUERIES[2:4])
        custom = pick_queries(data, 2, ["kelas english dewasa"])
        self.assertEqual(custom, ["kelas english dewasa"])

    def _run_with_mocks(self, tmp: Path, dry_run: bool, decisions: dict, malaysia: dict, max_likes=1, like_result=(True, "like berjaya")):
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

        like_mock = MagicMock(return_value=like_result)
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

    def test_live_skips_reply_post_without_recording_like(self) -> None:
        """Calon balasan (reply) dilangkau: tiada like direkod, tiada amaran gagal."""
        from liker import REPLY_SKIP_STATUS

        decisions = {
            1: {"like": True, "intent": "looking_for_class", "reason": "Bertanya kelas", "source": "ai"},
            2: {"like": False, "intent": "advertisement", "reason": "Iklan", "source": "ai"},
        }
        with tempfile.TemporaryDirectory() as td:
            ok, like_mock, history, logger_mock = self._run_with_mocks(
                Path(td), dry_run=False, decisions=decisions,
                malaysia=("malaysia", "Malaysia"),
                like_result=(False, REPLY_SKIP_STATUS),
            )
        self.assertTrue(ok)
        like_mock.assert_called_once()
        self.assertEqual(history["likes"], [])
        self.assertEqual(
            history["seen"]["/@candidate_ok/post/OK"]["action"],
            "skip (post balasan/reply, bukan post utama)",
        )
        logger_mock.warning.assert_not_called()
        logger_mock.info.assert_not_called()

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


class TestLikeTargetsThePostItself(unittest.TestCase):
    """Like mesti kena pada kad post yang dipilih, bukan post induk (root) thread."""

    def _fake_context(self, states: list[str]):
        """states = senarai status yang dipulangkan oleh _TARGET_LIKE_JS setiap panggilan."""
        page = MagicMock()
        page.evaluate.side_effect = list(states)
        locator = MagicMock()
        page.locator.return_value = locator
        ctx = MagicMock()
        ctx.new_page.return_value = page
        return ctx, page, locator

    def test_post_id_extracted_from_permalink(self) -> None:
        from liker import _post_id_from_url

        self.assertEqual(_post_id_from_url("https://www.threads.com/@nrlamera/post/Dhm_z4hGAfX"), "Dhm_z4hGAfX")
        self.assertEqual(_post_id_from_url("https://www.threads.com/@a/post/ABC/"), "ABC")
        self.assertEqual(_post_id_from_url("https://www.threads.com/@a"), "")

    def test_like_scoped_to_target_card_and_verified(self) -> None:
        from liker import _TARGET_LIKE_SELECTOR, open_post_and_like

        url = "https://www.threads.com/@khadijahrosli_/post/DhnQiMwH4bY"
        ctx, page, locator = self._fake_context(["Like", "Unlike"])
        with (
            patch("liker.page_post_is_reply", return_value=False),
            patch("liker.time.sleep"),
        ):
            ok, status = open_post_and_like(ctx, url, dry_run=False)
        self.assertTrue(ok)
        self.assertEqual(status, "like berjaya")
        # Butang Like yang diklik ialah butang yang ditanda dalam kad post target.
        page.locator.assert_called_once_with(_TARGET_LIKE_SELECTOR)
        locator.first.click.assert_called_once()
        # JS skop kad dipanggil dengan ID post target (bukan butang Like pertama halaman).
        first_call = page.evaluate.call_args_list[0]
        self.assertEqual(first_call.args[1], "DhnQiMwH4bY")

    def test_reply_post_is_skipped_without_clicking(self) -> None:
        """Balasan (reply) dilangkau — jangan like post induk thread orang lain."""
        from liker import REPLY_SKIP_STATUS, open_post_and_like

        url = "https://www.threads.com/@nrlamera/post/Dhm_z4hGAfX"
        ctx, page, locator = self._fake_context([])
        with patch("liker.page_post_is_reply", return_value=True):
            ok, status = open_post_and_like(ctx, url, dry_run=False)
        self.assertFalse(ok)
        self.assertEqual(status, REPLY_SKIP_STATUS)
        page.evaluate.assert_not_called()
        page.locator.assert_not_called()
        locator.first.click.assert_not_called()

    def test_page_post_is_reply_detects_child_post(self) -> None:
        from types import SimpleNamespace
        from liker import page_post_is_reply

        def post(code: str, pk: str, user: str, reply_to: str = "") -> dict:
            return {
                "code": code,
                "pk": pk,
                "user": {"username": user},
                "text_post_app_info": {"reply_to_post_id": reply_to or None},
            }

        data = {"require": {"data": {"posts": [
            post("ROOT1", "1001", "nnurulatikahh"),
            post("REPLY2", "1002", "nrlamera", "1001"),
        ]}}}
        html = '<script type="application/json">' + json.dumps(data) + "</script>"
        page = SimpleNamespace(content=lambda: html)
        self.assertTrue(page_post_is_reply(page, "https://www.threads.com/@nrlamera/post/REPLY2"))
        self.assertFalse(page_post_is_reply(page, "https://www.threads.com/@nnurulatikahh/post/ROOT1"))
        self.assertFalse(page_post_is_reply(SimpleNamespace(content=lambda: "<html></html>"), "https://x/@a/post/ABC"))

    def test_missing_target_like_button_fails_without_clicking(self) -> None:
        from liker import open_post_and_like

        url = "https://www.threads.com/@khadijahrosli_/post/DhnQiMwH4bY"
        ctx, page, locator = self._fake_context([""])
        with patch("liker.page_post_is_reply", return_value=False):
            ok, status = open_post_and_like(ctx, url, dry_run=False)
        self.assertFalse(ok)
        self.assertIn("post target", status)
        page.locator.assert_not_called()
        locator.first.click.assert_not_called()

    def test_already_liked_target_returns_sudah_disukai(self) -> None:
        from liker import open_post_and_like

        url = "https://www.threads.com/@khadijahrosli_/post/DhnQiMwH4bY"
        ctx, page, _locator = self._fake_context(["Unlike"])
        with patch("liker.page_post_is_reply", return_value=False):
            ok, status = open_post_and_like(ctx, url, dry_run=False)
        self.assertTrue(ok)
        self.assertEqual(status, "sudah disukai")
        page.locator.assert_not_called()

    def test_dry_run_does_not_click(self) -> None:
        from liker import open_post_and_like

        url = "https://www.threads.com/@khadijahrosli_/post/DhnQiMwH4bY"
        ctx, page, _locator = self._fake_context(["Like"])
        with patch("liker.page_post_is_reply", return_value=False):
            ok, status = open_post_and_like(ctx, url, dry_run=True)
        self.assertTrue(ok)
        self.assertIn("dry-run", status)
        page.locator.assert_not_called()


if __name__ == "__main__":
    unittest.main()
