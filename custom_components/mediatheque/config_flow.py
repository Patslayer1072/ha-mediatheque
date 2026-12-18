"""Config flow for Médiathèque NAS."""

from __future__ import annotations

import os
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_BACKUP_INDEX,
    CONF_CATEGORIES,
    CONF_CATEGORY_ORDER,
    CONF_DEFAULT_PLAYER,
    CONF_EXCLUDED,
    CONF_NETWORK_PATH,
    CONF_PATH,
    CONF_PLAYERS,
    CONF_SIDEBAR,
    CONF_WATCH_USERS,
    DEFAULT_CATEGORIES,
    DEFAULT_EXCLUDED,
    DEFAULT_NETWORK_PATH,
    DOMAIN,
    MEDIA_ROOT,
    NAME,
)
from .i18n import AUTO_CATEGORY_NAMES, L, auto_category, kind_category, set_language

# Options form fields "Category · <top-level folder>" (one per folder).
CAT_PREFIXES = ("Catégorie · ", "Category · ")


def _cat_prefix() -> str:
    return L(CAT_PREFIXES[0], CAT_PREFIXES[1])


def _folder_of(key: str) -> str | None:
    for prefix in CAT_PREFIXES:
        if key.startswith(prefix):
            return key.removeprefix(prefix)
    return None


def _media_folders() -> list[str]:
    """Folders under /media (and one level below), for the picker."""
    found: list[str] = []
    try:
        for entry in sorted(os.scandir(MEDIA_ROOT), key=lambda e: e.name.lower()):
            if not entry.is_dir() or entry.name.startswith("."):
                continue
            found.append(entry.path)
            try:
                for sub in sorted(os.scandir(entry.path), key=lambda e: e.name.lower()):
                    if sub.is_dir() and not sub.name.startswith((".", "@", "#")):
                        found.append(sub.path)
            except OSError:
                continue
    except OSError:
        pass
    return found[:200]


def _folders(path: str, depth: int = 2) -> tuple[list[str], list[str]]:
    """Top-level folders, and top-level + second-level relative paths."""
    top: list[str] = []
    paths: list[str] = []
    try:
        entries = sorted(
            (e for e in os.scandir(path) if e.is_dir() and not e.name.startswith((".", "@", "#"))),
            key=lambda e: e.name.lower(),
        )
    except OSError:
        return top, paths
    for entry in entries:
        top.append(entry.name)
        paths.append(entry.name)
        if depth < 2:
            continue
        try:
            subs = [s.name for s in os.scandir(entry.path) if s.is_dir() and not s.name.startswith((".", "@", "#"))]
        except OSError:
            continue
        # Only offer sub folders of small containers (eg. Music/Zik), not of
        # sections holding thousands of films.
        if len(subs) <= 30:
            paths.extend(f"{entry.name}/{s}" for s in sorted(subs, key=str.lower))
    return top, paths


class MediathequeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the media folder."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        set_language(self.hass.config.language)
        errors: dict[str, str] = {}
        if user_input is not None:
            path = os.path.normpath(user_input[CONF_PATH].strip())
            if not await self.hass.async_add_executor_job(os.path.isdir, path):
                errors[CONF_PATH] = "not_found"
            else:
                await self.async_set_unique_id(path)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"{NAME} ({os.path.basename(path)})",
                    data={CONF_PATH: path},
                    options={
                        CONF_EXCLUDED: DEFAULT_EXCLUDED,
                        CONF_SIDEBAR: True,
                        CONF_CATEGORIES: DEFAULT_CATEGORIES,
                    },
                )

        folders = await self.hass.async_add_executor_job(_media_folders)
        default = next((f for f in folders if "nas" in f.lower()), folders[0] if folders else MEDIA_ROOT)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PATH, default=default): SelectSelector(
                        SelectSelectorConfig(
                            options=folders,
                            custom_value=True,
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return MediathequeOptionsFlow()


class MediathequeOptionsFlow(OptionsFlow):
    """Settings (folders, categories, players…) and the Kodi boxes."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        set_language(self.hass.config.language)
        return self.async_show_menu(step_id="init", menu_options=["settings", "kodi_pair", "kodi_boxes", "artwork_key"])

    def _library(self) -> Any:
        return getattr(self.config_entry, "runtime_data", None)

    async def _user_options(self) -> list[SelectOptionDict]:
        return [
            SelectOptionDict(value=u.id, label=u.name or u.id)
            for u in await self.hass.auth.async_get_users()
            if u.is_active and not u.system_generated
        ]

    async def async_step_kodi_pair(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Approve the code shown by a Kodi box (add-on « Médiathèque »)."""
        library = self._library()
        if library is None:
            return self.async_abort(reason="not_loaded")
        errors: dict[str, str] = {}
        if user_input is not None:
            code = "".join(ch for ch in str(user_input.get("code", "")) if ch.isdigit())
            box = library.boxes.approve(code, user_input.get("user") or None)
            if box is not None:
                from homeassistant.components import persistent_notification  # noqa: PLC0415

                from .api import pair_notification_id  # noqa: PLC0415

                persistent_notification.async_dismiss(self.hass, pair_notification_id(code))
                return self.async_abort(reason="kodi_paired", description_placeholders={"name": box["name"]})
            errors["code"] = "invalid_code"
        pending = library.boxes.pending_requests()
        waiting = (
            "\n".join(f"- **{r['code']}** : {r['name']} ({r['address'] or '?'})" for r in pending)
            if pending
            else "—"
        )
        users = await self._user_options()
        return self.async_show_form(
            step_id="kodi_pair",
            data_schema=vol.Schema(
                {
                    vol.Required("code"): TextSelector(),
                    vol.Optional("user"): SelectSelector(
                        SelectSelectorConfig(options=users, mode=SelectSelectorMode.DROPDOWN)
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"pending": waiting},
        )

    async def async_step_kodi_boxes(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Paired boxes; the ones ticked lose their access."""
        library = self._library()
        if library is None:
            return self.async_abort(reason="not_loaded")
        boxes = library.boxes.boxes
        if not boxes:
            return self.async_abort(reason="kodi_no_boxes")
        if user_input is not None:
            removed = library.boxes.remove(user_input.get("revoke", []))
            if removed:
                # the revoked boxes also knew the artwork key
                library.rotate_token()
            return self.async_abort(reason="kodi_removed", description_placeholders={"count": str(removed)})

        def label(box: dict) -> str:
            seen = (box.get("last_seen") or box.get("created") or "")[:16].replace("T", " ")
            return f"{box['name']} — {box.get('address') or '?'} — {seen}"

        options = [SelectOptionDict(value=b["id"], label=label(b)) for b in boxes.values()]
        return self.async_show_form(
            step_id="kodi_boxes",
            data_schema=vol.Schema(
                {
                    vol.Optional("revoke", default=[]): SelectSelector(
                        SelectSelectorConfig(options=options, multiple=True, mode=SelectSelectorMode.LIST)
                    )
                }
            ),
            description_placeholders={"count": str(len(boxes))},
        )

    async def async_step_artwork_key(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Replace the artwork key: all artwork URLs handed out so far stop working."""
        library = self._library()
        if library is None:
            return self.async_abort(reason="not_loaded")
        if user_input is not None:
            library.rotate_token()
            return self.async_abort(reason="artwork_key_rotated")
        return self.async_show_form(step_id="artwork_key", data_schema=vol.Schema({}))

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        options = self.config_entry.options
        if user_input is not None:
            categories = {
                folder: value.strip()
                for key, value in user_input.items()
                if (folder := _folder_of(key)) is not None
                and value
                and value.strip() not in AUTO_CATEGORY_NAMES
            }
            return self.async_create_entry(
                data={
                    CONF_EXCLUDED: user_input.get(CONF_EXCLUDED, []),
                    CONF_SIDEBAR: user_input.get(CONF_SIDEBAR, True),
                    CONF_NETWORK_PATH: (user_input.get(CONF_NETWORK_PATH) or "").strip().rstrip("\\/"),
                    CONF_CATEGORIES: categories,
                    CONF_PLAYERS: user_input.get(CONF_PLAYERS, []),
                    CONF_DEFAULT_PLAYER: user_input.get(CONF_DEFAULT_PLAYER),
                    CONF_WATCH_USERS: user_input.get(CONF_WATCH_USERS, []),
                    CONF_CATEGORY_ORDER: (user_input.get(CONF_CATEGORY_ORDER) or "").strip(),
                    CONF_BACKUP_INDEX: user_input.get(CONF_BACKUP_INDEX, False),
                }
            )

        top, paths = await self.hass.async_add_executor_job(
            _folders, self.config_entry.data[CONF_PATH]
        )
        users = [
            SelectOptionDict(value=u.id, label=u.name or u.id)
            for u in await self.hass.auth.async_get_users()
            if u.is_active and not u.system_generated
        ]
        excluded = options.get(CONF_EXCLUDED, DEFAULT_EXCLUDED)
        categories = options.get(CONF_CATEGORIES, DEFAULT_CATEGORIES)
        cat_choices = [auto_category(), *(kind_category(k) for k in ("movie", "show", "album"))]
        cat_choices += sorted(set(categories.values()) - set(cat_choices), key=str.lower)

        schema: dict[Any, Any] = {
            vol.Optional(CONF_EXCLUDED, default=excluded): SelectSelector(
                SelectSelectorConfig(
                    options=sorted(set(paths) | set(excluded), key=str.lower),
                    multiple=True,
                    custom_value=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_SIDEBAR, default=options.get(CONF_SIDEBAR, True)): BooleanSelector(),
            vol.Optional(
                CONF_NETWORK_PATH, default=options.get(CONF_NETWORK_PATH, DEFAULT_NETWORK_PATH)
            ): TextSelector(),
            vol.Optional(CONF_PLAYERS, default=options.get(CONF_PLAYERS, [])): EntitySelector(
                EntitySelectorConfig(domain="media_player", integration="kodi", multiple=True)
            ),
            vol.Optional(
                CONF_DEFAULT_PLAYER,
                description={"suggested_value": options.get(CONF_DEFAULT_PLAYER)},
            ): EntitySelector(EntitySelectorConfig(domain="media_player", integration="kodi")),
            vol.Optional(CONF_WATCH_USERS, default=options.get(CONF_WATCH_USERS, [])): SelectSelector(
                SelectSelectorConfig(options=users, multiple=True, mode=SelectSelectorMode.LIST)
            ),
            vol.Optional(
                CONF_CATEGORY_ORDER,
                description={"suggested_value": options.get(CONF_CATEGORY_ORDER, "")},
            ): TextSelector(),
            vol.Optional(
                CONF_BACKUP_INDEX, default=options.get(CONF_BACKUP_INDEX, False)
            ): BooleanSelector(),
        }
        for folder in top:
            if folder in excluded:
                continue
            schema[
                vol.Optional(f"{_cat_prefix()}{folder}", default=categories.get(folder, auto_category()))
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=cat_choices, custom_value=True, mode=SelectSelectorMode.DROPDOWN
                )
            )
        return self.async_show_form(step_id="settings", data_schema=vol.Schema(schema))
