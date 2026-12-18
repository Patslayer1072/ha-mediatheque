# -*- coding: utf-8 -*-
"""Client of the Médiathèque HTTP API in Home Assistant (/api/mediatheque/kodi/…).

A paired box sends its own key (X-Mediatheque-Key); the older long-lived
Home Assistant token (Authorization: Bearer) still works.
"""
import json
import socket
import urllib.error
import urllib.parse
import urllib.request

API = "/api/mediatheque/kodi"
KEY_HEADER = "X-Mediatheque-Key"


class HAError(Exception):
    """Message shown to the user."""

    def __init__(self, message, status=None):
        Exception.__init__(self, message)
        self.status = status


def normalize_url(url):
    url = (url or "").strip().rstrip("/")
    if url and "://" not in url:
        url = "http://" + url
    if url.startswith("http://") and url.count(":") == 1 and "/" not in url[7:]:
        url += ":8123"  # plain address without port: Home Assistant's default one
    return url


class HA(object):
    def __init__(self, url, token="", timeout=20, key=""):
        self.base = normalize_url(url)
        self.token = (token or "").strip()
        self.key = (key or "").strip()
        self.timeout = timeout

    @property
    def configured(self):
        return bool(self.base and (self.key or self.token))

    def image(self, rel):
        """Absolute URL of an artwork returned by the API (a path starting with /)."""
        if not rel:
            return ""
        return rel if "://" in rel else self.base + rel

    def _request(self, method, path, params=None, body=None, auth=True):
        if not self.base:
            raise HAError("Réglez l'adresse de Home Assistant dans les réglages de l'extension.")
        if auth and not self.configured:
            raise HAError("Cette box n'est pas encore associée à Home Assistant : "
                          "réglages de l'extension → « Associer à Home Assistant ».", 401)
        url = self.base + API + path
        if params:
            clean = dict((k, v) for k, v in params.items() if v not in (None, ""))
            if clean:
                url += "?" + urllib.parse.urlencode(clean)
        data = None
        headers = {"Accept": "application/json"}
        if auth:
            if self.key:
                headers[KEY_HEADER] = self.key
            else:
                headers["Authorization"] = "Bearer " + self.token
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            if err.code == 401:
                if self.key:
                    raise HAError("Cette box n'est plus associée à Home Assistant (accès retiré) : "
                                  "relancez « Associer à Home Assistant » dans les réglages de l'extension.", 401)
                raise HAError("Jeton refusé par Home Assistant : associez plutôt la box "
                              "(réglages de l'extension → « Associer à Home Assistant »).", 401)
            if err.code == 404:
                try:
                    msg = json.loads(err.read().decode("utf-8")).get("message")
                except Exception:  # noqa: BLE001
                    msg = None
                raise HAError(msg or "API introuvable : l'intégration Médiathèque est-elle en version 1.11.0 ou plus ?", 404)
            if err.code == 503:
                raise HAError("La Médiathèque n'est pas configurée dans Home Assistant.", 503)
            raise HAError("Home Assistant a répondu %s (%s)" % (err.code, err.reason), err.code)
        except (urllib.error.URLError, socket.timeout, ConnectionError) as err:
            reason = getattr(err, "reason", err)
            raise HAError("Home Assistant injoignable à %s (%s)" % (self.base, reason))
        except ValueError:
            raise HAError("Réponse illisible de Home Assistant")

    def get(self, endpoint, **params):
        return self._request("GET", endpoint, params)

    def post(self, endpoint, body):
        return self._request("POST", endpoint, body=body)

    # Pairing (no key yet) ------------------------------------------------

    def pair_start(self, name):
        return self._request("POST", "/pair", body={"name": name}, auth=False)

    def pair_status(self, pair_id, secret):
        return self._request("GET", "/pair/" + urllib.parse.quote(pair_id, safe=""), {"secret": secret}, auth=False)

    # Shortcuts ---------------------------------------------------------

    def info(self):
        return self.get("/info")

    def items(self, **params):
        return self.get("/items", **params)

    def item(self, item_id):
        return self.get("/item/" + urllib.parse.quote(item_id, safe=""))

    def continue_watching(self, limit=50, categories=None):
        return self.get("/continue", limit=limit, categories=categories)["items"]

    def next_episode(self, path):
        return self.get("/next", path=path)

    def people(self, **params):
        return self.get("/people", **params)["people"]

    def collections(self, q=None, categories=None):
        return self.get("/collections", q=q, categories=categories)["collections"]

    def genres(self, category=None, q=None, categories=None):
        return self.get("/genres", category=category, q=q, categories=categories)["genres"]

    def watchlists(self):
        return self.get("/watchlist")

    def library_changed(self):
        """Tell Home Assistant that this box's Kodi library changed (watched status)."""
        return self.post("/library_changed", {})

    def watchlist_set(self, item_id, add, user_id=None):
        body = {"item_id": item_id, "add": bool(add)}
        if user_id:
            body["user_id"] = user_id
        return self.post("/watchlist", body)


def from_settings(addon=None, timeout=None):
    """Client built from the add-on settings."""
    import xbmcaddon  # noqa: PLC0415 - keeps this module importable without Kodi

    addon = addon or xbmcaddon.Addon("plugin.video.mediatheque")
    if timeout is None:
        try:
            timeout = int(float(addon.getSetting("timeout") or 20))
        except ValueError:
            timeout = 20
    return HA(addon.getSetting("ha_url"), addon.getSetting("ha_token"), timeout, addon.getSetting("box_key"))
