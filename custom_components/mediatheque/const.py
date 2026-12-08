"""Constants for the Médiathèque integration."""

from datetime import timedelta

DOMAIN = "mediatheque"
NAME = "Médiathèque"
VERSION = "1.11.3"

CONF_PATH = "path"
CONF_EXCLUDED = "excluded"
CONF_SIDEBAR = "sidebar"
CONF_CATEGORIES = "categories"
CONF_NETWORK_PATH = "network_path"
CONF_PLAYERS = "players"
CONF_DEFAULT_PLAYER = "default_player"
CONF_WATCH_USERS = "watch_users"
CONF_CATEGORY_ORDER = "category_order"
CONF_BACKUP_INDEX = "backup_index"
# Shown next to each item (e.g. \\NAS\media or M:). Empty = not shown.
DEFAULT_NETWORK_PATH = ""

# Categories shown as filters. Items get the category of their top-level folder
# when one is set (option "Category · <folder>"), otherwise the one matching
# their type. Category names are free text; see i18n.kind_category().
DEFAULT_CATEGORIES: dict[str, str] = {}
DEFAULT_EXCLUDED: list[str] = []

MEDIA_ROOT = "/media"

# Quick change detection (stats known folders only).
CHECK_INTERVAL = timedelta(minutes=10)
# Complete pass that also catches NFO files edited in place.
SCAN_INTERVAL = timedelta(hours=24)
STORAGE_VERSION = 1

URL_BASE = "/mediatheque_static"
IMAGE_URL = "/api/mediatheque/img"
PANEL_URL_PATH = "mediatheque"
PANEL_ELEMENT = "mediatheque-panel"

SIGNAL_UPDATED = f"{DOMAIN}_updated"
EVENT_NEW_MEDIA = f"{DOMAIN}_new_media"
MAX_EVENTS = 25

THUMB_WIDTHS = (160, 320, 480, 780, 1280)
