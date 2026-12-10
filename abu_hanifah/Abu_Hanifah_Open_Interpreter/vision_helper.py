"""DeepSeek vision helper: describe an on-demand screen snapshot."""

from __future__ import annotations

import json
import time

import requests

VISION_TIMEOUT = 90

DEFAULT_QUESTION = (
    "Tuan minta semakan skrin. Terangkan secara ringkas dan tepat apa yang kelihatan: "
    "aplikasi atau tetingkap utama, teks penting, dan sebarang ralat atau elemen luar biasa. "
    "Jawab dalam Bahasa Melayu Malaysia, maksimum 5 ayat, tanpa Markdown."
)

SYSTEM_PROMPT = (
    "Anda Abu Hanifah, pembantu desktop Tuan. Anda sedang melihat tangkapan skrin. "
    "Jawab dalam Bahasa Melayu Malaysia yang ringkas dan tepat. "
    "Jangan reka elemen yang tiada dalam imej. Jika teks kabur, nyatakan tidak jelas."
)


def resolve_vision_model(settings) -> str:
    """Pick a vision-capable model name (config override, else main DeepSeek model)."""
    override = (getattr(settings, "vision_model", "") or "").strip()
    if override:
        return override.split("/")[-1]
    raw = (getattr(settings, "deepseek_model", "") or "deepseek-flash").strip()
    return (raw.split("/")[-1] or "deepseek-flash")


def _post(payload: dict, api_key: str, base_url: str, timeout: int = VISION_TIMEOUT):
    return requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=timeout,
    )


def _build_payload(
    model: str, prompt: str, b64_image: str, max_tokens: int, disable_thinking: bool,
    mime: str = "image/webp",
) -> dict:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64_image}"},
                    },
                ],
            },
        ],
        "max_tokens": max_tokens,
        "temperature": 0.3,
        "stream": False,
    }
    if disable_thinking:
        payload["thinking"] = {"type": "disabled"}
    return payload


def describe_screen(
    b64_image: str, question: str, settings, max_tokens: int = 700, mime: str = "image/webp"
) -> tuple[bool, str]:
    """Send the snapshot to DeepSeek vision. Returns (ok, reply_or_error)."""
    api_key = (getattr(settings, "deepseek_api_key", "") or "").strip()
    if not api_key:
        return False, "Kunci DeepSeek belum diisi dalam .env"
    if not b64_image:
        return False, "Imej skrin kosong"

    model = resolve_vision_model(settings)
    base_url = getattr(settings, "deepseek_api_base", "") or "https://api.deepseek.com"
    prompt = (question or "").strip() or DEFAULT_QUESTION

    attempts = [
        (max_tokens, True),    # pantas: thinking dimatikan
        (max_tokens * 3, True),  # beri ruang lebih jika respons terpotong
        (max_tokens * 3, False),  # model tak sokong 'thinking' -> cuba tanpa
    ]
    last_error = "tiada cubaan"

    for tokens, disable_thinking in attempts:
        payload = _build_payload(model, prompt, b64_image, tokens, disable_thinking, mime)
        try:
            resp = _post(payload, api_key, base_url)
        except requests.RequestException as exc:
            last_error = f"ralat rangkaian: {exc}"
            time.sleep(1.5)
            continue

        if resp.status_code == 401:
            return False, "Kunci DeepSeek tidak sah (401)"
        if resp.status_code == 429:
            return False, "Kadar had DeepSeek (429) — cuba sebentar lagi"
        if resp.status_code == 400:
            body = ""
            try:
                body = json.dumps(resp.json())[:200]
            except ValueError:
                body = (resp.text or "")[:200]
            if "thinking" in body.lower() and disable_thinking:
                last_error = "model tidak menyokong parameter thinking"
                continue
            return False, f"DeepSeek menolak permintaan imej: {body}"
        if resp.status_code >= 400:
            last_error = f"DeepSeek HTTP {resp.status_code}"
            continue

        try:
            message = resp.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError):
            last_error = "respons DeepSeek tidak dijangka"
            continue

        content = (message.get("content") or "").strip()
        if content:
            return True, content

        # Content kosong kerana reasoning habiskan token.
        last_error = "respons kosong (reasoning habiskan token)"

    return False, last_error
