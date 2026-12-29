"""Unit tests for Fasa 8 — AI-Assisted QA & Visual Audit (standalone)."""

from pathlib import Path
from unittest.mock import MagicMock, patch
import tempfile
import unittest

import qa_audit
import qa_docker
import qa_visual
from qa_config import QaSettings


def _page(index: int = 1, verdict: str = "ok", findings=None) -> dict:
    return {
        "index": index,
        "url": f"http://localhost:8000/p{index}",
        "final_url": f"http://localhost:8000/p{index}",
        "http_status": 200,
        "title": f"Halaman {index}",
        "screenshot": f".qa_audit/screenshots/{index:02d}_p{index}.png",
        "screenshot_path": f"C:/x/.qa_audit/screenshots/{index:02d}_p{index}.png",
        "metrics": {
            "title": f"Halaman {index}",
            "h1": [f"Tajuk {index}"],
            "h2": [],
            "textLength": 120,
            "excerpt": "Kandungan halaman contoh.",
            "brokenImages": [],
            "overflowX": False,
            "errorMarkers": [],
        },
        "telemetry": {
            "console_errors": [],
            "page_errors": [],
            "failed_requests": [],
            "http_errors": [],
        },
        "error": "",
        "duration_ms": 1200,
        "ai": {
            "verdict": verdict,
            "summary": "Ringkasan AI.",
            "findings": findings or [],
            "error": "",
            "model": "deepseek-flash",
        },
    }


def _result(pages=None, ok=True, error=""):
    return {
        "ok": ok,
        "project_dir": r"C:\Users\mypc\Desktop\Vocabulary",
        "project_name": "Vocabulary",
        "timestamp": "2026-12-28 14:00:00",
        "base_url": "http://localhost:8000",
        "compose_file": r"C:\Users\mypc\Desktop\Vocabulary\docker-compose.prod.yml",
        "compose_project_name": "abuqa_vocabulary",
        "docker_version": "29.8.2",
        "model": "deepseek-flash",
        "pages": pages if pages is not None else [_page(1), _page(2)],
        "error": error,
        "cleanup": {
            "skipped": False,
            "commands": [
                {"cmd": "docker compose ... down -v --rmi local --remove-orphans", "ok": True, "output": ""},
                {"cmd": "docker builder prune -f", "ok": True, "output": ""},
            ],
            "errors": [],
            "df_before": "Images 1GB",
            "df_after": "Images 0B",
            "stopped_desktop": False,
        },
        "docker_log_tail": "Container abuqa_vocabulary-web-1 Started",
        "df_before": "Images 1GB",
        "duration_seconds": 42.5,
        "report_path": r"C:\Users\mypc\Desktop\Vocabulary\ai_assisted_qa.md",
    }


class TestFasa8Triggers(unittest.TestCase):
    def test_trigger_detection(self) -> None:
        self.assertTrue(qa_audit.is_fasa8_request("Abu Hanifah jalankan fasa 8"))
        self.assertTrue(qa_audit.is_fasa8_request("abu hanifah, jalankan fasa 8 pada projek Vocabulary"))
        self.assertTrue(qa_audit.is_fasa8_request("jalankan fasa 8 visual audit"))
        self.assertFalse(qa_audit.is_fasa8_request("jalankan fasa 7"))
        self.assertFalse(qa_audit.is_fasa8_request("fasa 8 Abu Hanifah Safeguard"))
        self.assertFalse(qa_audit.is_fasa8_request(""))

    def test_extract_project_spec(self) -> None:
        self.assertEqual(
            qa_audit.extract_project_spec("Abu Hanifah jalankan fasa 8 pada projek Vocabulary"),
            "Vocabulary",
        )
        self.assertEqual(
            qa_audit.extract_project_spec("jalankan fasa 8 pada projek Booking System untuk ujian"),
            "Booking System",
        )
        self.assertEqual(
            qa_audit.extract_project_spec('fasa 8 projek "C:\\Users\\mypc\\Desktop\\Vocabulary"'),
            r"C:\Users\mypc\Desktop\Vocabulary",
        )
        self.assertEqual(qa_audit.extract_project_spec("Abu Hanifah jalankan fasa 8"), "")


class TestProjectAndCompose(unittest.TestCase):
    def _make_workspace(self, root: Path) -> None:
        for name, has_compose in (("Vocabulary", True), ("Vocabulary_Nestjs", True), ("OtherApp", False)):
            folder = root / name
            folder.mkdir()
            if has_compose:
                (folder / "docker-compose.prod.yml").write_text("services: {}\n", encoding="utf-8")

    def test_find_project_dir_prefers_shortest_compose_match(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._make_workspace(root)
            self.assertEqual(qa_docker.find_project_dir("Vocabulary", [root]).name, "Vocabulary")
            self.assertEqual(qa_docker.find_project_dir("nestjs", [root]).name, "Vocabulary_Nestjs")
            self.assertIsNone(qa_docker.find_project_dir("Tidak Wujud", [root]))

    def test_detect_compose_prefers_prod_then_dev(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.assertIsNone(qa_docker.detect_compose_file(root))
            (root / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
            self.assertEqual(qa_docker.detect_compose_file(root).name, "docker-compose.yml")
            (root / "docker-compose.prod.yml").write_text("services: {}\n", encoding="utf-8")
            self.assertEqual(qa_docker.detect_compose_file(root).name, "docker-compose.prod.yml")
            custom = root / "custom.yml"
            custom.write_text("services: {}\n", encoding="utf-8")
            self.assertEqual(qa_docker.detect_compose_file(root, "custom.yml").name, "custom.yml")

    def test_compose_ports_and_tunnel_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            compose = Path(td) / "docker-compose.prod.yml"
            compose.write_text(
                """
services:
  laravel-app:
    build: .
    ports:
      - "8000:8000"
  frontend-app:
    image: node:20
    ports:
      - "127.0.0.1:3000:3000"
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
  cloudflare-tunnel:
    image: cloudflare/cloudflared:latest
  stripe:
    image: stripe/stripe-cli
  debug-tools:
    image: busybox
    profiles: ["debug"]
""",
                encoding="utf-8",
            )
            info = qa_docker.compose_info(compose)
            self.assertTrue(info["has_build"])
            self.assertEqual(info["ports"], [80, 3000, 8000])
            self.assertEqual(
                qa_docker.select_services(info),
                ["laravel-app", "frontend-app", "nginx"],
            )
            self.assertEqual(set(qa_docker.compose_info(compose)["services"]), {
                "laravel-app", "frontend-app", "nginx", "cloudflare-tunnel", "stripe", "debug-tools",
            })

    def test_candidate_base_urls_from_ports_and_env(self) -> None:
        info = {"ports": [8000, 80]}
        urls = qa_docker.candidate_base_urls(info)
        self.assertEqual(urls[0], "http://localhost")
        self.assertEqual(urls[1], "http://localhost:8000")
        self.assertEqual(
            qa_docker.candidate_base_urls(info, env_url="http://localhost:3000")[0],
            "http://localhost:3000",
        )

    def test_cleanup_commands_are_project_scoped(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cwd = Path(td)
            compose = cwd / "docker-compose.prod.yml"
            compose.write_text("services: {}\n", encoding="utf-8")
            calls: list[list[str]] = []

            def fake_run(cmd, cwd=None, timeout=120):
                calls.append(cmd)
                if cmd[:3] == ["docker", "images", "-q"]:
                    return 0, "img-new"
                if cmd[:3] == ["docker", "system", "df"]:
                    return 0, "Images 0B"
                return 0, "ok"

            with patch.object(qa_docker, "run_cmd", side_effect=fake_run):
                summary = qa_docker.cleanup_docker(
                    compose, "abuqa_demo", cwd, images_before=set(), df_before="Images 1GB"
                )
            joined = [" ".join(c) for c in calls]
            self.assertTrue(any("down -v --rmi local --remove-orphans" in c for c in joined))
            self.assertTrue(any(c.startswith("docker image rm -f img-new") for c in joined))
            self.assertTrue(any(c == "docker builder prune -f" for c in joined))
            # Tidak sekali-kali guna prune global yang memusnahkan projek lain
            self.assertFalse(any("system prune" in c for c in joined))
            self.assertEqual(summary["df_before"], "Images 1GB")
            self.assertEqual(summary["df_after"], "Images 0B")


class TestVisualVerdictAndReport(unittest.TestCase):
    def test_normalize_url_dedupes_index_html(self) -> None:
        self.assertEqual(qa_visual.normalize_url("http://localhost:18080/"), "http://localhost:18080/")
        self.assertEqual(
            qa_visual.normalize_url("http://localhost:18080/index.html"),
            qa_visual.normalize_url("http://localhost:18080/"),
        )
        self.assertEqual(
            qa_visual.normalize_url("http://localhost:18080/about/index.html"),
            "http://localhost:18080/about",
        )

    def test_is_crawlable_skips_assets_and_logout(self) -> None:
        base = "http://localhost:8000"
        self.assertTrue(qa_visual.is_crawlable("http://localhost:8000/pricing", base))
        self.assertFalse(qa_visual.is_crawlable("https://other.com/x", base))
        self.assertFalse(qa_visual.is_crawlable("http://localhost:8000/app.js", base))
        self.assertFalse(qa_visual.is_crawlable("http://localhost:8000/logout", base))
        self.assertFalse(qa_visual.is_crawlable("http://localhost:8000/api/users", base))

    def test_is_crawlable_ignores_default_ports(self) -> None:
        self.assertTrue(qa_visual.is_crawlable("http://localhost:80/promo", "http://localhost"))
        self.assertTrue(qa_visual.is_crawlable("http://localhost/promo", "http://localhost:80"))
        self.assertFalse(qa_visual.is_crawlable("http://localhost:8080/promo", "http://localhost:80"))
        self.assertTrue(
            qa_visual.is_crawlable("https://bijakenglish.imat.my/video", "https://bijakenglish.imat.my:443")
        )

    def test_candidate_base_urls_omits_default_port_80(self) -> None:
        urls = qa_docker.candidate_base_urls({"ports": [80]})
        self.assertEqual(urls[0], "http://localhost")
        self.assertIn("http://localhost:8000", urls)
        self.assertNotIn("http://localhost:80", urls)

    def test_candidate_base_urls_keeps_non_default_port(self) -> None:
        self.assertEqual(qa_docker.candidate_base_urls({"ports": [8081]})[0], "http://localhost:8081")

    def test_parse_ai_verdict_valid_fenced_and_invalid(self) -> None:
        raw = (
            "```json\n"
            '{"verdict": "ok", "summary": "Nampak elok.", "findings": []}\n'
            "```"
        )
        parsed = qa_visual.parse_ai_verdict(raw)
        self.assertEqual(parsed["verdict"], "ok")
        self.assertEqual(parsed["findings"], [])

        broken = qa_visual.parse_ai_verdict(
            'bla {"verdict":"broken","summary":"x","findings":['
            '{"severity":"major","title":"Teks bertindih","evidence":"tajuk bertindih","confidence":88}]} bla'
        )
        self.assertEqual(broken["verdict"], "broken")
        self.assertEqual(broken["findings"][0]["severity"], "major")
        self.assertEqual(broken["findings"][0]["confidence"], 88)

        # verdict "ok" tetapi ada finding -> ditukar kepada warning
        inconsistent = qa_visual.parse_ai_verdict(
            '{"verdict":"ok","summary":"x","findings":['
            '{"severity":"minor","title":"kecil","evidence":"-","confidence":40}]}'
        )
        self.assertEqual(inconsistent["verdict"], "warning")
        self.assertIsNone(qa_visual.parse_ai_verdict("bukan json langsung"))
        self.assertIsNone(qa_visual.parse_ai_verdict(""))

    def test_visual_prompt_forbids_intentional_design_false_positive(self) -> None:
        page = _page(1)
        page["telemetry"]["console_errors"] = ["Failed to load resource: 404"]
        prompt = qa_visual.build_visual_prompt(page)
        self.assertIn("DO NOT report", prompt)
        self.assertIn("intentional design choices", prompt)
        self.assertIn("STRICT JSON ONLY", prompt)
        self.assertIn("Failed to load resource: 404", prompt)

    def test_build_report_sections_and_counts(self) -> None:
        pages = [
            _page(1, "ok"),
            _page(2, "warning", [
                {"severity": "minor", "title": "Imej banner rosak", "evidence": "alt text", "confidence": 90}
            ]),
            _page(3, "broken", [
                {"severity": "blocking", "title": "Halaman 500", "evidence": "Internal Server Error", "confidence": 98}
            ]),
        ]
        pages[1]["telemetry"]["http_errors"] = [{"status": 404, "url": "http://x/a.png", "type": "image"}]
        report = qa_audit.build_report(_result(pages))
        for needle in (
            "# AI-Assisted QA & Visual Audit — Vocabulary",
            "READ-ONLY",
            "DISYAKI ROSAK",
            "Halaman diuji:** 3",
            "blocking: 1",
            "Halaman 500",
            "Imej banner rosak",
            ".qa_audit/screenshots/03_p3.png",
            "Status Docker & Pembersihan",
            "docker builder prune -f",
            "Penggunaan cakera Docker SEBELUM audit",
            "Metodologi & Had Semakan",
            "Langkah Seterusnya",
        ):
            self.assertIn(needle, report)
        self.assertIn("HTTP >= 400", report)

    def test_voice_summary_success_and_failure(self) -> None:
        ok = _result()
        ok["pages"] = [
            _page(1, "ok"),
            _page(2, "broken", [
                {"severity": "blocking", "title": "Halaman 500", "evidence": "x", "confidence": 95}
            ]),
        ]
        text = qa_audit.voice_summary(ok)
        self.assertIn("Fasa 8 selesai", text)
        self.assertIn("1 OK", text)
        self.assertIn("Halaman 500", text)
        self.assertIn("ai_assisted_qa.md", text)
        self.assertIn("Docker sudah dibersihkan", text)

        failed = {"ok": False, "error": "Docker compose gagal", "cleanup": {"commands": [{"ok": True}]}}
        text = qa_audit.voice_summary(failed)
        self.assertIn("Maaf Tuan", text)
        self.assertIn("Docker compose gagal", text)
        self.assertIn("Tiada kod projek diubah", text)


class TestRoles(unittest.TestCase):
    def test_parse_roles_defaults_and_filter(self) -> None:
        import qa_roles

        self.assertEqual(qa_roles.parse_roles(None), ["guest"])
        self.assertEqual(qa_roles.parse_roles(""), ["guest"])
        self.assertEqual(qa_roles.parse_roles("guest,free,paid"), ["guest", "free", "paid"])
        self.assertEqual(qa_roles.parse_roles("free, paid"), ["free", "paid"])
        self.assertEqual(qa_roles.parse_roles("admin,paid,hantu"), ["admin", "paid"])
        self.assertEqual(qa_roles.parse_roles("guest,guest"), ["guest"])

    def test_role_spec_labels(self) -> None:
        import qa_roles

        self.assertIsNone(qa_roles.role_spec("guest")["storage_state"])
        paid = qa_roles.role_spec("paid", Path(".qa_audit/roles/paid_state.json"))
        self.assertEqual(paid["key"], "paid")
        self.assertIn("Berbayar", paid["label"])
        self.assertTrue(paid["storage_state"].endswith("paid_state.json"))

    def test_normalized_host_ignores_default_ports(self) -> None:
        import qa_roles

        self.assertEqual(qa_roles._normalized_host("http://localhost:80/subscription"), "localhost")
        self.assertEqual(qa_roles._normalized_host("http://localhost/subscription"), "localhost")
        self.assertEqual(qa_roles._normalized_host("https://bijakenglish.imat.my/"), "bijakenglish.imat.my")
        self.assertEqual(qa_roles._normalized_host("http://localhost:8081/"), "localhost:8081")
        self.assertEqual(qa_roles._normalized_host("https://dev.toyyibpay.com/x"), "dev.toyyibpay.com")

    def test_prepare_role_sessions_guest_only_is_read_only(self) -> None:
        import qa_roles

        with tempfile.TemporaryDirectory() as td:
            specs, notes = qa_roles.prepare_role_sessions("http://localhost", td, ["guest"])
            self.assertEqual([s["key"] for s in specs], ["guest"])
            self.assertEqual(notes, [])
            self.assertFalse((Path(td) / "roles").exists())

    def test_prepare_role_sessions_ignores_unknown_roles(self) -> None:
        import qa_roles

        with tempfile.TemporaryDirectory() as td:
            specs, notes = qa_roles.prepare_role_sessions("http://localhost", td, ["hantu"])
            self.assertEqual([s["key"] for s in specs], ["guest"])
            self.assertEqual(notes, [])

    def test_prepare_role_sessions_notes_when_register_fails(self) -> None:
        import qa_roles

        with tempfile.TemporaryDirectory() as td:
            fake_pw = MagicMock()
            with patch.dict("sys.modules", {"playwright": MagicMock(), "playwright.sync_api": fake_pw}):
                with patch.object(qa_roles, "_register_free_user", return_value=False):
                    specs, notes = qa_roles.prepare_role_sessions("http://localhost", td, ["guest", "paid"])
            self.assertEqual([s["key"] for s in specs], ["guest"])
            self.assertTrue(any("gagal" in n.lower() for n in notes))
            meta = (Path(td) / "roles" / "role_meta.json").read_text(encoding="utf-8")
            self.assertIn("qa.fasa8.", meta)

    def test_report_lists_roles_and_counts_per_role(self) -> None:
        guest_page = _page(1, "ok")
        guest_page["role"] = "guest"
        guest_page["role_label"] = "Pelawat (tanpa log masuk)"
        paid_page = _page(2, "broken", [
            {"severity": "blocking", "title": "Panel langganan kosong", "evidence": "-", "confidence": 90}
        ])
        paid_page["role"] = "paid"
        paid_page["role_label"] = "User Berbayar (selepas ToyyibPay sandbox)"
        result = _result([guest_page, paid_page])
        result["role_notes"] = ["ToyyibPay sandbox: Langganan aktif selepas pembayaran sandbox (billcode abc)."]
        report = qa_audit.build_report(result)
        self.assertIn("Peranan diuji:", report)
        self.assertIn("User Berbayar (selepas ToyyibPay sandbox) (paid): 1 halaman", report)
        self.assertIn("| # | Peranan | Halaman |", report)
        self.assertIn("Catatan peranan ujian:", report)
        self.assertIn("billcode abc", report)
        self.assertIn("[User Berbayar (selepas ToyyibPay sandbox)]", report)
        self.assertIn("Peranan diuji (--roles)", report)

    def test_report_guest_only_keeps_original_columns(self) -> None:
        report = qa_audit.build_report(_result([_page(1), _page(2)]))
        self.assertIn("| # | Halaman | URL |", report)
        self.assertNotIn("Peranan diuji", report)

    def test_report_prod_url_links_each_page_and_notes_manual_check(self) -> None:
        pages = [_page(1), _page(2)]
        pages[0]["url"] = pages[0]["final_url"] = "http://localhost:8000/promo"
        result = _result(pages)
        result["prod_url"] = "https://bijakenglish.imat.my/"
        result["base_url"] = "http://localhost:8000"
        report = qa_audit.build_report(result)
        self.assertIn("| URL production (semakan manual) | [https://bijakenglish.imat.my]", report)
        self.assertIn("| URL Production |", report)
        self.assertIn("[buka](https://bijakenglish.imat.my/promo)", report)
        self.assertIn("[buka](https://bijakenglish.imat.my/p2)", report)
        self.assertIn("- **Semak di production (manual):** [https://bijakenglish.imat.my/promo]", report)
        self.assertIn("tidak** melawat production", report)
        # Setiap baris dalam setiap jadual mesti ada bilangan kolum sama dengan headernya.
        block: list[str] = []
        for ln in report.splitlines() + [""]:
            if ln.startswith("|"):
                block.append(ln)
                continue
            if block:
                expected = block[0].count("|")
                for row in block:
                    self.assertEqual(row.count("|"), expected, row)
                block = []
        self.assertIn("| [buka](https://bijakenglish.imat.my/promo) | 200 |", report)

    def test_report_without_prod_url_has_no_prod_columns(self) -> None:
        report = qa_audit.build_report(_result([_page(1)]))
        self.assertNotIn("URL Production", report)
        self.assertNotIn("Semakan production", report)
        self.assertNotIn("Semak di production", report)

    def test_prod_page_url_maps_subpath_base(self) -> None:
        self.assertEqual(
            qa_audit._prod_page_url("http://localhost:8000/app/promo", "http://localhost:8000/app", "https://x.my/"),
            "https://x.my/promo",
        )
        self.assertEqual(qa_audit._prod_page_url("http://localhost/", "http://localhost", "https://x.my/"), "https://x.my/")
        self.assertEqual(qa_audit._prod_page_url("http://localhost/a", "http://localhost", ""), "")

    def test_wait_for_embeds_no_iframe_returns_false_without_waiting(self) -> None:
        page = MagicMock()
        page.locator.return_value.count.return_value = 0
        self.assertFalse(qa_visual._wait_for_embeds(page))
        page.wait_for_timeout.assert_not_called()

    def test_wait_for_embeds_waits_for_ready_frame_and_settle(self) -> None:
        page = MagicMock()
        embed = MagicMock()
        frame = MagicMock()
        frame.evaluate.return_value = "complete"
        embed.element_handle.return_value.content_frame.return_value = frame
        embeds = MagicMock()
        embeds.count.return_value = 1
        embeds.nth.return_value = embed
        page.locator.return_value = embeds
        self.assertTrue(qa_visual._wait_for_embeds(page, timeout_ms=1000))
        page.wait_for_timeout.assert_called_with(qa_visual.EMBED_SETTLE_MS)

    def test_wait_for_embeds_selector_matches_youtube(self) -> None:
        self.assertIn("youtube.com/embed", qa_visual.EMBED_SELECTOR)
        self.assertGreaterEqual(qa_visual.EMBED_SETTLE_MS, 3000)

    def test_detail_section_buckets_and_static_pages(self) -> None:
        self.assertEqual(qa_visual._detail_section("http://localhost/video/01a2bf51-abc"), "video")
        self.assertEqual(qa_visual._detail_section("http://localhost/special/01a2bf51-abc/"), "special")
        self.assertEqual(qa_visual._detail_section("http://localhost/quiz/en/01a2bf51-abc"), "quiz")
        self.assertEqual(qa_visual._detail_section("http://localhost/video"), "")
        self.assertEqual(qa_visual._detail_section("http://localhost/admin/videos"), "")
        self.assertEqual(qa_visual._detail_section("http://localhost/promo"), "")

    def test_parse_roles_accepts_admin(self) -> None:
        import qa_roles

        self.assertEqual(qa_roles.parse_roles("guest,free,paid,admin"), ["guest", "free", "paid", "admin"])
        self.assertIn("Admin", qa_roles.ROLE_LABELS["admin"])

    def test_admin_role_skipped_with_note_when_credentials_missing(self) -> None:
        import qa_roles

        fake_pw = MagicMock()
        with tempfile.TemporaryDirectory() as td:
            with patch.dict("sys.modules", {"playwright": MagicMock(), "playwright.sync_api": fake_pw}):
                with patch("qa_visual.find_chrome_executable", return_value=None), patch.dict(
                    "os.environ", {"QA_ADMIN_EMAIL": "", "QA_ADMIN_PASSWORD": ""}, clear=False
                ):
                    fake_pw.sync_playwright.return_value.__enter__.return_value.chromium.launch.return_value = MagicMock()
                    specs, notes = qa_roles.prepare_role_sessions("http://localhost", td, ["guest", "admin"])
        self.assertEqual([s["key"] for s in specs], ["guest"])
        self.assertTrue(any("Role admin" in n for n in notes))

    def test_login_admin_posts_credentials_and_sets_storage(self) -> None:
        import qa_roles

        page = MagicMock()
        page.evaluate.side_effect = [{"status": 200, "token": "tok-123", "user": {"role": "admin"}}, None]
        with patch.dict("os.environ", {"QA_ADMIN_EMAIL": "a@b.c", "QA_ADMIN_PASSWORD": "pw"}, clear=False):
            self.assertTrue(qa_roles._login_admin(page, "http://localhost"))
        args, kwargs = page.evaluate.call_args_list[1]
        self.assertEqual(args[1]["token"], "tok-123")

    def test_prune_old_screenshots_keeps_recent_and_removes_old(self) -> None:
        import os
        import time

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            fresh = d / "guest_01_home.png"
            fresh.write_bytes(b"x")
            old = d / "guest_02_video.png"
            old.write_bytes(b"x")
            old_ts = time.time() - (qa_visual.SHOT_RETENTION_DAYS + 1) * 86400
            os.utime(old, (old_ts, old_ts))
            removed = qa_visual.prune_old_screenshots(d)
            self.assertEqual(removed, 1)
            self.assertTrue(fresh.exists())
            self.assertFalse(old.exists())
            # lalai 0 = jangan buang apa-apa
            self.assertEqual(qa_visual.prune_old_screenshots(d, retention_days=0), 0)
            self.assertTrue(fresh.exists())


class TestRunAuditOrchestration(unittest.TestCase):
    def test_docker_failure_cleans_up_and_writes_no_report(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            project = Path(td)
            (project / "docker-compose.prod.yml").write_text(
                "services:\n  web:\n    build: .\n    ports:\n      - '18080:80'\n",
                encoding="utf-8",
            )
            source = project / "app.py"
            source.write_text("print('kod asal')\n", encoding="utf-8")
            cleanup_mock = MagicMock(return_value={"commands": [], "errors": [], "df_after": "x"})
            with (
                patch.object(qa_audit, "ensure_docker_running", return_value=(True, "29.8.2", False)),
                patch.object(qa_audit, "docker_df_text", return_value="df"),
                patch.object(qa_audit, "snapshot_image_ids", return_value=set()),
                patch.object(qa_audit, "compose_up", return_value=(False, "ERROR: build failed", ["docker"])),
                patch.object(qa_audit, "audit_site") as audit_mock,
                patch.object(qa_audit, "cleanup_docker", cleanup_mock),
            ):
                result = qa_audit.run_qa_audit(project, None, progress=lambda m: None)
            self.assertFalse(result["ok"])
            self.assertIn("build failed", result["error"])
            cleanup_mock.assert_called_once()
            audit_mock.assert_not_called()
            self.assertFalse((project / "ai_assisted_qa.md").exists())
            self.assertEqual(source.read_text(encoding="utf-8"), "print('kod asal')\n")

    def test_success_writes_report_and_does_not_modify_project_code(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            project = Path(td)
            (project / "docker-compose.prod.yml").write_text(
                "services:\n  web:\n    build: .\n    ports:\n      - '18080:80'\n",
                encoding="utf-8",
            )
            source = project / "app.py"
            source.write_text("print('kod asal')\n", encoding="utf-8")
            cleanup_mock = MagicMock(return_value={
                "skipped": False, "commands": [{"cmd": "docker builder prune -f", "ok": True}],
                "errors": [], "df_before": "df0", "df_after": "df1", "stopped_desktop": False,
            })
            pages = [_page(1, "ok"), _page(2, "warning", [
                {"severity": "minor", "title": "Imej rosak", "evidence": "alt", "confidence": 80}
            ])]
            with (
                patch.object(qa_audit, "ensure_docker_running", return_value=(True, "29.8.2", True)),
                patch.object(qa_audit, "docker_df_text", return_value="df0"),
                patch.object(qa_audit, "snapshot_image_ids", return_value={"img-old"}),
                patch.object(qa_audit, "compose_up", return_value=(True, "Started", ["docker"])),
                patch.object(qa_audit, "wait_for_base_url", return_value=("http://localhost:18080", 200, "")),
                patch.object(qa_audit, "audit_site", return_value=pages),
                patch.object(qa_audit, "cleanup_docker", cleanup_mock),
            ):
                result = qa_audit.run_qa_audit(project, None, progress=lambda m: None)
            self.assertTrue(result["ok"])
            report = project / "ai_assisted_qa.md"
            self.assertTrue(report.is_file())
            self.assertEqual(result["report_path"], str(report))
            content = report.read_text(encoding="utf-8")
            self.assertIn("Imej rosak", content)
            self.assertIn("Perlu semakan: 1", content)
            cleanup_mock.assert_called_once()
            # Kod projek tidak diubah; hanya laporan + folder bukti dicipta
            self.assertEqual(source.read_text(encoding="utf-8"), "print('kod asal')\n")
            self.assertTrue((project / ".qa_audit" / ".gitignore").is_file())


class TestFasa8CommandResolution(unittest.TestCase):
    def test_run_fasa8_command_invokes_audit_on_resolved_project(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Vocabulary").mkdir()
            (root / "Vocabulary" / "docker-compose.prod.yml").write_text(
                "services: {}\n", encoding="utf-8"
            )
            cfg = QaSettings(workspace_root=root)
            with patch.object(
                qa_audit, "run_qa_audit", return_value=_result(ok=True)
            ) as run_mock:
                reply = qa_audit.run_fasa8_command(
                    "Abu Hanifah jalankan fasa 8 pada projek Vocabulary", cfg
                )
            self.assertIn("Fasa 8 selesai", reply)
            run_mock.assert_called_once()
            self.assertEqual(run_mock.call_args[0][0].name, "Vocabulary")

    def test_resolve_project_command_ambiguous_or_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Alpha").mkdir()
            (root / "Alpha" / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
            (root / "Beta").mkdir()
            (root / "Beta" / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
            cfg = QaSettings(workspace_root=root)
            project, error = qa_audit.resolve_project_for_command("jalankan fasa 8", cfg)
            self.assertIsNone(project)
            self.assertIn("projek yang mana", error.lower())
            project, error = qa_audit.resolve_project_for_command("jalankan fasa 8 pada projek Alpha", cfg)
            self.assertEqual(project.name, "Alpha")
            self.assertEqual(error, "")


if __name__ == "__main__":
    unittest.main()
