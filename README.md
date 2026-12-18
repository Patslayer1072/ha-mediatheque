# Médiathèque – your NAS movie library in Home Assistant

[![Validate](https://github.com/Patslayer1072/ha-mediatheque/actions/workflows/validate.yml/badge.svg)](https://github.com/Patslayer1072/ha-mediatheque/actions/workflows/validate.yml)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5)
![License](https://img.shields.io/badge/license-MIT-green)

*[Version française](README.fr.md)*

Médiathèque turns the movies, TV shows, concerts and albums stored on your NAS into a
searchable catalogue inside Home Assistant: posters, plots, cast, seasons and episodes,
technical details – and, if you use Kodi, one-tap playback in the room of your choice.

It reads the files that Kodi or tinyMediaManager (or Jellyfin / Emby with NFO saving
turned on) already write next to your media (`.nfo`, `poster.jpg`, `fanart.jpg`…). Nothing is sent to the internet and no
scraper or API key is needed.

![Movie details](docs/detail.png)

## Features

- **Home page with the latest additions**, one row of posters per category.
- **Sidebar panel and dashboard card** with search (title, actor, director, genre, year),
  filters (category, folder, genre, length, quality), sorting, grid or list view.
- **Details page**: poster, backdrop, plot, cast and director (click a name for the
  filmography), collections (“sagas”) in release order, seasons and episodes, technical
  details (4K, HDR, Dolby Vision, DTS, Atmos…), file location with a copy button.
- **Play on Kodi**: choose a room, the integration turns devices on through your own
  script, waits for Kodi, then starts the movie or episode – resuming where you stopped.
- **Watched / in progress** read from Kodi's library: badges, progress bars,
  “Continue watching”, “Next episode”, reset or mark as watched / unwatched.
- **“To watch” lists**, one per Home Assistant user.
- **Random pick** with criteria: category, genre, actor, length, decade, rating, unwatched only.
- **Maintenance page**: duplicates, missing episodes, items without `.nfo` or poster,
  disk usage per category.
- **Automatic updates**: new folders are picked up every 10 minutes (only changed
  folders are read), with a `mediatheque_new_media` event for notifications.
- **French and English** – follows the language of Home Assistant.

## Requirements

- Home Assistant 2026.1 or newer (developed and tested on 2026.11, Home Assistant OS).
- Your media share mounted in Home Assistant: **Settings → System → Storage → Add network
  storage**, usage **Media**. It then appears under `/media/<name>`.
- Media organised the Kodi way: one folder per movie or show with its `.nfo`
  (see [Expected folder layout](#expected-folder-layout)).
- Optional: the [Kodi integration](https://www.home-assistant.io/integrations/kodi/) for
  playback and watched status.

## Installation

### Marketplace (Home Assistant 2026.11+) or HACS

[![Open in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Patslayer1072&repository=ha-mediatheque&category=integration)

1. **Settings → Marketplace**, search for **Médiathèque** (with HACS: open HACS and search
   for it), or use the button above.
2. Install it, then restart Home Assistant.

If it does not show up in the search, add the repository yourself: **Settings →
Marketplace → Add from link** (or HACS → ⋮ → Custom repositories), paste
`https://github.com/Patslayer1072/ha-mediatheque`, type *Integration*.

### Manual

Copy `custom_components/mediatheque` into `/config/custom_components/` and restart.

### Set up

**Settings → Devices & services → Add integration → Médiathèque**, then pick the media
folder (for example `/media/my-nas`). The first scan runs in the background; a large
library (thousands of items) takes a few minutes. The **Médiathèque** entry appears in
the sidebar.

## Options

**Settings → Devices & services → Médiathèque → Configure**

| Option | What it does |
| --- | --- |
| Folders to skip | Folders (or sub-folders such as `Music/Archive`) that are not indexed. |
| Show in the sidebar | Adds the panel to the sidebar. |
| Network path | Shown in the details page so you can open the folder from your computer, e.g. `\\MY-NAS\media` or `M:`. Empty = path relative to the share. |
| Kodi players | Players offered by “Play on…”. |
| Default player | Room used by default (each browser can choose another one). |
| Users with a “To watch” list | Empty = every user. |
| Category order | Comma-separated category names, in the order of the filter chips. Empty = movies and TV shows first, music last. |
| Include the index in backups | Off (recommended): see [Backups](#backups). |
| Category · *folder* | One line per top-level folder: put its items under a category of your choice (e.g. `Kids`, `Concerts`). *Automatic* = Movies, TV shows or Music, by type. |

The same menu also has **Pair a Kodi box**, **Paired Kodi boxes** (revoke a box) and
**Regenerate the artwork key**.

### Artwork key

Posters and backdrops are served with a key included in their addresses (image tags cannot
send a login). The panel, the media browser and the paired Kodi boxes get it automatically.
**Regenerate the artwork key** replaces it: every image address handed out before stops
working, and the panel and boxes switch to the new one by themselves. The key is also
regenerated automatically whenever a Kodi box is revoked.

## Playing on Kodi

Add your Kodi players in the options. When you press **▶ Play**, Médiathèque:

1. runs the room's preparation script if it exists (see below),
2. waits until Kodi answers,
3. looks the file up in Kodi's library (to keep resume points and watched status) or,
   failing that, in Kodi's sources, and starts playback.

The share must be visible to Kodi as well (same NAS, any protocol).

### Choosing the players

**Settings → Devices & services → Médiathèque → Configure**:

- **Kodi players** – the rooms offered when you press **▶ Play**;
- **Default player** – the room offered first (each browser can pick another one and
  remembers it).

### Preparation script (optional)

A preparation script runs just before playback, to turn on what the room needs: TV,
amplifier, input selection, Wake-on-LAN for the Kodi box, lights… Without a script,
Médiathèque simply waits for Kodi to answer.

**Its name tells Médiathèque which room it belongs to:**
`script.mediatheque_before_` followed by the end of the Kodi entity id
(`script.mediatheque_avant_…` works too).

| Kodi player | Script |
| --- | --- |
| `media_player.kodi_living_room` | `script.mediatheque_before_kodi_living_room` |
| `media_player.kodi_bedroom` | `script.mediatheque_before_kodi_bedroom` |

**To create it:**

1. **Settings → Automations & scenes → Scripts → + Create script → Create new script**.
2. ⋮ (top right) → **Edit in YAML**, paste the example below and adapt the entity ids,
   the MAC address and the amplifier input.
3. **Save**. In the dialog, open the advanced settings and set the **entity ID** to the
   name from the table above (e.g. `script.mediatheque_before_kodi_living_room`).
4. Test it with **⋮ → Run** before trying from Médiathèque.

To change it later: **Settings → Automations & scenes → Scripts**, then click the script.
The visual editor works too.

**Check boxes.** Each **boolean field** of the script becomes a check box shown before
playback (“Which devices should be turned on?”) when the Kodi box is off. The choice is
remembered per player and sent to the script as variables. Add a field, and a new box
appears; remove all fields, and no question is asked.

**Example** (TV + amplifier + Kodi box):

```yaml
alias: Médiathèque – prepare the living room
mode: single
fields:
  tv:
    name: TV
    default: true
    selector: { boolean: {} }
  amp:
    name: Amplifier
    default: true
    selector: { boolean: {} }
  box:
    name: Kodi box (Wake-on-LAN)
    default: true
    selector: { boolean: {} }
variables:
  on_tv: "{{ tv | default(true) | bool }}"
  on_amp: "{{ amp | default(true) | bool }}"
  on_box: "{{ box | default(true) | bool }}"
sequence:
  - parallel:
      - if: "{{ on_tv }}"
        then:
          - action: media_player.turn_on
            target: { entity_id: media_player.living_room_tv }
            continue_on_error: true
      - if: "{{ on_box }}"
        then:
          - action: wake_on_lan.send_magic_packet
            data:
              mac: "AA:BB:CC:DD:EE:FF"
              broadcast_address: 192.168.1.255
      - if: "{{ on_amp }}"
        then:
          - action: media_player.turn_on
            target: { entity_id: media_player.living_room_amp }
            continue_on_error: true
          - wait_template: "{{ not is_state('media_player.living_room_amp', 'off') }}"
            timeout: "00:00:20"
            continue_on_timeout: true
          - action: media_player.select_source
            target: { entity_id: media_player.living_room_amp }
            data: { source: "Media Player" }
            continue_on_error: true
```

A simpler script, for a room where only the box needs waking (the TV is turned on by hand):

```yaml
alias: Médiathèque – prepare the bedroom
mode: single
sequence:
  - action: wake_on_lan.send_magic_packet
    data:
      mac: "AA:BB:CC:DD:EE:01"
      broadcast_address: 192.168.1.255
```

**Wake-on-LAN** needs:

- the [Wake on LAN integration](https://www.home-assistant.io/integrations/wake_on_lan/)
  (Settings → Devices & services → Add integration → Wake on LAN);
- Wake-on-LAN turned on in the box (LibreELEC: *Settings → LibreELEC → Network →
  Wake-on-LAN*), then the box shut down from Kodi's power menu;
- the box's MAC address: Kodi → *Settings → System information → Network*;
- `broadcast_address` = your network with `.255` at the end (e.g. `192.168.1.255`).
  The Home Assistant host must be on the same network as the box.

### Watched status

Watched and in-progress items are read from Kodi's library through the first Kodi player
that is on (every 15 minutes and 20 seconds after playback stops). If your boxes share a
MySQL/MariaDB library, every box sees the same status. Items are matched by file name.
Watched movies (and fully watched shows) leave the “To watch” lists automatically.

## Kodi add-on

The **Médiathèque Kodi add-on** (`plugin.video.mediatheque`, install the zip with
*Install from zip file*) shows the catalogue in Kodi's interface and plays on the
box itself, keeping Kodi's resume points and watched state. It uses the HTTP API
`/api/mediatheque/kodi/…`; each box **pairs with a code** approved in *Configure → Pair a
Kodi box* (access can be revoked in *Paired Kodi boxes*).

Home Assistant also serves a **Kodi repository** (`http://<HA>:8123/api/mediatheque/repo/`)
with the add-on and the « Médiathèque » skin: added once as a source in Kodi, it keeps the
boxes up to date with each new version of the integration. See the add-on's README.


## Dashboard card

The panel is also available as a card:

```yaml
type: custom:mediatheque-card
height: 600px          # fixed height with its own scroll bar (optional)
kind: movie            # movie | show | album: open on the first category of that type
# category: Kids       # or open on a category by name
# section: Movies (A-I) # or on a top-level folder
# hide_filters: true   # hide the category chips
# hide_rescan: true    # hide the admin buttons
# column_width: 140px  # poster width
```

## Services

| Service | Description |
| --- | --- |
| `mediatheque.check` | Quick check for new or changed folders (runs every 10 minutes). |
| `mediatheque.scan` | Rescan everything, or one folder (`path: "TV Shows/Breaking Bad"`); `full: true` re-reads every `.nfo`. |
| `mediatheque.play` | Play an item (`item_id`, optional `episode_id`) on a Kodi `player`; `prepare` sets the script's check boxes, e.g. `{"tv": true, "amp": false}`. |

## Event

`mediatheque_new_media` is fired for each new movie, show, album or new episodes:
`title`, `kind`, `section`, `year`, `image`, `new_episodes`, `is_new`.
`image` is a poster address signed by Home Assistant and valid for 24 hours (it does not
contain the artwork key), so it can be sent to notification services.

```yaml
triggers:
  - trigger: event
    event_type: mediatheque_new_media
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "New on the NAS"
      message: "{{ trigger.event.data.title }}"
```

## Expected folder layout

```
/media/my-nas/
├── Movies/
│   └── Inception (2010)/
│       ├── Inception (2010).mkv
│       ├── Inception (2010).nfo      ← or movie.nfo
│       ├── poster.jpg  (or *-poster.jpg, folder.jpg)
│       └── fanart.jpg
├── TV Shows/
│   └── Breaking Bad/
│       ├── tvshow.nfo
│       ├── poster.jpg
│       ├── Season 01/                ← also "Saison 1", "Staffel 1", "S01", "01"
│       │   ├── Breaking Bad S01E01.mkv
│       │   └── Breaking Bad S01E01.nfo
│       └── Specials/
└── Music/
    └── Artist/Album (2004)/01 - Track.flac
```

Technical details come from the `<streamdetails>` written in the `.nfo` files (Kodi,
tinyMediaManager) and, failing that, from the file names (`2160p`, `HDR`, `DTS-HD`…).

## Backups

The catalogue index can weigh tens of MB for a big library, and it can be rebuilt at any
time by a scan. It is therefore kept in `<config>/.cache/mediatheque`, which Home
Assistant OS leaves out of its backups, together with the poster thumbnails. After a
restore, the library is simply rescanned. The “To watch” lists, the watched status and
the artwork key stay in `.storage` and are backed up. Turn on *Include the index in
backups* if you prefer to keep everything.

## Troubleshooting

- **Nothing appears** – check the folder is mounted (Settings → System → Storage) and
  that the path chosen in the integration exists. Run `mediatheque.scan`.
- **“Kodi does not know this file”** – the share must be one of Kodi's video sources (or in
  its library) with the same folder structure.
- **Posters missing** – the *Maintenance* page lists items without `.nfo` or poster.
- Debug logs: Settings → Devices & services → Médiathèque → ⋮ → Enable debug logging.

## Development

`tests/` contains unit tests that run without Home Assistant
(`cd tests && for t in test_*.py; do python $t; done`) and `harness.py`, a local preview
of the panel with fake data (needs Playwright and Chrome).

## License

[MIT](LICENSE)
