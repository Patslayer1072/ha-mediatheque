# Changelog

## 1.12.6 – 2026-12
- Bundled skin 1.3.3: « light mode » (skin settings) for low-power boxes such as the Vero 4K:
  no background of the selected title, no zoom, shadow or rounded corners on the posters.

## 1.12.5 – 2026-12
- Fix: « watched », « not watched » and « reset » from the Médiathèque failed with « Kodi is not
  responding (VideoLibrary.SetMovieDetails) » since 1.12.3. Kodi answers these calls with a plain
  « OK », for which the Kodi integration fires no `kodi_call_method_result` event; they now wait
  for the `kodi.call_method` action itself (`kodi_send`).
- Debug log of the `library_changed` signal (which box, which media player).
- Bundled Kodi add-ons: plugin 1.5.2 and skin 1.3.2.
  - Clicking an actor or a director in the Médiathèque fiche opened nothing (Kodi refuses to
    open a window while the fiche is closing, or while the add-on runs behind its own dialog):
    the list is now opened by the add-on's service as soon as nothing is in the way.
  - The « Favoris » row of the home screen shows at startup (a hidden list never loads).
  - The add-on writes the library changes it reports to Home Assistant in Kodi's log.

## 1.12.4 – 2026-12
- Watched status from every Kodi box: each box that is on is read (each has its own Kodi
  library), and the last answer of a box that is off is kept. For each film or episode, the
  most recent state wins (Kodi's « last played » date): watched, in progress, or no longer
  watched. A film marked « not watched » or « reset » from the Médiathèque is applied on every
  box that is on and wins over older data from the boxes that are off.
- After playback stops on a box, that box is read first (20 s later), without waiting for the
  others. A box running the Kodi add-on 1.5.1 also reports changes to its library (a film
  marked as watched without playing it), and is read again a few seconds later; the periodic
  reading every 15 minutes stays.
- New API endpoint `POST /api/mediatheque/kodi/library_changed` (box key).
- Bundled Kodi add-ons: plugin 1.5.1 and skin 1.3.1. In Kodi's own info screen of a Médiathèque
  film or show, clicking an actor or the director opens their films in the Médiathèque.
- Kodi calls still go only through `kodi.call_method`, in pages of 100 items.

## 1.12.3 – 2026-12
- Kodi calls go only through the Kodi integration's public `kodi.call_method` action (the
  integration's internal client is no longer used). The watched-status sync reads the Kodi
  library in pages of 100 items, so each `kodi_call_method_result` event stays small.
- Artwork key: regenerated automatically when a Kodi box is revoked, and on demand with
  **Configure → Regenerate the artwork key**. Every image address handed out before stops
  working; the panel and the paired boxes switch to the new key by themselves.
- `mediatheque_new_media` event: `image` is now a poster address signed by Home Assistant,
  valid for 24 hours, instead of an address containing the artwork key.

## 1.12.2 – 2026-12
- Bundled Kodi add-ons: plugin 1.5.0 and skin 1.3.0. The home screen shows a phrase under the
  greeting: classic, quotes, funny lines (time of day, weekday, season, real library figures)
  or a mix, new each time the home screen comes back. The name can be a person or « Famille »
  (no name).
- Sources of the Kodi add-on and skin in `kodi/` (the zips in `kodi_repo/` are built from them).
- Tests: random draw criteria of the Kodi API.

## 1.12.1 – 2026-12
- Kodi: « Random » draw with all the panel's criteria. The `kodi/items` API accepts
  `runtime_min`, `runtime_max`, `year_min`, `year_max`, `rating_min` and `exclude` (items
  already drawn are skipped until every match has been shown).
- Kodi repository: add-on zips are re-read when the folder changes, without restarting
  Home Assistant.
- Bundled Kodi add-ons: plugin 1.4.2 (« To watch » rows per person, « New » rows, settings
  first, home rows loaded at Kodi start-up) and skin 1.2.3 (full « To watch » lists, settings
  icon opens the add-on settings).

## 1.11.3 – 2026-12
- Kodi repository: the web page of the repository lists `addons.xml` and `addons.xml.md5`. Kodi
  caches the listing of a browsed source and refused to open files missing from it (« Could not
  connect to repository »).
- Playback: a film moved on the NAS is no longer played from its old path. When no entry of the
  Kodi library is in the right folder, the file is played from the box's sources; watched /
  unwatched / reset keep using the first library entry.

## 1.11.2 – 2026-12
- Kodi repository: the repository zip is served as a file with byte-range support. Kodi reads
  zips over HTTP by ranges and crashed when installing `repository.mediatheque` from the source.

## 1.11.1 – 2026-12
- Panel: the grid / list button now also works on the home page (latest additions per category).

## 1.11.0 – 2026-12
- Kodi boxes: pairing with a 6-digit code approved in the options (« Pair a Kodi box »), one key per
  box (header `X-Mediatheque-Key`, stored hashed), « Paired Kodi boxes » to revoke access. The
  long-lived token still works.
- Kodi repository served by Home Assistant (`/api/mediatheque/repo/`): the add-on and the skin ship in
  the integration and the boxes update themselves.
- Kodi API: `categories` filter (a box can be limited to some categories), `next` (episode after the
  one playing, for « Up Next »), item details with the « To watch » lists holding it and the trailer.
- Options are now a menu: library settings, pair a Kodi box, paired Kodi boxes.

## 1.10.0 – 2026-12
- HTTP API for the Kodi add-on « Médiathèque » (`plugin.video.mediatheque`), protected by a
  Home Assistant long-lived access token: `/api/mediatheque/kodi/info`, `items` (filters, search,
  sorts, paging, watch lists), `continue`, `item/<id>`, `people`, `collections`, `genres`,
  `watchlist` (GET/POST).

## 1.9.0 – 2026-12
- Home page: the latest additions, one row of posters per category, with “See all” (category sorted by date added).

## 1.8.0 – 2026-11
- French **and English** everywhere (panel, card, options, messages), following the Home Assistant language.
- The catalogue index is kept in `.cache` (left out of Home Assistant OS backups); new option to keep it in backups.
- New option: category order. No more built-in folder names – categories are fully configurable.
- Preparation scripts can be named `script.mediatheque_before_<player>` (or `…_avant_…`).
- Audio and subtitle languages use the browser's language names.

## 1.7.x
- Reset / mark as watched / unwatched from the panel (written to Kodi's library).
- Check boxes for the devices of the preparation script.
- Search by actor, director and genre; length filter; random pick with criteria.

## 1.6.0
- Watched / in progress from Kodi, “Continue watching”, next episode, sagas,
  filmographies, maintenance page.

## 1.5.0
- “To watch” lists per user, playback on Kodi with a preparation script.

## 1.0.0
- First version: catalogue, posters, seasons, search, sidebar panel and card.
