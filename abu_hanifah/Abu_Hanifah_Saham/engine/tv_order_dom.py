"""Verified Playwright DOM helpers for TradingView Paper Trading ('Stock Paper Trade BBMTF')."""

from __future__ import annotations

from typing import Any


def format_bursa_order_price(price: float) -> str:
    """Format MYR order price using Bursa Malaysia tick precision."""
    val = float(price)
    if val <= 0:
        raise ValueError(f"Order price must be positive, got {price!r}")
    return f"{val:.3f}" if val < 1.0 else f"{val:.2f}"


def is_tv_logged_in(page: Any) -> bool:
    """Return True when TradingView session shows an authenticated account."""
    sign_btn = page.locator('button:has-text("Sign in"), [data-name="header-user-menu-sign-in"]').first
    try:
        return not sign_btn.is_visible(timeout=2000)
    except Exception:
        return True


def _click_exact_tab(page: Any, label: str, scope_selector: str | None = None) -> bool:
    """Click a visible TradingView UI button/tab matching exact trimmed label without brittle x-coords."""
    if scope_selector:
        clicked = page.evaluate(
            """({sel, lbl}) => {
                const root = document.querySelector(sel);
                if (!root) return false;
                for (const el of root.querySelectorAll('button, [role="tab"]')) {
                    const r = el.getBoundingClientRect();
                    if ((el.innerText || '').trim() === lbl && r.width > 20 && r.height > 10) {
                        el.click();
                        return true;
                    }
                }
                return false;
            }""",
            {"sel": scope_selector, "lbl": label},
        )
        if clicked:
            return True

    coords = page.evaluate(
        """(lbl) => {
            for (const el of document.querySelectorAll('button, [role="tab"]')) {
                const r = el.getBoundingClientRect();
                if ((el.innerText || '').trim() === lbl && r.width >= 40 && r.y >= 40 && r.y <= 260) {
                    return {x: r.x + r.width / 2, y: r.y + r.height / 2};
                }
            }
            return null;
        }""",
        label,
    )
    if not coords:
        return False
    page.mouse.click(coords["x"], coords["y"])
    return True


def _ensure_dropdown_mode(page: Any, btn_selector: str, wanted: str) -> None:
    """Ensure a TradingView bracket/quantity dropdown is set to the requested mode (e.g., Price, Shares)."""
    dd = page.locator(btn_selector).first
    if not dd.count():
        return
    if wanted.lower() in (dd.inner_text() or "").lower():
        return
    dd.click()
    page.wait_for_timeout(500)
    opt = page.locator("#overlap-manager-root").get_by_text(wanted, exact=True).first
    if not (opt.count() and opt.is_visible()):
        opt = page.locator("#overlap-manager-root").get_by_text(wanted, exact=False).first
    if opt.count() and opt.is_visible():
        opt.click()
        page.wait_for_timeout(400)
    else:
        page.keyboard.press("Escape")
        page.wait_for_timeout(200)


def _configure_bracket_leg(
    page: Any,
    checkbox_qa: str,
    dropdown_qa: str,
    input_qa: str,
    price_val: float,
) -> tuple[bool, str]:
    """Enable one exit bracket toggle (TP or SL), set Price mode, and fill formatted target price."""
    chk = page.locator(f'[data-qa-id="{checkbox_qa}"]').first
    chk.wait_for(timeout=6000)
    if not chk.is_checked():
        chk.click(force=True)
        page.wait_for_timeout(450)
    if not chk.is_checked():
        return False, f"Gagal aktifkan toggle {checkbox_qa}."

    _ensure_dropdown_mode(page, f'[data-qa-id="{dropdown_qa}"]', "Price")
    price_str = format_bursa_order_price(price_val)
    box = page.locator(f'[data-qa-id*="{input_qa}"]').first
    box.wait_for(timeout=5000)
    box.click()
    box.fill(price_str)
    page.wait_for_timeout(300)
    if not box.input_value():
        return False, f"Medan harga {input_qa} kosong selepas diisi."
    return True, price_str


def ensure_paper_account_ui(page: Any, account_name: str) -> tuple[bool, str]:
    """Connect TradingView Paper Trading panel, expand it, and select target sub-account."""
    try:
        mgr_btn = page.locator('[aria-label*="account manager" i]:visible').first
        if not mgr_btn.count():
            trade_hdr = page.locator('button:has-text("Trade"):visible').first
            if not trade_hdr.count():
                return False, "Butang Trade TradingView tidak dijumpai."
            trade_hdr.click()
            for _ in range(25):
                page.wait_for_timeout(500)
                conn = page.locator('#overlap-manager-root button:has-text("Connect"):visible').first
                if conn.count():
                    conn.click()
                if page.locator('[aria-label*="account manager" i]:visible').count():
                    break

        if not page.locator('[data-qa-id="account-selector"]:visible').count():
            open_panel = page.locator('[data-name="toggle-visibility-button"][aria-label="Open panel"]:visible').first
            if open_panel.count():
                open_panel.click()

        acct_sel = page.locator('[data-qa-id="account-selector"]:visible').first
        acct_sel.wait_for(timeout=25000)
        if account_name not in (acct_sel.inner_text() or ""):
            acct_sel.click()
            page.wait_for_timeout(900)
            opt = page.locator("#overlap-manager-root").get_by_text(account_name, exact=False).first
            if not (opt.count() and opt.is_visible()):
                page.keyboard.press("Escape")
                return False, f"Akaun Paper Trading '{account_name}' tidak ditemui dalam senarai."
            opt.click()
            page.wait_for_timeout(1800)

        if account_name not in (acct_sel.inner_text() or ""):
            return False, f"Gagal mengaktifkan akaun '{account_name}'."
        return True, f"Akaun aktif: {account_name}"
    except Exception as exc:
        return False, f"Ralat sambung Paper Trading UI: {exc}"


def submit_market_bracket_buy_ui(
    page: Any,
    account_name: str,
    units: int,
    sl_price: float,
    tp_price: float,
    submit: bool = True,
) -> tuple[bool, str]:
    """Open Order ticket, enforce Market Buy + Shares + TP/SL Price brackets, verify, and submit."""
    if int(units) < 100 or int(units) % 100 != 0:
        return False, f"Bilangan unit Bursa tidak sah: {units}"
    if tp_price <= sl_price or sl_price <= 0:
        return False, f"Paras TP ({tp_price}) / SL ({sl_price}) tidak sah."

    try:
        panel_loc = page.locator('[data-name="place-and-modify-button"]:visible, [data-qa-id="buy-market-dom"]:visible')
        if not panel_loc.count():
            tb = page.locator('[data-qa-id="trade-button"]:visible').first
            tb.wait_for(timeout=10000)
            tb.click()
            panel_loc.first.wait_for(timeout=10000)

        if not page.locator('[data-name="side-control-buy"]:visible').count():
            if not _click_exact_tab(page, "Order"):
                return False, "Tab 'Order' pada panel TradingView tidak dijumpai."
            page.locator('[data-name="side-control-buy"]:visible').first.wait_for(timeout=10000)

        page.locator('[data-name="side-control-buy"]:visible').first.click()
        page.wait_for_timeout(400)
        if not _click_exact_tab(page, "Market", scope_selector='[data-name="order-panel"]'):
            return False, "Tab 'Market' tidak dijumpai."
        page.wait_for_timeout(500)

        _ensure_dropdown_mode(page, '[data-qa-id="quantity-dropdown-types"]', "Shares")
        qty_box = page.locator('[data-qa-id*="units-quantity-field-input"]').first
        qty_box.wait_for(timeout=5000)
        qty_box.click()
        qty_box.fill(str(int(units)))
        page.wait_for_timeout(300)

        tp_ok, tp_info = _configure_bracket_leg(
            page,
            "order-ticket-take-profit-checkbox-bracket",
            "order-ticket-take-profit-dropdown-button",
            "order-ticket-take-profit-input",
            tp_price,
        )
        if not tp_ok:
            return False, tp_info

        sl_ok, sl_info = _configure_bracket_leg(
            page,
            "order-ticket-stop-loss-checkbox-bracket",
            "order-ticket-stop-loss-dropdown-button",
            "order-ticket-stop-loss-input",
            sl_price,
        )
        if not sl_ok:
            return False, sl_info

        # Defense-in-depth verification before clicking Place Order
        acct_pill = page.locator('[data-qa-id="account-selector"]:visible').first
        if acct_pill.count() and account_name not in (acct_pill.inner_text() or ""):
            return False, f"Sekatan keselamatan: akaun semasa bukan '{account_name}'."

        submit_btn = page.locator('[data-name="place-and-modify-button"]').first
        submit_btn.wait_for(timeout=5000)
        btn_txt = (submit_btn.inner_text() or "").replace("\n", " ").strip()
        if submit_btn.is_disabled() or "BUY" not in btn_txt.upper() or "MARKET" not in btn_txt.upper():
            return False, f"Butang hantar pesanan tidak sah/terkunci: {btn_txt!r}"

        if submit:
            submit_btn.click()
            page.wait_for_timeout(2000)
            return True, f"Pesanan Buy {units} unit @ Market (TP RM{tp_info}, SL RM{sl_info}) dihantar ({account_name})."
        return True, f"Semakan DRY tiket lulus: {btn_txt} | TP RM{tp_info} | SL RM{sl_info}"
    except Exception as exc:
        return False, f"Gagal mengisi tiket pesanan TradingView: {exc}"
