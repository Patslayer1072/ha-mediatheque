# Médiathèque pour Kodi (plugin.video.mediatheque)

Le catalogue de l'intégration Home Assistant **Médiathèque** (≥ 1.11.0) dans
Kodi 21 Omega / LibreELEC : affiches, fonds, résumés, acteurs, saisons et
épisodes, fiche détaillée, lecture **sur la box où vous êtes** avec la reprise
et l'état « vu » de la bibliothèque Kodi (MariaDB partagée).

## Installation (une fois par box) — par le dépôt de Home Assistant

Home Assistant sert lui-même l'extension et le skin ; ensuite les box se
mettent à jour toutes seules quand l'intégration est mise à jour.

1. Kodi : *Paramètres → Système → Extensions* → activer **Sources inconnues**.
2. *Paramètres → Gestionnaire de fichiers → Ajouter une source* → saisir
   `http://192.168.5.50:8123/api/mediatheque/repo/` → nom **Médiathèque**.
3. *Extensions → Installer depuis un fichier zip → Médiathèque →*
   `repository.mediatheque-….zip`.
4. *Extensions → Installer depuis un dépôt → Dépôt Médiathèque* :
   - *Extensions vidéo → Médiathèque* → **Installer** (ou **Mettre à jour**) ;
   - *Apparence → Skin → Médiathèque* → **Installer** (facultatif).
   Installer depuis le dépôt (même par-dessus une version installée depuis un
   zip) permet à Kodi de suivre les nouvelles versions de ce dépôt.

## Association à Home Assistant (sans jeton)

Au premier lancement (ou *Réglages de l'extension → Associer à Home
Assistant*), la box affiche un **code à 6 chiffres**. Dans Home Assistant :
*Paramètres → Appareils et services → Médiathèque → Configurer → Associer une
box Kodi*, saisir le code (une notification le rappelle aussi). La box reçoit
sa propre clé ; *Configurer → Box Kodi associées* permet de lui retirer
l'accès.

L'ancien jeton d'accès longue durée reste accepté (réglages, niveau Expert).

## Réglages de cette box

Menu *Réglages de cette box* (dernière entrée de l'extension) ou réglages de
l'extension → *Cette box* :

- **Rangées « À voir » de l'accueil** : une rangée par personne, les unes
  sous les autres ; automatique = toutes les listes non vides, ou au choix.
- **Rangées « Nouveautés » de l'accueil** : toutes les catégories, ou au choix.
- **Bouton « À voir » de la fiche** : la liste à laquelle il ajoute un titre.
- **Catégories affichées** : limiter la box à certaines catégories (ex.
  Enfants et Films sur KODI-AMIS) — menus, recherche, rangées et sagas.
- **Fiche avant la lecture** (oui par défaut).
- **Installer « Up Next »** : l'extension officielle qui propose l'épisode
  suivant avec un compte à rebours. Les épisodes de la bibliothèque Kodi sont
  gérés par Up Next ; pour les autres, l'extension lui indique l'épisode
  suivant.

## Fiche Médiathèque

Fond, affiche, logo, résumé, année, durée, genres, note, 4K/HDR/audio, et :
**Lire / Reprendre** (série : l'épisode en cours ou le suivant non vu),
**Depuis le début**, **Bande-annonce** (fichier `…-trailer.mkv`,
`trailer.mp4` ou dossier `Trailers` / `Bandes-annonces` à côté du film),
**Épisodes**, **Ajouter à / Retirer de « À voir »** en un clic, les autres
films de la **saga**, la **distribution** (un nom → sa filmographie).

## Menu

| Entrée | Contenu |
|---|---|
| Continuer | Films commencés et prochain épisode des séries en cours |
| Dernières nouveautés | Une entrée par catégorie, triée par date d'ajout |
| À voir | Les listes de chaque utilisateur Home Assistant |
| Au hasard | Tirage avec critères, comme dans Home Assistant : catégorie, genre, acteur ou réalisateur, durée, période, note, non vus ; nombre de titres possibles, « Un autre », fiche du titre tiré |
| Films, Séries, Enfants… | Tous, nouveautés, non vus, mieux notés, au hasard, genres, par année |
| Rechercher | Titre, acteur, réalisateur, genre, partout, saga |
| Sagas / Filmographies | Films d'une saga ; titres d'un acteur ou d'un réalisateur |
| Réglages de cette box | Association, liste « À voir », catégories, fiche |

## Skin « Médiathèque » et widgets

Le skin `skin.mediatheque` (même dépôt) reprend le look du panneau Home
Assistant et affiche les rangées sur l'accueil. Pour un autre skin, chaque
liste est une adresse `plugin://` utilisable en widget (ajouter `&widget=1`) :

```
plugin://plugin.video.mediatheque/?mode=continue&widget=1
plugin://plugin.video.mediatheque/?mode=items&category=Films&sort=added&limit=30&widget=1
plugin://plugin.video.mediatheque/?mode=items&watchlist=me&widget=1
plugin://plugin.video.mediatheque/?mode=items&kind=video&sort=random&unseen=1&limit=20&widget=1
```

## Lecture

Le titre est cherché dans la bibliothèque Kodi de la box (nom de fichier +
chemin) : lecture de ce fichier avec son id → reprise et « vu » partagés. Sinon
le chemin vient d'un fichier de la bibliothèque, des sources de la box, puis du
réglage **Chemin du partage dans Kodi** (`smb://NAS-KODI/multimedia/`).

## Dépannage

- *Cette box n'est pas encore associée / n'est plus associée* : relancer
  l'association.
- *API introuvable* : intégration antérieure à 1.11.0 (mettre à jour, redémarrer HA).
- Journal Kodi : lignes `[plugin.video.mediatheque]`.
