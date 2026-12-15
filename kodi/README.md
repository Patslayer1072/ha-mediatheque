# Kodi: Médiathèque add-on and skin

*[Version française](README.fr.md)*

Sources of the two Kodi add-ons served by the integration (Kodi repository at `/api/mediatheque/repo/`):

- `plugin.video.mediatheque`: the add-on (catalogue, search, « To watch » lists, random draw,
  box pairing, Up Next, home screen phrases);
- `skin.mediatheque`: the skin, based on Estuary, with the look of the Home Assistant panel.

The published zips live in `custom_components/mediatheque/kodi_repo/`: one zip per add-on, and the
newest version of each id is offered to the boxes. To publish a new version, raise `version` in
`addon.xml`, build the zip from this folder (with the add-on folder at the root of the zip) and
replace the old zip in `kodi_repo/`.

```sh
cd kodi && zip -qrX ../custom_components/mediatheque/kodi_repo/plugin.video.mediatheque-<version>.zip plugin.video.mediatheque -x '*__pycache__*'
```

The user interface of the add-on and skin is in French (the add-on also has English strings).
