# -*- coding: utf-8 -*-
"""Background service: tells home-screen widgets when to refresh.

Sets Window(Home).Property(mediatheque.refresh) after playback stops, when
Kodi's video library changes, and every 30 minutes (new media in Home
Assistant); also keeps the properties of the « Médiathèque » skin up to date.
When Kodi's video library changes (a film marked as watched, a resume point
saved…), Home Assistant is told so that it reads this box's watched status
again without waiting for its next periodic reading. Widgets add  &reload=$INFO[Window(Home).Property(mediatheque.refresh)]
to their path to follow it (see README).
"""
import datetime
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import fiche, greetings, haapi, homeprops, upnext

PERIOD = 30 * 60
WARM = 15  # seconds during which every home row is shown so that it loads
NOTIFY_DELAY = 5  # seconds: several library changes in a row are sent once
BROWSE_WAIT = 20  # seconds during which a list asked by a fiche may still open


def bump():
    xbmcgui.Window(10000).setProperty("mediatheque.refresh", str(int(time.time())))


class Player(xbmc.Player):
    def onAVStarted(self):  # noqa: N802
        try:
            upnext.on_av_started(self)
        except Exception as err:  # noqa: BLE001 - never stop the service
            xbmc.log("[plugin.video.mediatheque] Up Next: %s" % err, xbmc.LOGWARNING)

    def onPlayBackStopped(self):  # noqa: N802
        bump()

    def onPlayBackEnded(self):  # noqa: N802
        bump()


def notify_ha():
    """Send « library changed » to Home Assistant (in the background, never blocks)."""
    def run():
        try:
            ha = haapi.from_settings(timeout=5)
            if ha.configured:
                answer = ha.library_changed()
                xbmc.log("[plugin.video.mediatheque] library changed, Home Assistant told: %s" % (answer,), xbmc.LOGINFO)
        except Exception as err:  # noqa: BLE001 - Home Assistant may be away
            xbmc.log("[plugin.video.mediatheque] library_changed: %s" % err, xbmc.LOGWARNING)
    threading.Thread(target=run, daemon=True).start()


class Monitor(xbmc.Monitor):
    changed = 0.0  # when the video library last changed, not yet sent to Home Assistant

    def onNotification(self, sender, method, data):  # noqa: N802
        if method in ("VideoLibrary.OnUpdate", "VideoLibrary.OnScanFinished", "VideoLibrary.OnCleanFinished"):
            bump()
        if method in ("VideoLibrary.OnUpdate", "VideoLibrary.OnRemove"):
            self.changed = time.time()
            xbmc.log("[plugin.video.mediatheque] %s %s" % (method, data), xbmc.LOGINFO)

    def onSettingsChanged(self):  # noqa: N802
        win = xbmcgui.Window(10000)
        win.clearProperty("mediatheque.sources")
        win.clearProperty("mediatheque.root")
        refresh_home()


KEYMAP = "special://profile/keymaps/mediatheque_skin.xml"
KEYMAP_XML = """<?xml version="1.0" encoding="UTF-8"?>
<!-- Écrit par l'extension Médiathèque tant que le skin « Médiathèque » est utilisé. -->
<keymap>
  <Home>
    <mouse>
      <!-- molette : rangée précédente / suivante, où que soit le pointeur -->
      <wheelup>Up</wheelup>
      <wheeldown>Down</wheeldown>
      <!-- boutons latéraux (pouce) : titre précédent / suivant -->
      <leftclick id="3">Left</leftclick>
      <leftclick id="4">Right</leftclick>
    </mouse>
  </Home>
</keymap>
"""


def sync_keymap():
    """Mouse keymap of the home screen, only while the Médiathèque skin is active."""
    path = xbmcvfs.translatePath(KEYMAP)
    wanted = xbmc.getSkinDir() == "skin.mediatheque"
    current = None
    if xbmcvfs.exists(path):
        f = xbmcvfs.File(path)
        try:
            current = f.read()
        finally:
            f.close()
    if wanted and current != KEYMAP_XML:
        xbmcvfs.mkdirs(xbmcvfs.translatePath("special://profile/keymaps/"))
        f = xbmcvfs.File(path, "w")
        try:
            f.write(KEYMAP_XML)
        finally:
            f.close()
        xbmc.executebuiltin("Action(reloadkeymaps)")
    elif not wanted and current is not None:
        xbmcvfs.delete(path)
        xbmc.executebuiltin("Action(reloadkeymaps)")


def open_pending_list(home):
    """A list asked by a fiche (see fiche.browse), opened once no dialog is in the way."""
    pending = home.getProperty(fiche.BROWSE_PROPERTY)
    if not pending:
        return
    stamp, _, url = pending.partition("|")
    try:
        too_old = time.time() - int(stamp) > BROWSE_WAIT
    except ValueError:
        too_old = True
    if too_old or not url:
        home.clearProperty(fiche.BROWSE_PROPERTY)
        return
    if xbmc.getCondVisibility("System.HasActiveModalDialog"):
        return
    home.clearProperty(fiche.BROWSE_PROPERTY)
    fiche.open_list(url)


def refresh_home():
    """Categories, user and errors for the home screen of the Médiathèque skin."""
    try:
        return homeprops.update()
    except Exception as err:  # noqa: BLE001 - never stop the service
        xbmc.log("[plugin.video.mediatheque] %s" % err, xbmc.LOGWARNING)
        return False


if __name__ == "__main__":
    monitor = Monitor()
    player = Player()
    ok = refresh_home()
    last = time.time()
    tick = 0
    home = xbmcgui.Window(10000)
    was_home, last_period = True, greetings.period(datetime.datetime.now())
    while not monitor.abortRequested():
        tick += 1
        open_pending_list(home)
        if monitor.waitForAbort(0.25):
            break
        if tick % 8:
            continue  # the rest every 2 seconds
        if tick % 80 == 8:
            try:
                sync_keymap()
            except Exception as err:  # noqa: BLE001
                xbmc.log("[plugin.video.mediatheque] keymap: %s" % err, xbmc.LOGWARNING)
        # new greeting each time the home screen comes back, and when the time of day changes
        on_home = xbmc.getCondVisibility("Window.IsActive(home)")
        period = greetings.period(datetime.datetime.now())
        if ok and on_home and (not was_home or period != last_period):
            try:
                homeprops.greet(home)
            except Exception as err:  # noqa: BLE001
                xbmc.log("[plugin.video.mediatheque] greeting: %s" % err, xbmc.LOGWARNING)
        was_home, last_period = on_home, period
        warm = home.getProperty("mediatheque.warm")
        if warm and time.time() - int(warm) > WARM:
            home.clearProperty("mediatheque.warm")
        if monitor.changed and time.time() - monitor.changed >= NOTIFY_DELAY:
            monitor.changed = 0.0
            notify_ha()
        # retry every minute while Home Assistant does not answer, else every 30 minutes
        if time.time() - last >= (PERIOD if ok else 60):
            last = time.time()
            ok = refresh_home()
