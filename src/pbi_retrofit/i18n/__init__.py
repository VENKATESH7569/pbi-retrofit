"""Messages in English and Brazilian Portuguese. Choose with --lang, PBI_RETROFIT_LANG or LANG; without them,
the language of the system (Windows does not set LANG)."""
from __future__ import annotations

import json
import locale
import os
from importlib import resources

_cache: dict[str, dict] = {}


def _system_language() -> str:
    try:
        return locale.getlocale()[0] or ""   # "pt_BR" on macOS/Linux, "Portuguese_Brazil" on Windows
    except ValueError:
        return ""


def detect(explicit: str | None = None) -> str:
    lang = (explicit or os.environ.get("PBI_RETROFIT_LANG") or os.environ.get("LANG")
            or _system_language() or "en").lower()
    return "pt" if lang.startswith(("pt", "portuguese")) else "en"


def t(lang: str, key: str, **kw) -> str:
    if lang not in _cache:
        name = "pt_BR.json" if lang == "pt" else "en.json"
        _cache[lang] = json.loads(resources.files(__package__).joinpath(name).read_text(encoding="utf-8"))
    msg = _cache[lang].get(key) or key
    return msg.format(**kw) if kw else msg
