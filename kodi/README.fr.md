# Kodi : extension et skin Médiathèque

*[English version](README.md)*

Sources des deux add-ons Kodi servis par l'intégration (dépôt Kodi `/api/mediatheque/repo/`) :

- `plugin.video.mediatheque` : l'extension (catalogue, recherche, « À voir », « Au hasard »,
  association de la box, Up Next, phrases d'accueil) ;
- `skin.mediatheque` : le skin, dérivé d'Estuary, qui reprend l'aspect du panneau Home Assistant.

Les zips publiés se trouvent dans `custom_components/mediatheque/kodi_repo/` : un zip par add-on,
la version la plus récente de chaque id est proposée aux box. Pour publier une nouvelle version,
augmenter `version` dans `addon.xml`, construire le zip depuis ce dossier (le dossier de l'add-on
à la racine du zip) et remplacer l'ancien zip dans `kodi_repo/`.

```sh
cd kodi && zip -qrX ../custom_components/mediatheque/kodi_repo/plugin.video.mediatheque-<version>.zip plugin.video.mediatheque -x '*__pycache__*'
```
