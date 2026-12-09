"""TTS text cleaner, destructive command guard, and thread-safe Python runner."""

import re
import subprocess
import sys

from config import FORBIDDEN_INDONESIAN_REPLACEMENTS
from persistent_memory import sanitize_memory_text

DESTRUCTIVE_HINTS = re.compile(
    r"\b(padam|hapus|buang|delete|remove-item|del\b|rmdir|format|taskkill|"
    r"kill\s+process|shutdown|restart|reg\s+add|reg\s+delete|registry|"
    r"tutup\s+(?:semua|chrome|antigravity|vscode))\b",
    re.IGNORECASE,
)
ROLLBACK_HINTS = re.compile(r"\b(?:rollback|undo\s+perubahan|pulih\s+checkpoint)\b", re.IGNORECASE)
CONFIRM_YES = re.compile(r"^(ya|yes|betul|pasti|teruskan|ok|okay|sah|proceed|t|sambung)$", re.IGNORECASE)
CONFIRM_NO = re.compile(r"^(tak|tidak|batal|batalkan|jangan|cancel|stop|no)$", re.IGNORECASE)


def clean_text_for_tts(text: str) -> str:
    """Strip Markdown symbols and code blocks, enforcing Bahasa Melayu Malaysia."""
    if not text:
        return ""
    cleaned = re.sub(r"```[\s\S]*?```", " Kod telah selesai diproses. ", text)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"https?://\S+", " pautan web ", cleaned)
    cleaned = re.sub(r"[#*_~>|]+", " ", cleaned)
    cleaned = re.sub(r"^\s*[-+]\s+", "", cleaned, flags=re.MULTILINE)
    for indo_word, malay_word in FORBIDDEN_INDONESIAN_REPLACEMENTS.items():
        cleaned = re.compile(rf"\b{re.escape(indo_word)}\b", re.IGNORECASE).sub(malay_word, cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return sanitize_memory_text(cleaned)


class SafePythonLanguage:
    """Thread-safe subprocess Python runner avoiding crash-prone Jupyter ZMQ kernels."""

    name = "python"
    file_extension = "py"
    aliases = ["py", "python3"]

    def run(self, code: str):
        try:
            proc = subprocess.run(
                [sys.executable, "-u", "-c", code],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=45,
            )
            out = (proc.stdout or "") + (f"\n{proc.stderr}" if proc.stderr else "")
            yield {"type": "console", "format": "output", "content": out.strip() or f"(Kod keluar {proc.returncode})"}
        except subprocess.TimeoutExpired:
            yield {"type": "console", "format": "output", "content": "Ralat: Pelaksanaan Python melebihi had 45 saat."}
        except Exception as exc:
            yield {"type": "console", "format": "output", "content": f"Ralat subprocess Python: {exc}"}

    def stop(self) -> None:
        pass

    def terminate(self) -> None:
        pass


def normalize_deepseek_model(model: str) -> str:
    """Use OpenAI-compatible LiteLLM route for V4 DeepSeek models so extra_body passes through."""
    raw = (model or "").strip()
    low = raw.lower()
    if low.startswith("deepseek/") and ("flash" in low or "v4" in low):
        return f"openai/{raw.split('/', 1)[1]}"
    if low in {"deepseek-flash", "deepseek-v4-pro"}:
        return f"openai/{raw}"
    return raw


def configure_deepseek_llm(llm, settings) -> None:
    """Apply DeepSeek credentials and disable default Thinking Mode to avoid 400 tool errors."""
    model_str = normalize_deepseek_model(settings.deepseek_model)
    llm.model = model_str
    llm.api_base = settings.deepseek_api_base
    llm.api_key = settings.deepseek_api_key
    llm.supports_functions = "reasoner" not in settings.deepseek_model.lower()
    if "flash" in model_str.lower() or "v4" in model_str.lower():
        if getattr(llm, "context_window", None) is None:
            llm.context_window = 1000000
        if getattr(llm, "max_tokens", None) is None:
            llm.max_tokens = 8192
    orig = getattr(llm, "completions", None)
    if callable(orig) and not getattr(orig, "_ds_non_thinking_wrapped", False):
        def _wrapped_completions(**params):
            m = str(params.get("model", "")).lower()
            if "deepseek-flash" in m or "deepseek-v4" in m:
                extra = dict(params.get("extra_body") or {})
                extra.setdefault("thinking", {"type": "disabled"})
                params["extra_body"] = extra
            return orig(**params)
        _wrapped_completions._ds_non_thinking_wrapped = True
        llm.completions = _wrapped_completions
