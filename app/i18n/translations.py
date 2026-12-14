import json
from pathlib import Path
from typing import Any, Dict

SUPPORTED_LANGS = ("ru", "en", "kz")
DEFAULT_LANG = "ru"

_I18N_DIR = Path(__file__).resolve().parent


class FallbackDict(dict):
    """Dict with attribute access and automatic fallback to RU for missing keys."""

    def __init__(self, data: Dict[str, Any], fallback: Dict[str, Any]):
        super().__init__(data)
        self._fallback = fallback

    def __getitem__(self, key: str) -> Any:
        if key in self:
            return super().__getitem__(key)
        return self._fallback.get(key, key)

    def __getattr__(self, key: str) -> Any:
        if key.startswith("_"):
            raise AttributeError(key)
        return self[key]

    def get(self, key: str, default: Any = None) -> Any:
        if key in self:
            return super().__getitem__(key)
        if key in self._fallback:
            return self._fallback[key]
        return default


def _load_catalogs() -> Dict[str, Dict[str, Any]]:
    catalogs: Dict[str, Dict[str, Any]] = {}
    for code in SUPPORTED_LANGS:
        fp = _I18N_DIR / f"{code}.json"
        catalogs[code] = json.loads(fp.read_text(encoding="utf-8"))
    return catalogs


# Loaded once into memory at application startup (O(1) lookups, zero disk I/O per request)
_RAW_CATALOGS: Dict[str, Dict[str, Any]] = _load_catalogs()
TRANSLATIONS: Dict[str, FallbackDict] = {
    code: FallbackDict(data, _RAW_CATALOGS[DEFAULT_LANG])
    for code, data in _RAW_CATALOGS.items()
}


def normalize_lang(lang: str | None) -> str:
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def get_translator(lang: str | None) -> tuple[str, FallbackDict]:
    code = normalize_lang(lang)
    return code, TRANSLATIONS[code]


def tr(lang: str | None, key: str, **kwargs: Any) -> str:
    """Resolve dot-separated or flat translation key with automatic RU fallback and formatting."""
    code = normalize_lang(lang)
    parts = key.split(".")

    def _lookup(catalog: Dict[str, Any]) -> Any:
        cur: Any = catalog
        for p in parts:
            if isinstance(cur, dict) and p in cur:
                cur = cur[p]
            else:
                return None
        return cur

    val = _lookup(_RAW_CATALOGS[code])
    if val is None:
        val = _lookup(_RAW_CATALOGS[DEFAULT_LANG])
    if not isinstance(val, str):
        return key
    return val.format(**kwargs) if kwargs else val


def get_js_i18n(lang: str | None) -> Dict[str, str]:
    code = normalize_lang(lang)
    base = dict(_RAW_CATALOGS[DEFAULT_LANG].get("js", {}))
    base.update(_RAW_CATALOGS[code].get("js", {}))
    return base


def localize_field(obj: Any, field: str, lang: str | None) -> str:
    """Return localized field from obj.translations[lang][field], falling back to base RU column."""
    if obj is None:
        return ""
    code = normalize_lang(lang)
    if code != DEFAULT_LANG:
        tr_map = getattr(obj, "translations", None)
        if isinstance(tr_map, dict):
            val = tr_map.get(code, {}).get(field)
            if isinstance(val, str) and val.strip():
                return val
    return getattr(obj, field, "") or ""


def localize_amenity(name: str, lang: str | None) -> str:
    code = normalize_lang(lang)
    clean = name.strip()
    return _RAW_CATALOGS[code].get("amenities", {}).get(clean, clean)


def localize_status(status_code: str, lang: str | None) -> str:
    code = normalize_lang(lang)
    return _RAW_CATALOGS[code].get("statuses", {}).get(status_code, status_code)


def pluralize_reviews(count: int, lang: str | None = "ru") -> str:
    code = normalize_lang(lang)
    if code == "en":
        word = "review" if abs(count) == 1 else "reviews"
        return f"{count} {word}"
    if code == "kz":
        return f"{count} пікір"
    n = abs(count) % 100
    n1 = n % 10
    if 11 <= n <= 19:
        word = "отзывов"
    elif n1 == 1:
        word = "отзыв"
    elif 2 <= n1 <= 4:
        word = "отзыва"
    else:
        word = "отзывов"
    return f"{count} {word}"


def pluralize_nights(count: int, lang: str | None = "ru") -> str:
    code = normalize_lang(lang)
    if code == "en":
        word = "night" if abs(count) == 1 else "nights"
        return f"{count} {word}"
    if code == "kz":
        return f"{count} түн"
    return f"{count} ноч."
