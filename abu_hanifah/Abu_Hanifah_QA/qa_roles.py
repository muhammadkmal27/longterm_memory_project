"""Peranan (role) Fasa 8 — jalankan audit sebagai pelawat, user biasa & user berbayar.

Bahagian ini **bukan read-only**: ia mendaftar satu akaun ujian baharu melalui borang
pendaftaran aplikasi (Turnstile diuji dengan site key ujian Cloudflare), kemudian (jika
diminta) menaik taraf akaun itu kepada pengguna berbayar melalui aliran pembayaran
sandbox aplikasi (cth. ToyyibPay sandbox `dev.toyyibpay.com`).

Ia hanya dijalankan bila `--roles` menyebut `free` / `paid`. Mod lalai Fasa 8 (guest
sahaja) kekal 100% read-only.

Setiap sesi peranan disimpan sebagai `storage_state` Playwright (cookies + localStorage)
dalam `.qa_audit/roles/` supaya crawl setiap peranan berlaku dalam konteks berasingan.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse


def _normalized_host(url: str) -> str:
    """Host[:port] tanpa port lalai (http:80 / https:443) — elak localhost:80 != localhost."""
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    try:
        port = parsed.port
    except ValueError:
        port = None
    default_port = 443 if parsed.scheme == "https" else 80
    if port and port != default_port:
        return f"{host}:{port}"
    return host

VIEWPORT = {"width": 1440, "height": 900}

ROLE_LABELS = {
    "guest": "Pelawat (tanpa log masuk)",
    "free": "User Biasa (akaun percuma)",
    "paid": "User Berbayar (selepas ToyyibPay sandbox)",
    "admin": "Admin (panel admin)",
}

_EMAIL_DOMAIN = "qa.bijakenglish.test"
_PASSWORD = "QaFasa8Test!2026"

_PAY_HOST_RE = re.compile(r"toyyibpay\.com$", re.IGNORECASE)

# Kata kunci butang untuk menavigasi halaman pembayaran sandbox (pelbagai langkah).
_PAY_BUTTON_KEYWORDS = (
    "confirm", "sahkan", "teruskan", "continue", "proceed", "bayar sekarang", "bayar",
    "pay now", "pay", "submit", "hantar", "ya", "ok",
)


def parse_roles(raw: str | None) -> list[str]:
    """'guest,free,paid' -> ['guest', 'free', 'paid'] (hanya kunci yang dikenali)."""
    text = str(raw or "").strip().lower()
    if not text:
        return ["guest"]
    keys: list[str] = []
    for part in re.split(r"[,\s]+", text):
        key = part.strip()
        if key in ROLE_LABELS and key not in keys:
            keys.append(key)
    return keys or ["guest"]


def role_spec(key: str, state_path: Path | str | None = None) -> dict:
    return {
        "key": key,
        "label": ROLE_LABELS.get(key, key),
        "storage_state": str(state_path) if state_path else None,
    }


def _log(progress, msg: str) -> None:
    if progress:
        progress(f"[Fasa 8] {msg}")


def _wait_local_storage_token(page, timeout_s: float = 20.0) -> str:
    """Tunggu sehingga login/daftar berjaya (localStorage `auth-token` diisi)."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            token = page.evaluate("() => localStorage.getItem('auth-token')")
            if token:
                return str(token)
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(400)
    return ""


def _register_free_user(page, base_url: str, email: str, progress=None) -> bool:
    """Daftar akaun percuma melalui borang /register (Turnstile site key ujian)."""
    _log(progress, f"Role free: mendaftar akaun ujian {email} melalui /register ...")
    page.goto(base_url.rstrip("/") + "/register", wait_until="domcontentloaded", timeout=45000)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:  # noqa: BLE001
        pass
    page.fill("#name", "QA Fasa 8")
    page.fill("#email", email)
    page.fill("#password", _PASSWORD)
    # Turnstile (site key ujian 1x000...) biasanya selesai serta-merta; beri masa widget dimuatkan.
    page.wait_for_timeout(4000)
    for attempt in range(1, 5):
        page.click('button[type="submit"]')
        token = _wait_local_storage_token(page, timeout_s=12.0)
        if token:
            _log(progress, f"Role free: pendaftaran berjaya (percubaan {attempt}).")
            return True
        page.wait_for_timeout(2500)
    _log(progress, "Role free: pendaftaran gagal (tiada auth-token dalam localStorage).")
    return False


def _login_admin(page, base_url: str, progress=None) -> bool:
    """Log masuk sebagai admin melalui API `/api/login` (Turnstile diuji dengan token palsu + secret ujian).

    Kredensial diambil daripada env `QA_ADMIN_EMAIL` / `QA_ADMIN_PASSWORD` — tidak disimpan dalam repo.
    """
    email = (os.getenv("QA_ADMIN_EMAIL") or "").strip()
    password = (os.getenv("QA_ADMIN_PASSWORD") or "").strip()
    if not email or not password:
        _log(progress, "Role admin: QA_ADMIN_EMAIL / QA_ADMIN_PASSWORD tidak ditetapkan — dilangkau.")
        return False
    _log(progress, f"Role admin: log masuk sebagai {email} melalui /api/login ...")
    page.goto(base_url.rstrip("/") + "/login", wait_until="domcontentloaded", timeout=45000)
    try:
        data = page.evaluate(
            """async (creds) => {
                try {
                    const r = await fetch('/api/login', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json', Accept: 'application/json'},
                        body: JSON.stringify({
                            email: creds.email,
                            password: creds.password,
                            'cf-turnstile-response': 'qa-fasa8-admin-token'
                        })
                    });
                    const j = await r.json().catch(() => ({}));
                    return {status: r.status, token: j.token || '', user: j.user || null};
                } catch (e) {
                    return {status: 0, token: '', user: null, error: String(e)};
                }
            }""",
            {"email": email, "password": password},
        )
    except Exception as exc:  # noqa: BLE001
        _log(progress, f"Role admin: ralat log masuk ({type(exc).__name__}).")
        return False
    if not isinstance(data, dict) or not data.get("token"):
        status = data.get("status") if isinstance(data, dict) else "?"
        _log(progress, f"Role admin: log masuk gagal (HTTP {status}).")
        return False
    page.evaluate(
        """(d) => {
            localStorage.setItem('auth-token', d.token);
            localStorage.setItem('auth-user', JSON.stringify(d.user));
        }""",
        {"token": data["token"], "user": data.get("user")},
    )
    _log(progress, "Role admin: log masuk berjaya.")
    return True


def _describe_pay_page(page) -> dict:
    """Ringkasan elemen penting halaman pembayaran (untuk log & pemilihan butang)."""
    try:
        return page.evaluate(
            """() => {
              const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
              const btns = Array.from(document.querySelectorAll('button, input[type=submit], a.btn, a[role=button]'))
                .filter(b => b.offsetParent !== null)
                .map(b => norm(b.innerText || b.value || b.getAttribute('aria-label') || ''))
                .filter(Boolean).slice(0, 30);
              const inputs = Array.from(document.querySelectorAll('input, select'))
                .filter(i => i.offsetParent !== null)
                .map(i => ({name: i.name || i.id || '', type: i.type || i.tagName.toLowerCase(),
                            value: i.type === 'checkbox' || i.type === 'radio' ? i.value : ''})).slice(0, 30);
              return {title: document.title || '', url: location.href, buttons: btns, inputs};
            }"""
        )
    except Exception:  # noqa: BLE001
        return {"title": "", "url": "", "buttons": [], "inputs": []}


def _click_first(page, selectors: list[str]) -> bool:
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() and loc.is_visible():
                loc.click(timeout=8000)
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _pay_toyyibpay_sandbox(page, base_url: str, timeout_s: float = 180.0, progress=None) -> bool:
    """Habiskan aliran pembayaran sandbox ToyyibPay sehingga kembali ke aplikasi.

    Halaman bil sandbox (`dev.toyyibpay.com/<billcode>`): pilih bank FPX -> tanda setuju ->
    klik butang `Proceed to <bank>` -> halaman **Bank Simulator** -> klik `Success` ->
    redirect ke `success_url` aplikasi (cth `/subscription?success=1&...`).
    """
    base_host = _normalized_host(base_url)
    deadline = time.time() + timeout_s
    step = 0
    while time.time() < deadline:
        current = page.url
        if _normalized_host(current) == base_host:
            _log(progress, f"Role paid: kembali ke aplikasi ({current[:120]}).")
            return True
        step += 1
        # 1) Halaman simulator bank sandbox: klik "Success".
        try:
            sim_btn = page.get_by_role("button", name=re.compile(r"^\s*Success\s*$", re.IGNORECASE)).first
            if sim_btn.count() and sim_btn.is_visible():
                _log(progress, "Role paid: klik 'Success' di simulator bank ToyyibPay sandbox.")
                sim_btn.click(timeout=8000)
                page.wait_for_timeout(3000)
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                continue
        except Exception:  # noqa: BLE001
            pass
        # 2) Halaman bil sandbox: pilih bank + setuju + Proceed.
        try:
            select = page.locator("select#select-bank").first
            if select.count() and select.is_visible():
                values = select.locator("option").evaluate_all(
                    "els => els.map(e => e.value).filter(v => v && v.trim())"
                )
                if values:
                    select.select_option(value=values[0])
                try:
                    agree = page.locator("input#agree").first
                    if agree.count() and not agree.is_checked():
                        agree.check(force=True)
                except Exception:  # noqa: BLE001
                    pass
                page.wait_for_timeout(800)
                proceed = page.locator("button.form-submit.enable").first
                proceed.wait_for(state="visible", timeout=8000)
                _log(progress, f"Role paid: pilih bank {values[0] if values else '?'} lalu klik Proceed (langkah {step}).")
                proceed.click(timeout=8000)
                page.wait_for_timeout(3500)
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=15000)
                except Exception:  # noqa: BLE001
                    pass
                continue
        except Exception:  # noqa: BLE001
            pass
        # 3) Fallback generik: klik butang mengikut kata kunci.
        info = _describe_pay_page(page)
        _log(
            progress,
            f"Role paid: langkah {step} di {current[:110]} ({info.get('title', '')[:50]}) ? "
            f"butang: {', '.join(info.get('buttons', [])[:6]) or '(tiada)'}",
        )
        clicked = False
        for kw in _PAY_BUTTON_KEYWORDS:
            try:
                loc = page.get_by_role("button", name=re.compile(kw, re.IGNORECASE))
                for i in range(min(loc.count(), 5)):
                    cand = loc.nth(i)
                    if not cand.is_visible() or not cand.is_enabled():
                        continue
                    label = (cand.inner_text() or "").strip().lower()
                    if re.search(r"\bfail|batal|cancel|kembali|back", label):
                        continue
                    cand.click(timeout=8000)
                    clicked = True
                    break
                if clicked:
                    break
            except Exception:  # noqa: BLE001
                continue
        if not clicked:
            clicked = _click_first(
                page,
                ['button[type="submit"]:not(.disable)', 'input[type="submit"]', "button.btn-primary"],
            )
        try:
            page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(2500)
    _log(progress, "Role paid: tamat masa menunggu pembayaran sandbox selesai.")
    return False


def _api_create_bill(page) -> tuple[str, str]:
    """Fallback: cipta bil ToyyibPay sandbox melalui API aplikasi (token dalam localStorage).

    Digunakan bila laluan UI (/promo) gagal (cth halaman ralat JS). Token Turnstile yang
    dihantar ialah token ujian ? hanya berfungsi dengan kunci Turnstile ujian (`1x...`).
    """
    res = page.evaluate(
        """async () => {
            const t = localStorage.getItem('auth-token');
            if (!t) return {error: 'tiada auth-token dalam localStorage'};
            const r = await fetch('/api/subscription/toyyibpay/create-bill', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    Accept: 'application/json',
                    Authorization: 'Bearer ' + t,
                },
                body: JSON.stringify({
                    success_url: location.origin + '/subscription?success=1',
                    'cf-turnstile-response': 'qa-fasa8-test-token',
                }),
            });
            const j = await r.json().catch(() => ({}));
            if (r.ok && j && j.url) return {url: j.url};
            return {error: (j && j.message) || ('HTTP ' + r.status)};
        }"""
    )
    if isinstance(res, dict) and res.get("url"):
        return str(res["url"]), ""
    return "", str((res or {}).get("error") or "ralat API create-bill")[:300]


def _start_bill_via_ui(page, base_url: str, progress=None, evidence_dir: Path | None = None) -> tuple[str, str]:
    """Cuba mulakan bil melalui /promo (dialog Turnstile -> Teruskan Pembayaran)."""
    root = base_url.rstrip("/")
    _log(progress, "Role paid: membuka /promo dan memulakan ToyyibPay sandbox melalui UI ...")
    page.goto(root + "/promo", wait_until="domcontentloaded", timeout=45000)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:  # noqa: BLE001
        pass
    try:
        page.get_by_role("button", name=re.compile(r"MULA BELAJAR SEKARANG", re.IGNORECASE)).first.click(
            timeout=20000
        )
    except Exception as exc:  # noqa: BLE001
        if evidence_dir is not None:
            try:
                page.screenshot(path=str(evidence_dir / "paid_promo_ui_gagal.png"), full_page=True)
            except Exception:  # noqa: BLE001
                pass
        return "", f"butang pelan ToyyibPay di /promo tidak dijumpai ({str(exc).splitlines()[0][:120]})"
    page.wait_for_timeout(4500)  # beri Turnstile dalam dialog selesai

    try:
        continue_btn = page.get_by_role("button", name=re.compile(r"Teruskan Pembayaran", re.IGNORECASE)).first
        continue_btn.wait_for(state="visible", timeout=15000)
        deadline = time.time() + 25000
        while time.time() < deadline and continue_btn.is_disabled():
            page.wait_for_timeout(500)
        continue_btn.click(timeout=10000)
    except Exception as exc:  # noqa: BLE001
        return "", f"dialog Turnstile / butang Teruskan Pembayaran gagal ({str(exc).splitlines()[0][:120]})"

    deadline = time.time() + 60000
    while time.time() < deadline:
        if _PAY_HOST_RE.search(urlparse(page.url).netloc.lower()):
            return page.url, ""
        page.wait_for_timeout(1000)
    return "", f"tidak diarahkan ke ToyyibPay (URL semasa: {page.url[:120]})"


def _wait_subscription_active(page, timeout_s: float = 45.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            token = page.evaluate("() => localStorage.getItem('auth-token')")
            if token:
                data = page.evaluate(
                    """async (t) => {
                        const r = await fetch('/api/subscription/status', {
                            headers: {Authorization: 'Bearer ' + t, Accept: 'application/json'}
                        });
                        if (!r.ok) return {ok: false, status: r.status};
                        const j = await r.json();
                        return {ok: !!(j && j.has_active)};
                    }""",
                    token,
                )
                if isinstance(data, dict) and data.get("ok"):
                    return True
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(2000)
    return False


def _upgrade_to_paid(page, base_url: str, progress=None, evidence_dir: Path | None = None) -> dict:
    """Naik taraf akaun ujian ke user berbayar melalui ToyyibPay sandbox.

    Cuba laluan UI (/promo) dahulu; jika gagal (cth halaman ralat JS), gunakan fallback
    API aplikasi (`create-bill`) supaya aliran pembayaran sandbox tetap dapat diuji.
    """
    out = {"ok": False, "billcode": "", "message": "", "path": "", "ui_error": ""}
    root = base_url.rstrip("/")

    bill_url, ui_err = _start_bill_via_ui(page, base_url, progress=progress, evidence_dir=evidence_dir)
    if bill_url:
        out["path"] = "ui"
    else:
        out["ui_error"] = ui_err
        _log(progress, f"Role paid: laluan UI /promo gagal ({ui_err}) ? cuba fallback API create-bill ...")
        page.goto(root + "/subscription", wait_until="domcontentloaded", timeout=45000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:  # noqa: BLE001
            pass
        bill_url, api_err = _api_create_bill(page)
        if not bill_url:
            out["message"] = f"UI /promo gagal ({ui_err}) dan API create-bill gagal ({api_err})."
            return out
        out["path"] = "api"
        _log(progress, "Role paid: bil sandbox dicipta melalui API aplikasi (fallback).")
        page.goto(bill_url, wait_until="domcontentloaded", timeout=45000)

    out["billcode"] = bill_url.rstrip("/").split("/")[-1]
    _log(progress, f"Role paid: halaman bil ToyyibPay sandbox -> {bill_url[:110]}")

    if not _pay_toyyibpay_sandbox(page, base_url, progress=progress):
        out["message"] = "Pembayaran sandbox tidak selesai dalam had masa."
        return out

    if _wait_subscription_active(page):
        out["ok"] = True
        note = f"langganan aktif (billcode {out['billcode']}, laluan {out['path']})"
        if out["ui_error"]:
            note += f"; laluan UI /promo gagal: {out['ui_error']}"
        out["message"] = note
    else:
        out["message"] = "Kembali ke aplikasi tetapi langganan belum aktif (verify-return gagal)."
    return out


def prepare_role_sessions(
    base_url: str,
    evidence_dir: Path | str,
    role_keys: list[str],
    *,
    progress=None,
    register_path: str = "/register",
) -> tuple[list[dict], list[str]]:
    """Sediakan storage_state untuk setiap peranan. Returns (role_specs, notes)."""
    evidence_dir = Path(evidence_dir)
    roles_dir = evidence_dir / "roles"
    notes: list[str] = []
    specs: list[dict] = []

    keys = [k for k in role_keys if k in ROLE_LABELS] or ["guest"]
    if "guest" in keys:
        specs.append(role_spec("guest"))

    needs_account = "free" in keys or "paid" in keys
    needs_admin = "admin" in keys
    if not needs_account and not needs_admin:
        return specs, notes
    roles_dir.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright

    from qa_visual import find_chrome_executable

    email = f"qa.fasa8.{int(time.time())}@{_EMAIL_DOMAIN}"
    free_state = roles_dir / "free_state.json"
    paid_state = roles_dir / "paid_state.json"
    meta: dict = {"email": email, "base_url": base_url, "register_path": register_path}

    with sync_playwright() as p:
        exe = find_chrome_executable()
        args = ["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-gpu", "--mute-audio"]
        browser = (
            p.chromium.launch(headless=True, executable_path=exe, args=args)
            if exe
            else p.chromium.launch(headless=True, args=args)
        )
        try:
            context = browser.new_context(viewport=VIEWPORT, locale="ms-MY", ignore_https_errors=True)
            page = context.new_page()
            if needs_account:
                if not _register_free_user(page, base_url, email, progress=progress):
                    notes.append(f"Role free/paid: pendaftaran akaun ujian `{email}` gagal — peranan dilangkau.")
                else:
                    context.storage_state(path=str(free_state))
                    meta["free_state"] = str(free_state)
                    specs.append(role_spec("free", free_state))
                    if "free" not in keys:
                        specs = [s for s in specs if s["key"] != "free"]
                    if "paid" in keys:
                        _log(progress, "Role paid: menaik taraf akaun ujian melalui ToyyibPay sandbox ...")
                        upg = _upgrade_to_paid(page, base_url, progress=progress, evidence_dir=evidence_dir)
                        meta["upgrade"] = upg
                        notes.append(f"ToyyibPay sandbox: {upg.get('message', '')}")
                        if upg.get("ok"):
                            context.storage_state(path=str(paid_state))
                            meta["paid_state"] = str(paid_state)
                            specs.append(role_spec("paid", paid_state))
                        else:
                            notes.append("Role paid: langganan tidak aktif — peranan 'paid' dilangkau.")
            if needs_admin:
                admin_state = roles_dir / "admin_state.json"
                if _login_admin(page, base_url, progress=progress):
                    context.storage_state(path=str(admin_state))
                    meta["admin_state"] = str(admin_state)
                    specs.append(role_spec("admin", admin_state))
                else:
                    notes.append(
                        "Role admin: log masuk gagal (tetapkan QA_ADMIN_EMAIL/QA_ADMIN_PASSWORD untuk DB QA) — peranan 'admin' dilangkau."
                    )
            context.close()
        finally:
            browser.close()

    (roles_dir / "role_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    order = {k: i for i, k in enumerate(ROLE_LABELS)}
    specs.sort(key=lambda r: order.get(r["key"], 99))
    return specs, notes
