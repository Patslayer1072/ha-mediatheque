"""Messages shown to users, in French or English (Home Assistant's language)."""

from __future__ import annotations

_lang = "en"


def set_language(language: str | None) -> None:
    """Called at setup with ``hass.config.language``."""
    global _lang  # noqa: PLW0603
    _lang = "fr" if (language or "").lower().startswith("fr") else "en"


def is_french() -> bool:
    return _lang == "fr"


def L(fr: str, en: str) -> str:  # noqa: N802 - short on purpose
    """Pick the French or the English text."""
    return fr if _lang == "fr" else en


def season_title(number: int) -> str:
    if number == 0:
        return L("Spéciaux", "Specials")
    return L(f"Saison {number}", f"Season {number}")


def kind_category(kind: str) -> str:
    """Default category of an item, from its type."""
    return {
        "movie": L("Films", "Movies"),
        "show": L("Séries", "TV shows"),
        "album": L("Musique", "Music"),
    }[kind]


def auto_category() -> str:
    return L("Automatique", "Automatic")


AUTO_CATEGORY_NAMES = ("Automatique", "Automatic")
