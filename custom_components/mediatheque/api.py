"""HTTP API for the Kodi add-on « Médiathèque » (plugin.video.mediatheque).

Authentication: either the key of a paired box (header ``X-Mediatheque-Key``,
see kodiboxes.py) or a Home Assistant access token (``Authorization: Bearer``).

    GET  /api/mediatheque/kodi/info
    GET  /api/mediatheque/kodi/items?category=&categories=a|b&section=&kind=&genre=
                                     &collection=&person=&q=&field=&unseen=&watchlist=
                                     &runtime_min=&runtime_max=&year_min=&year_max=
                                     &rating_min=&exclude=a|b&sort=&desc=&offset=&limit=&seed=
    GET  /api/mediatheque/kodi/continue?limit=&categories=
    GET  /api/mediatheque/kodi/item/<id>        (+ watchlists, trailer)
    GET  /api/mediatheque/kodi/next?path=        episode playing → next one
    GET  /api/mediatheque/kodi/people?q=&role=&min=&limit=&categories=
    GET  /api/mediatheque/kodi/collections?q=&categories=
    GET  /api/mediatheque/kodi/genres?category=&q=&categories=
    GET  /api/mediatheque/kodi/watchlist
    POST /api/mediatheque/kodi/watchlist   {"item_id", "add", "user_id"?}
    POST /api/mediatheque/kodi/library_changed     (box key) → its watched status is read again

Pairing (no authentication: the request must be approved in the options):

    POST /api/mediatheque/kodi/pair             {"name"} → code, pair_id, secret
    GET  /api/mediatheque/kodi/pair/<pair_id>?secret=   → pending | approved (key) | expired
"""

from __future__ import annotations

from http import HTTPStatus
import logging
from typing import Any

from aiohttp import web

from homeassistant.components import persistent_notification
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from . import kodiapi
from .kodisync import player_for_address
from .const import NAME, VERSION
from .i18n import L

_LOGGER = logging.getLogger(__name__)

API_URL = "/api/mediatheque/kodi"
KEY_HEADER = "X-Mediatheque-Key"


def _get_library(hass: HomeAssistant) -> Any:
    from .core import get_library  # noqa: PLC0415 - avoids an import cycle

    return get_library(hass)


def _int(value: str | None, default: int, low: int = 0, high: int = 100000) -> int:
    try:
        return max(low, min(high, int(value))) if value not in (None, "") else default
    except ValueError:
        return default


def _opt_int(value: str | None) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


def _opt_float(value: str | None) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except ValueError:
        return None


def _bool(value: str | None) -> bool | None:
    if value is None or value == "":
        return None
    return value.lower() in ("1", "true", "yes", "on")


def _list(value: str | None) -> list[str] | None:
    """Category ids separated by « | » (names may contain commas)."""
    items = [v.strip() for v in (value or "").split("|") if v.strip()]
    return items or None


def pair_notification_id(code: str) -> str:
    return f"mediatheque_kodi_pair_{code}"


class _Caller:
    """Who is calling: a Home Assistant user or a paired box."""

    def __init__(self, user_id: str | None, box: dict | None) -> None:
        self.user_id = user_id
        self.box = box


class _Base(HomeAssistantView):
    requires_auth = False  # checked in _caller(): box key or Home Assistant token

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def _library(self) -> Any:
        return _get_library(self.hass)

    def _not_configured(self) -> web.Response:
        return self.json_message(
            L("Médiathèque non configurée", "Library not configured"), HTTPStatus.SERVICE_UNAVAILABLE
        )

    async def _caller(self, request: web.Request, library: Any) -> _Caller | None:
        user = request.get("hass_user")  # set by Home Assistant only for a valid access token
        if user is not None:
            return _Caller(user.id, None)
        box = library.boxes.authenticate(request.headers.get(KEY_HEADER))
        if box is None:
            return None
        user_id = box.get("user_id")
        if not user_id or await self.hass.auth.async_get_user(user_id) is None:
            owner = await self.hass.auth.async_get_owner()
            user_id = owner.id if owner else None
        return _Caller(user_id, box)

    def _unauthorized(self) -> web.Response:
        # 401 also feeds Home Assistant's login-attempt protection (ip_ban)
        return self.json_message(L("Accès refusé", "Unauthorized"), HTTPStatus.UNAUTHORIZED)

    async def _users(self, library: Any, caller: _Caller) -> list[dict]:
        return await library.watchlists.async_users(include=caller.user_id)


class MediathequeKodiView(_Base):
    """Catalogue endpoints (one view, dispatched on the last path segment)."""

    url = API_URL + "/{endpoint}"
    name = "api:mediatheque:kodi"

    async def get(self, request: web.Request, endpoint: str) -> web.Response:
        library = self._library()
        if library is None:
            return self._not_configured()
        caller = await self._caller(request, library)
        if caller is None:
            return self._unauthorized()
        q = request.query
        cats = _list(q.get("categories"))
        if endpoint == "info":
            users = await self._users(library, caller)
            me = next((u for u in users if u["id"] == caller.user_id), {"id": caller.user_id, "name": "?"})
            return self.json(
                {
                    **kodiapi.info(library),
                    "title": NAME,
                    "version": VERSION,
                    "user": me,
                    "users": users,
                    "box": {"id": caller.box["id"], "name": caller.box["name"]} if caller.box else None,
                    "last_scan": library.last_scan.isoformat() if library.last_scan else None,
                    "status_updated": library.kodi.updated,
                }
            )
        if endpoint == "items":
            ids = None
            sort = q.get("sort") or "title"
            if wl := q.get("watchlist"):
                users = await self._users(library, caller)
                user_id = caller.user_id if wl == "me" else wl
                if user_id not in {u["id"] for u in users}:
                    return self.json_message("Utilisateur inconnu", HTTPStatus.NOT_FOUND)
                ids = library.watchlists.ids(user_id)
                if "sort" not in q:
                    sort = "list"
            if sort not in kodiapi.SORTS:
                sort = "title"
            field = q.get("field") or "all"
            if field not in kodiapi.SEARCH_FIELDS:
                field = "all"
            seed = q.get("seed")
            result = kodiapi.query(
                library,
                category=q.get("category") or None,
                section=q.get("section") or None,
                kind=q.get("kind") or None,
                genre=q.get("genre") or None,
                collection=q.get("collection") or None,
                person=q.get("person") or None,
                q=q.get("q") or None,
                field=field,
                unseen=bool(_bool(q.get("unseen"))),
                ids=ids,
                categories=cats,
                runtime_min=_opt_int(q.get("runtime_min")),
                runtime_max=_opt_int(q.get("runtime_max")),
                year_min=_opt_int(q.get("year_min")),
                year_max=_opt_int(q.get("year_max")),
                rating_min=_opt_float(q.get("rating_min")),
                exclude=_list(q.get("exclude")),
                sort=sort,
                descending=_bool(q.get("desc")),
                offset=_int(q.get("offset"), 0),
                limit=_int(q.get("limit"), 100, 1, kodiapi.MAX_LIMIT),
                seed=_int(seed, 0) if seed else None,
            )
            result["revision"] = library.revision
            return self.json(result)
        if endpoint == "continue":
            return self.json(
                {"items": kodiapi.continue_watching(library, _int(q.get("limit"), 50, 1, 500), cats)}
            )
        if endpoint == "next":
            found = kodiapi.next_episode(library, q.get("path") or "")
            if found is None:
                return self.json_message(L("Épisode introuvable", "Episode not found"), HTTPStatus.NOT_FOUND)
            return self.json(found)
        if endpoint == "people":
            role = q.get("role") or "person"
            if role not in ("person", "actor", "director"):
                role = "person"
            return self.json(
                {
                    "people": kodiapi.people(
                        library,
                        q.get("q") or None,
                        role,
                        _int(q.get("min"), 1, 1, 1000),
                        _int(q.get("limit"), 200, 1, 2000),
                        cats,
                    )
                }
            )
        if endpoint == "collections":
            return self.json({"collections": kodiapi.collections(library, q.get("q") or None, cats)})
        if endpoint == "genres":
            return self.json(
                {"genres": kodiapi.genres(library, q.get("category") or None, q.get("q") or None, cats)}
            )
        if endpoint == "watchlist":
            users = await self._users(library, caller)
            return self.json(
                {
                    "current": caller.user_id,
                    "users": [{**u, "count": len(library.watchlists.ids(u["id"]))} for u in users],
                }
            )
        return self.json_message("Not found", HTTPStatus.NOT_FOUND)

    async def post(self, request: web.Request, endpoint: str) -> web.Response:
        library = self._library()
        if library is None:
            return self._not_configured()
        if endpoint == "pair":
            return await self._pair_start(request, library)
        caller = await self._caller(request, library)
        if caller is None:
            return self._unauthorized()
        if endpoint == "library_changed":
            # A box reports a change in its own Kodi library (e.g. a film marked
            # as watched without playing it): read that box again soon.
            player = await player_for_address(self.hass, library.players, request.remote)
            _LOGGER.debug(
                "library_changed from %s (%s): %s",
                caller.box["name"] if caller.box else "a user", request.remote, player,
            )
            library.kodi.async_library_changed(player)
            return self.json({"player": player})
        if endpoint != "watchlist":
            return self.json_message("Not found", HTTPStatus.NOT_FOUND)
        try:
            data = await request.json()
            item_id = str(data["item_id"])
            add = bool(data["add"])
        except (ValueError, KeyError, TypeError):
            return self.json_message("item_id et add sont requis", HTTPStatus.BAD_REQUEST)
        users = await self._users(library, caller)
        user_id = data.get("user_id") or caller.user_id
        if user_id not in {u["id"] for u in users}:
            return self.json_message("Utilisateur inconnu", HTTPStatus.NOT_FOUND)
        if add and item_id not in library.nodes:
            return self.json_message(L("Élément introuvable", "Item not found"), HTTPStatus.NOT_FOUND)
        library.watchlists.set(user_id, item_id, add)
        return self.json({"user_id": user_id, "ids": library.watchlists.ids(user_id)})

    async def _pair_start(self, request: web.Request, library: Any) -> web.Response:
        try:
            data = await request.json()
        except ValueError:
            data = {}
        name = str((data or {}).get("name") or "Kodi")
        address = request.remote
        # a new request from the same box replaces its previous one (and its notification)
        for old_code in library.boxes.drop_pending(address):
            persistent_notification.async_dismiss(self.hass, pair_notification_id(old_code))
        result = library.boxes.start_pair(name, address)
        box_name = library.boxes.pending[result["pair_id"]]["name"]
        persistent_notification.async_create(
            self.hass,
            L(
                f"La box Kodi **{box_name}** ({address}) "
                f"demande l'accès à la Médiathèque.\n\nCode affiché sur la box : **{result['code']}**\n\n"
                "Pour l'autoriser : Paramètres → Appareils et services → Médiathèque → Configurer → "
                "« Associer une box Kodi », puis saisissez ce code (valable 10 minutes).",
                f"The Kodi box **{box_name}** ({address}) "
                f"asks for access to the library.\n\nCode shown on the box: **{result['code']}**\n\n"
                "To allow it: Settings → Devices & services → Médiathèque → Configure → "
                "“Pair a Kodi box”, then enter this code (valid for 10 minutes).",
            ),
            title=L("Médiathèque : nouvelle box Kodi", "Médiathèque: new Kodi box"),
            notification_id=pair_notification_id(result["code"]),
        )
        return self.json(result)


class MediathequeKodiItemView(_Base):
    """One film / series (with seasons and episodes) / album (with tracks)."""

    url = API_URL + "/item/{item_id}"
    name = "api:mediatheque:kodi:item"

    async def get(self, request: web.Request, item_id: str) -> web.Response:
        library = self._library()
        if library is None:
            return self._not_configured()
        caller = await self._caller(request, library)
        if caller is None:
            return self._unauthorized()
        result = kodiapi.details(library, item_id)
        if result is None:
            return self.json_message(L("Élément introuvable", "Item not found"), HTTPStatus.NOT_FOUND)
        users = await self._users(library, caller)
        result["watchlists"] = [u["id"] for u in users if item_id in library.watchlists.ids(u["id"])]
        node = library.nodes[item_id]
        if node["kind"] == "movie":
            trailer = await self.hass.async_add_executor_job(kodiapi.find_trailer, library.root, node)
            if trailer:
                result["trailer"] = trailer
        return self.json(result)


class MediathequeKodiPairView(_Base):
    """A box waiting for its pairing request to be approved."""

    url = API_URL + "/pair/{pair_id}"
    name = "api:mediatheque:kodi:pair"

    async def get(self, request: web.Request, pair_id: str) -> web.Response:
        library = self._library()
        if library is None:
            return self._not_configured()
        status = library.boxes.pair_status(pair_id, request.query.get("secret", ""))
        return self.json(status)


def async_register(hass: HomeAssistant) -> None:
    hass.http.register_view(MediathequeKodiView(hass))
    hass.http.register_view(MediathequeKodiItemView(hass))
    hass.http.register_view(MediathequeKodiPairView(hass))
