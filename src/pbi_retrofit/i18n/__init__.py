"""Messages in English and Brazilian Portuguese. Choose with --lang or the LANG variable."""
from __future__ import annotations

import json
import os
from importlib import resources

_cache: dict[str, dict] = {}


def detect(explicit: str | None = None) -> str:
    lang = (explicit or os.environ.get("PBI_RETROFIT_LANG") or os.environ.get("LANG") or "en").lower()
    return "pt" if lang.startswith("pt") else "en"


def t(lang: str, key: str, **kw) -> str:
    if lang not in _cache:
        name = "pt_BR.json" if lang == "pt" else "en.json"
        _cache[lang] = json.loads(resources.files(__package__).joinpath(name).read_text(encoding="utf-8"))
    msg = _cache[lang].get(key) or key
    return msg.format(**kw) if kw else msg
