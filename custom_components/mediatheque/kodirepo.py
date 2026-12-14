"""Kodi add-on repository served by Home Assistant.

The add-on and the skin ship inside the integration (folder ``kodi_repo``).
Kodi boxes install « repository.mediatheque » once, then get every new
version automatically when the integration is updated.

    /api/mediatheque/repo/                          web page (Kodi file source)
    /api/mediatheque/repo/addons.xml(.md5)          repository index
    /api/mediatheque/repo/<id>/<id>-<version>.zip   add-ons (+ icon.png, fanart.jpg)
    /api/mediatheque/repo/<id>-<version>.zip        same, for « Install from zip file »

No authentication: these files hold nothing private, and Kodi repositories
cannot send credentials.
"""

from __future__ import annotations

import hashlib
import html
import io
import os
import re
import tempfile
import threading
import zipfile
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any
from xml.etree import ElementTree

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .const import VERSION

REPO_URL = "/api/mediatheque/repo"
REPO_ID = "repository.mediatheque"
REPO_DIR = os.path.join(os.path.dirname(__file__), "kodi_repo")
ZIP_RE = re.compile(r"^([a-z0-9._-]+)-(\d[\w.+-]*)\.zip$", re.IGNORECASE)


@dataclass
class _Addon:
    addon_id: str
    version: str
    xml: str
    path: str | None  # None: generated (the repository itself)


def _repository_xml(base: str) -> str:
    base = html.escape(base, quote=True)
    return f"""<addon id="{REPO_ID}" name="Dépôt Médiathèque" version="{VERSION}" provider-name="Patslayer1072">
  <extension point="xbmc.addon.repository" name="Dépôt Médiathèque">
    <dir>
      <info compressed="false">{base}addons.xml</info>
      <checksum>{base}addons.xml.md5</checksum>
      <datadir zip="true">{base}</datadir>
      <hashes>false</hashes>
    </dir>
  </extension>
  <extension point="xbmc.addon.metadata">
    <summary lang="fr_FR">Extension et skin Médiathèque, servis par Home Assistant</summary>
    <summary lang="en_GB">Médiathèque add-on and skin, served by Home Assistant</summary>
    <description lang="fr_FR">Installe et met à jour automatiquement l'extension « Médiathèque » et le skin « Médiathèque » depuis votre Home Assistant ({base}).</description>
    <description lang="en_GB">Installs and keeps up to date the « Médiathèque » add-on and skin from your Home Assistant ({base}).</description>
    <platform>all</platform>
    <assets>
      <icon>icon.png</icon>
    </assets>
  </extension>
</addon>"""


class KodiRepository:
    """Index of the bundled add-on zips (read in the executor, again when the folder changes)."""

    def __init__(self, folder: str = REPO_DIR) -> None:
        self.folder = folder
        self._addons: list[_Addon] | None = None
        self._signature: tuple | None = None
        self._lock = threading.Lock()

    def _folder_signature(self) -> tuple:
        try:
            return tuple(
                (e.name, e.stat().st_size, e.stat().st_mtime_ns)
                for e in sorted(os.scandir(self.folder), key=lambda e: e.name)
                if e.name.lower().endswith(".zip")
            )
        except OSError:
            return ()

    def addons(self) -> list[_Addon]:
        with self._lock:
            signature = self._folder_signature()
            if self._addons is None or signature != self._signature:
                self._addons = self._scan()
                self._signature = signature
            return self._addons

    def _scan(self) -> list[_Addon]:
        found: dict[str, _Addon] = {}
        if not os.path.isdir(self.folder):
            return []
        for name in sorted(os.listdir(self.folder)):
            if not name.lower().endswith(".zip"):
                continue
            path = os.path.join(self.folder, name)
            try:
                with zipfile.ZipFile(path) as zf:
                    xml_name = next(n for n in zf.namelist() if n.count("/") == 1 and n.endswith("/addon.xml"))
                    raw = zf.read(xml_name).decode("utf-8")
            except (OSError, StopIteration, zipfile.BadZipFile, UnicodeDecodeError):
                continue
            root = ElementTree.fromstring(raw)
            addon_id, version = root.get("id"), root.get("version")
            if not addon_id or not version:
                continue
            body = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", raw)
            current = found.get(addon_id)
            if current is None or _vkey(version) > _vkey(current.version):
                found[addon_id] = _Addon(addon_id, version, body, path)
        return list(found.values())

    def index(self, base: str) -> tuple[str, str]:
        """addons.xml and its md5, with the repository pointing to ``base``."""
        parts = [a.xml.strip() for a in self.addons()] + [_repository_xml(base)]
        text = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n' + "\n".join(parts) + "\n</addons>\n"
        return text, hashlib.md5(text.encode("utf-8")).hexdigest()

    def repository_zip(self, base: str) -> bytes:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"{REPO_ID}/addon.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + _repository_xml(base) + "\n")
            icon = self.asset("plugin.video.mediatheque", "icon.png")
            if icon:
                zf.writestr(f"{REPO_ID}/icon.png", icon)
        return buf.getvalue()

    def repository_zip_path(self, base: str) -> str:
        """The repository zip written to a file: served as a file, so Kodi can read it by
        ranges (zip:// over HTTP asks for byte ranges and crashes if they are refused)."""
        digest = hashlib.md5(base.encode("utf-8")).hexdigest()[:12]
        path = os.path.join(tempfile.gettempdir(), f"mediatheque-{REPO_ID}-{VERSION}-{digest}.zip")
        if not os.path.exists(path):
            tmp = path + ".tmp"
            with open(tmp, "wb") as fh:
                fh.write(self.repository_zip(base))
            os.replace(tmp, path)
        return path

    def find(self, addon_id: str) -> _Addon | None:
        return next((a for a in self.addons() if a.addon_id == addon_id), None)

    def asset(self, addon_id: str, name: str) -> bytes | None:
        """icon.png / fanart.jpg … read from inside an add-on zip."""
        addon = self.find(addon_id)
        if addon is None or addon.path is None:
            return None
        try:
            with zipfile.ZipFile(addon.path) as zf:
                for candidate in (f"{addon_id}/{name}", f"{addon_id}/resources/{name}"):
                    if candidate in zf.namelist():
                        return zf.read(candidate)
        except (OSError, zipfile.BadZipFile):
            return None
        return None

    def page(self, base: str) -> str:
        rows = [f'<li><a href="{REPO_ID}-{VERSION}.zip">{REPO_ID}-{VERSION}.zip</a> — à installer en premier</li>']
        rows += [
            f'<li><a href="{html.escape(a.addon_id)}-{html.escape(a.version)}.zip">{html.escape(a.addon_id)}-{html.escape(a.version)}.zip</a></li>'
            for a in self.addons()
        ]
        # Kodi caches this listing when the folder is browsed as a file source, and then
        # refuses to open any file of the folder that is not listed: list every file.
        rows += ['<li><a href="addons.xml">addons.xml</a></li>', '<li><a href="addons.xml.md5">addons.xml.md5</a></li>']
        rows += [f'<li><a href="{html.escape(a.addon_id)}/">{html.escape(a.addon_id)}/</a></li>' for a in self.addons()]
        rows.append(f'<li><a href="{REPO_ID}/">{REPO_ID}/</a></li>')
        return (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Dépôt Médiathèque</title></head><body>"
            "<h1>Dépôt Kodi Médiathèque</h1>"
            f"<p>Dans Kodi : Paramètres → Gestionnaire de fichiers → Ajouter une source → <code>{html.escape(base)}</code>, "
            "puis Extensions → Installer depuis un fichier zip → cette source → "
            f"<code>{REPO_ID}-{VERSION}.zip</code>.</p><ul>" + "".join(rows) + "</ul></body></html>"
        )


def _vkey(version: str) -> tuple:
    return tuple(int(p) if p.isdigit() else 0 for p in re.split(r"[.+-]", version))


_REPO = KodiRepository()


def _base(request: web.Request) -> str:
    return f"{request.scheme}://{request.host}{REPO_URL}/"


class _RepoView(HomeAssistantView):
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def _run(self, func: Any, *args: Any) -> Any:
        return await self.hass.async_add_executor_job(func, *args)


class MediathequeRepoIndexView(_RepoView):
    url = REPO_URL + "/"
    extra_urls = [REPO_URL]
    name = "api:mediatheque:repo"

    async def get(self, request: web.Request) -> web.Response:
        if not request.path.endswith("/"):
            raise web.HTTPFound(request.path + "/")
        text = await self._run(_REPO.page, _base(request))
        return web.Response(text=text, content_type="text/html", headers={"Cache-Control": "no-cache"})


class MediathequeRepoFileView(_RepoView):
    url = REPO_URL + "/{name}"
    name = "api:mediatheque:repo:file"

    async def get(self, request: web.Request, name: str) -> web.Response:
        base = _base(request)
        if name in ("addons.xml", "addons.xml.md5"):
            text, md5 = await self._run(_REPO.index, base)
            return web.Response(
                text=text if name == "addons.xml" else md5,
                content_type="text/xml" if name == "addons.xml" else "text/plain",
                headers={"Cache-Control": "no-cache"},
            )
        return await _serve_zip(self, request, name, base)


class MediathequeRepoAddonView(_RepoView):
    url = REPO_URL + "/{addon_id}/{name}"
    extra_urls = [REPO_URL + "/{addon_id}/resources/{name}"]  # icon.png / fanart.jpg of the skin
    name = "api:mediatheque:repo:addon"

    async def get(self, request: web.Request, addon_id: str, name: str) -> web.Response:
        base = _base(request)
        if name.lower().endswith(".zip"):
            match = ZIP_RE.match(name)
            if not match or match.group(1) != addon_id:
                return web.Response(status=HTTPStatus.NOT_FOUND)
            return await _serve_zip(self, request, name, base)
        if addon_id == REPO_ID and name == "icon.png":
            data = await self._run(_REPO.asset, "plugin.video.mediatheque", "icon.png")
        else:
            data = await self._run(_REPO.asset, addon_id, name)
        if data is None:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        ctype = "image/png" if name.endswith(".png") else "image/jpeg" if name.endswith(".jpg") else "application/octet-stream"
        return web.Response(body=data, content_type=ctype)


async def _serve_zip(view: _RepoView, request: web.Request, name: str, base: str) -> web.StreamResponse:
    match = ZIP_RE.match(name)
    if not match:
        return web.Response(status=HTTPStatus.NOT_FOUND)
    addon_id, version = match.group(1), match.group(2)
    if addon_id == REPO_ID:
        path = await view._run(_REPO.repository_zip_path, base)  # noqa: SLF001
        return web.FileResponse(path, headers={"Content-Type": "application/zip"})
    addon = await view._run(_REPO.find, addon_id)  # noqa: SLF001
    if addon is None or addon.version != version or addon.path is None:
        return web.Response(status=HTTPStatus.NOT_FOUND)
    return web.FileResponse(addon.path, headers={"Content-Type": "application/zip"})


def async_register(hass: HomeAssistant) -> None:
    hass.http.register_view(MediathequeRepoIndexView(hass))
    hass.http.register_view(MediathequeRepoFileView(hass))
    hass.http.register_view(MediathequeRepoAddonView(hass))
