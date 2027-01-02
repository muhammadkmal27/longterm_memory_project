"""Unit tests for Threads Campaign 2.0 — Stage 2: auto-comment runner."""

from contextlib import contextmanager
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import tempfile
import unittest

import config
from engagement_comment import (
    comments_today,
    load_comment_history,
    pending_likes,
    run_once,
)


def _like(user: str, post_id: str) -> dict:
    return {
        "username": user,
        "post_url": f"https://www.threads.com/@{user}/post/{post_id}",
        "text": f"nak cari kelas english {post_id}",
        "intent": "looking_for_class",
    }


@contextmanager
def _fake_context(headless=True, wait_seconds=0):
    yield SimpleNamespace(close=MagicMock())


class TestEngagementCommentRunner(unittest.TestCase):
    def _write_json(self, path: Path, data: dict) -> None:
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def _run(self, tmp: Path, likes: list, comments: list | None = None, **kwargs):
        likes_file = tmp / "engagement_history.json"
        comment_file = tmp / "comment_history.json"
        self._write_json(likes_file, {"likes": likes})
        self._write_json(comment_file, {"comments": comments or [], "attempts": {}})

        comment_mock = MagicMock(return_value=(True, "komen berjaya"))
        with (
            patch.object(config, "ENGAGEMENT_FILE", likes_file),
            patch.object(config, "COMMENT_HISTORY_FILE", comment_file),
            patch("engagement_comment.logger") as logger_mock,
            patch("engagement_comment.threads_context", _fake_context),
            patch("engagement_comment.open_post_and_comment", comment_mock),
            patch("engagement_comment.time.sleep") as sleep_mock,
            patch("builtins.print"),
        ):
            ok = run_once(dry_run=kwargs.pop("dry_run", False), **kwargs)
            history = load_comment_history()
        return ok, comment_mock, sleep_mock, logger_mock, history

    def test_pending_likes_excludes_only_commented_and_deleted_posts(self) -> None:
        likes = [_like("a", "A"), _like("b", "B"), _like("c", "C")]
        comments = [{"post_url": "https://www.threads.com/@a/post/A", "status": "komen berjaya"}]
        attempts = {
            "https://www.threads.com/@b/post/B": {
                "count": 1,
                "permanent": True,
                "status": "post telah dipadam atau tidak wujud",
            }
        }
        pending = pending_likes({"likes": likes}, {"comments": comments, "attempts": attempts})
        self.assertEqual([p["username"] for p in pending], ["c"])

    def test_transient_failures_stay_pending_forever(self) -> None:
        """Gagal sementara (termasuk rekod lama count>=2) tidak pernah jadi gagal kekal."""
        likes = [_like("a", "A")]
        attempts = {
            "https://www.threads.com/@a/post/A": {"count": 9, "status": "ralat: Page.goto: net::ERR_CONNECTION_ABORTED"}
        }
        pending = pending_likes({"likes": likes}, {"comments": [], "attempts": attempts})
        self.assertEqual([p["username"] for p in pending], ["a"])

    def test_pending_puts_least_attempted_posts_first(self) -> None:
        likes = [_like("a", "A"), _like("b", "B"), _like("c", "C")]
        attempts = {
            "https://www.threads.com/@a/post/A": {"count": 3, "status": "ralat: timeout"},
            "https://www.threads.com/@b/post/B": {"count": 1, "status": "ralat: timeout"},
        }
        pending = pending_likes({"likes": likes}, {"comments": [], "attempts": attempts})
        self.assertEqual([p["username"] for p in pending], ["c", "b", "a"])

    def test_comments_today_counts_only_done_status_today(self) -> None:
        from datetime import datetime

        now = datetime(2026, 12, 23, 15, 0)
        data = {
            "comments": [
                {"timestamp": "2026-12-23 10:00:00", "status": "komen berjaya"},
                {"timestamp": "2026-12-23 11:00:00", "status": "sudah dikomen"},
                {"timestamp": "2026-12-23 12:00:00", "status": "ralat: x"},
                {"timestamp": "2026-12-22 23:59:00", "status": "komen berjaya"},
            ]
        }
        self.assertEqual(comments_today(data, now), 2)

    def test_dry_run_checks_but_never_posts_or_records(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ok, comment_mock, sleep_mock, _logger, history = self._run(
                Path(td), [_like("a", "A"), _like("b", "B")],
                dry_run=True, max_comments=5, respect_hours=False,
            )
        self.assertTrue(ok)
        self.assertEqual(comment_mock.call_count, 2)
        # open_post_and_comment dipanggil dengan dry_run=True
        self.assertTrue(all(call.kwargs.get("dry_run") is True for call in comment_mock.call_args_list))
        sleep_mock.assert_not_called()
        self.assertEqual(history["comments"], [])

    def test_live_comments_likes_with_random_delay_and_records(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ok, comment_mock, sleep_mock, logger_mock, history = self._run(
                Path(td), [_like("a", "A"), _like("b", "B")],
                dry_run=False, max_comments=5, respect_hours=False,
                delay_min=1, delay_max=2,
            )
        self.assertTrue(ok)
        self.assertEqual(comment_mock.call_count, 2)
        self.assertTrue(all(call.kwargs.get("dry_run") is False for call in comment_mock.call_args_list))
        self.assertEqual(sleep_mock.call_count, 1)  # jeda hanya antara komen
        self.assertEqual([c["status"] for c in history["comments"]], ["komen berjaya", "komen berjaya"])
        self.assertEqual(logger_mock.info.call_count, 2)

    def test_live_marks_already_commented_as_done(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            comment_mock = MagicMock(return_value=(True, "sudah dikomen"))
            likes_file = Path(td) / "engagement_history.json"
            comment_file = Path(td) / "comment_history.json"
            self._write_json(likes_file, {"likes": [_like("a", "A")]})
            self._write_json(comment_file, {"comments": [], "attempts": {}})
            with (
                patch.object(config, "ENGAGEMENT_FILE", likes_file),
                patch.object(config, "COMMENT_HISTORY_FILE", comment_file),
                patch("engagement_comment.logger"),
                patch("engagement_comment.threads_context", _fake_context),
                patch("engagement_comment.open_post_and_comment", comment_mock),
                patch("builtins.print"),
            ):
                ok = run_once(dry_run=False, max_comments=5, respect_hours=False)
                history = load_comment_history()
        self.assertTrue(ok)
        self.assertEqual(history["comments"][0]["status"], "sudah dikomen")
        self.assertEqual(pending_likes({"likes": [_like("a", "A")]}, history), [])

    def test_transient_failure_keeps_retrying_never_permanent(self) -> None:
        """Gagal sementara (rangkaian / butang Post) dicuba semula tanpa henti."""
        with tempfile.TemporaryDirectory() as td:
            comment_mock = MagicMock(return_value=(False, "ralat: Page.goto: net::ERR_CONNECTION_ABORTED"))
            likes_file = Path(td) / "engagement_history.json"
            comment_file = Path(td) / "comment_history.json"
            self._write_json(likes_file, {"likes": [_like("a", "A")]})
            self._write_json(comment_file, {"comments": [], "attempts": {}})
            with (
                patch.object(config, "ENGAGEMENT_FILE", likes_file),
                patch.object(config, "COMMENT_HISTORY_FILE", comment_file),
                patch("engagement_comment.logger"),
                patch("engagement_comment.threads_context", _fake_context),
                patch("engagement_comment.open_post_and_comment", comment_mock),
                patch("builtins.print"),
            ):
                for _ in range(5):
                    run_once(dry_run=False, max_comments=5, respect_hours=False)
                history = load_comment_history()
                att = history["attempts"]["https://www.threads.com/@a/post/A"]
                self.assertEqual(att["count"], 5)
                self.assertFalse(att["permanent"])
                # Masih dalam senarai — akan dicuba lagi pada pusingan seterusnya.
                self.assertEqual(len(pending_likes({"likes": [_like("a", "A")]}, history)), 1)

    def test_deleted_post_marked_permanent_and_skipped_forever(self) -> None:
        from commenter import POST_DELETED_STATUS

        with tempfile.TemporaryDirectory() as td:
            comment_mock = MagicMock(return_value=(False, POST_DELETED_STATUS))
            likes_file = Path(td) / "engagement_history.json"
            comment_file = Path(td) / "comment_history.json"
            self._write_json(likes_file, {"likes": [_like("a", "A"), _like("b", "B")]})
            self._write_json(comment_file, {"comments": [], "attempts": {}})
            with (
                patch.object(config, "ENGAGEMENT_FILE", likes_file),
                patch.object(config, "COMMENT_HISTORY_FILE", comment_file),
                patch("engagement_comment.logger"),
                patch("engagement_comment.threads_context", _fake_context),
                patch("engagement_comment.open_post_and_comment", comment_mock),
                patch("builtins.print"),
            ):
                run_once(dry_run=False, max_comments=1, respect_hours=False)
                history = load_comment_history()
            att = history["attempts"]["https://www.threads.com/@a/post/A"]
            self.assertTrue(att["permanent"])
            pending = pending_likes({"likes": [_like("a", "A"), _like("b", "B")]}, history)
            self.assertEqual([p["username"] for p in pending], ["b"])

    def test_open_post_and_comment_detects_deleted_post(self) -> None:
        """Halaman post yang dialih ke profil (post dipadam) -> POST_DELETED_STATUS."""
        from commenter import POST_DELETED_STATUS, open_post_and_comment

        page = MagicMock()
        page.url = "https://www.threads.com/@saas_house_"
        page.inner_text.return_value = "saas_house_"
        ctx = MagicMock()
        ctx.new_page.return_value = page
        ok, status = open_post_and_comment(
            ctx, "https://www.threads.com/@saas_house_/post/DhnVIHnn4JL", "teks komen", dry_run=False
        )
        self.assertFalse(ok)
        self.assertEqual(status, POST_DELETED_STATUS)

    def test_post_gone_detection_markers(self) -> None:
        from commenter import _post_page_gone

        class FakePage:
            def __init__(self, url: str, body: str = "") -> None:
                self.url = url
                self._body = body

            def inner_text(self, _selector: str) -> str:
                return self._body

        live = FakePage("https://www.threads.com/@user/post/ABC123", "Thread | 12 views | user | Hello")
        self.assertFalse(_post_page_gone(live, "ABC123"))
        # URL dialih ke profil (post dipadam)
        self.assertTrue(_post_page_gone(FakePage("https://www.threads.com/@user", "profile"), "ABC123"))
        # Halaman "the page is gone"
        self.assertTrue(_post_page_gone(FakePage("https://www.threads.com/@x/post/ABC123", "Not all who wander are lost, but this page is"), "ABC123"))

    def test_outside_active_hours_skips_all(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with patch.object(config, "COMMENT_ACTIVE_HOURS", (0, 0)):
                ok, comment_mock, _sleep, _logger, history = self._run(
                    Path(td), [_like("a", "A")], dry_run=False, max_comments=5,
                    respect_hours=True,
                )
        self.assertTrue(ok)
        comment_mock.assert_not_called()
        self.assertEqual(history["comments"], [])

    def test_daily_cap_skips_when_reached(self) -> None:
        from datetime import datetime

        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        existing = [{"timestamp": stamp, "status": "komen berjaya", "post_url": "x"}]
        with tempfile.TemporaryDirectory() as td:
            with patch.object(config, "COMMENT_DAILY_MAX", 1):
                ok, comment_mock, _sleep, _logger, history = self._run(
                    Path(td), [_like("a", "A")], comments=existing,
                    dry_run=False, max_comments=5, respect_hours=False,
                )
        self.assertTrue(ok)
        comment_mock.assert_not_called()
        self.assertEqual(len(history["comments"]), 1)

    def test_daily_cap_zero_means_unlimited(self) -> None:
        from datetime import datetime

        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        existing = [
            {"timestamp": stamp, "status": "komen berjaya", "post_url": f"https://www.threads.com/@x/post/X{i}"}
            for i in range(15)
        ]
        with tempfile.TemporaryDirectory() as td:
            with patch.object(config, "COMMENT_DAILY_MAX", 0):
                ok, comment_mock, _sleep, _logger, history = self._run(
                    Path(td), [_like("a", "A")], comments=existing,
                    dry_run=False, max_comments=5, respect_hours=False,
                    delay_min=1, delay_max=2,
                )
        self.assertTrue(ok)
        self.assertEqual(comment_mock.call_count, 1)
        self.assertEqual(len(history["comments"]), 16)

    def test_comment_logger_is_separate_from_posting_log(self) -> None:
        import engagement_comment as ec

        self.assertFalse(ec.logger.propagate)
        self.assertNotEqual(ec.logger.name, "root")
        self.assertTrue(str(ec.config.COMMENT_LOG_FILE).endswith("comment_activity.log"))

    def test_extract_post_id_from_permalink(self) -> None:
        from commenter import extract_post_id

        self.assertEqual(
            extract_post_id("https://www.threads.com/@hidayahahmad._/post/DhSpFBGI1wU"),
            "DhSpFBGI1wU",
        )
        self.assertEqual(extract_post_id("https://www.threads.com/@a/post/DhRwLgmOWXc/"), "DhRwLgmOWXc")
        self.assertEqual(extract_post_id("https://www.threads.com/@a"), "")

    def test_resolve_root_post_climbs_from_comment_to_main_post(self) -> None:
        """Post yang di-like ialah komen (reply) -> komen sepatutnya pada POST UTAMA (root)."""
        from commenter import parse_thread_posts, resolve_root_post

        def post(code: str, pk: str, user: str, reply_to: str = "") -> dict:
            return {
                "code": code,
                "pk": pk,
                "user": {"username": user},
                "text_post_app_info": {"reply_to_post_id": reply_to or None},
            }

        data = {
            "require": {
                "data": {
                    "posts": [
                        post("ROOT1", "1001", "ainahafizahmf"),
                        post("REPLY2", "1002", "_nurf4", "1001"),
                        post("REPLY3", "1003", "zliaabdullah22", "1002"),
                    ]
                }
            }
        }
        html = '<script type="application/json">' + json.dumps(data) + "</script>"
        posts = parse_thread_posts(html)
        self.assertEqual(len(posts), 3)
        self.assertEqual(resolve_root_post(html, "REPLY3"), ("ROOT1", "ainahafizahmf"))
        self.assertEqual(resolve_root_post(html, "REPLY2"), ("ROOT1", "ainahafizahmf"))
        # Post yang memang root kekal sebagai root
        self.assertEqual(resolve_root_post(html, "ROOT1"), ("ROOT1", "ainahafizahmf"))
        # Rantaian tidak lengkap / tiada JSON -> None (fallback kepada post asal)
        partial = {
            "require": {"posts": [post("REPLY9", "2002", "someone", "9999")]}
        }
        html_partial = '<script type="application/json">' + json.dumps(partial) + "</script>"
        self.assertIsNone(resolve_root_post(html_partial, "REPLY9"))
        self.assertIsNone(resolve_root_post(html_partial, "MISSING"))
        self.assertIsNone(resolve_root_post("", "ROOT1"))


if __name__ == "__main__":
    unittest.main()
