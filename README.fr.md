# Médiathèque – les films de ton NAS dans Home Assistant

*[English version](README.md)*

Médiathèque transforme les films, séries, concerts et albums rangés sur ton NAS en un
catalogue consultable dans Home Assistant : affiches, résumés, acteurs, saisons et
épisodes, infos techniques. Si tu as Kodi, la lecture se lance en un geste dans la pièce
de ton choix.

L'intégration lit les fichiers que Kodi ou tinyMediaManager (ou Jellyfin / Emby avec
l'enregistrement des NFO activé) écrivent déjà à côté des médias (`.nfo`, `poster.jpg`,
`fanart.jpg`…). Rien n'est envoyé sur Internet, aucune clé d'API n'est nécessaire.

![Fiche d'une série](docs/show-fr.png)

## Fonctions

- **Page d'accueil avec les dernières nouveautés**, une rangée d'affiches par catégorie.
- **Panneau dans la barre latérale et carte de tableau de bord** avec recherche (titre,
  acteur, réalisateur, genre, année), filtres (catégorie, dossier, genre, durée, qualité),
  tri, affichage en grille ou en liste.
- **Fiche détaillée** : affiche, fond, résumé, acteurs et réalisateur (un clic affiche la
  filmographie), sagas dans l'ordre de sortie, saisons et épisodes, infos techniques
  (4K, HDR, Dolby Vision, DTS, Atmos…), emplacement du fichier avec bouton « Copier ».
- **Lecture sur Kodi** : choix de la pièce, allumage des appareils par ton propre script,
  attente de Kodi, puis lecture du film ou de l'épisode, avec reprise là où tu t'étais arrêté.
- **Vu / en cours** lus dans la bibliothèque Kodi : badges, barres de progression,
  « Continuer », « Épisode suivant », remise à zéro, marquer vu / non vu.
- **Listes « À voir »**, une par utilisateur Home Assistant.
- **Au hasard** avec critères : catégorie, genre, acteur, durée, période, note, non vus.
- **Entretien** : doublons, épisodes manquants, éléments sans `.nfo` ou sans affiche,
  place occupée par catégorie.
- **Mise à jour automatique** : les nouveaux dossiers sont détectés toutes les 10 minutes
  (seuls les dossiers modifiés sont relus), avec l'événement `mediatheque_new_media`.
- **Français et anglais**, selon la langue de Home Assistant.

## Prérequis

- Home Assistant 2026.1 ou plus récent (développé et testé sur 2026.11, Home Assistant OS).
- Le partage du NAS monté dans Home Assistant : **Paramètres → Système → Stockage →
  Ajouter un stockage réseau**, utilisation **Média**. Il apparaît alors dans `/media/<nom>`.
- Des médias rangés à la manière de Kodi : un dossier par film ou série avec son `.nfo`.
- Facultatif : l'intégration [Kodi](https://www.home-assistant.io/integrations/kodi/)
  pour la lecture et l'état vu / en cours.

## Installation

### Marketplace (Home Assistant 2026.11+) ou HACS

[![Open in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Patslayer1072&repository=ha-mediatheque&category=integration)

1. **Paramètres → Marketplace**, rechercher **Médiathèque** (avec HACS : ouvrir HACS et le
   rechercher), ou utiliser le bouton ci-dessus.
2. L'installer, puis redémarrer Home Assistant.

S'il n'apparaît pas dans la recherche, ajouter le dépôt soi-même : **Paramètres →
Marketplace → Ajouter depuis un lien** (ou HACS → ⋮ → Dépôts personnalisés), coller
`https://github.com/Patslayer1072/ha-mediatheque`, type *Intégration*.

### À la main

Copier `custom_components/mediatheque` dans `/config/custom_components/` et redémarrer.

### Configuration

**Paramètres → Appareils et services → Ajouter une intégration → Médiathèque**, puis
choisir le dossier des médias (par ex. `/media/mon-nas`). Le premier scan tourne en
arrière-plan : quelques minutes pour plusieurs milliers d'éléments.

## Options

| Option | Rôle |
| --- | --- |
| Dossiers à ignorer | Dossiers (ou sous-dossiers comme `Musique/Archives`) à ne pas indexer. |
| Barre latérale | Affiche le panneau dans la barre latérale. |
| Chemin réseau | Affiché sur la fiche pour ouvrir le dossier depuis l'ordinateur, ex. `\\MON-NAS\media` ou `M:`. |
| Lecteurs Kodi | Lecteurs proposés pour « Lire sur… ». |
| Lecteur par défaut | Pièce proposée par défaut (chaque navigateur peut en choisir une autre). |
| Utilisateurs des listes « À voir » | Vide = tous les utilisateurs. |
| Ordre des catégories | Noms séparés par des virgules, dans l'ordre des filtres. Vide = Films et Séries d'abord, Musique à la fin. |
| Inclure l'index dans les sauvegardes | Désactivé (recommandé), voir [Sauvegardes](#sauvegardes). |
| Catégorie · *dossier* | Une ligne par dossier de premier niveau pour regrouper ses éléments sous une catégorie (ex. `Enfants`, `Concerts`). *Automatique* = Films, Séries ou Musique selon le type. |

Le même menu propose aussi **Associer une box Kodi**, **Box Kodi associées** (retirer une
box) et **Régénérer la clé des images**.

### Clé des images

Les affiches et fonds sont servis avec une clé incluse dans leur adresse (une balise image
ne peut pas envoyer d'identifiants). Le panneau, le navigateur multimédia et les box Kodi
associées la reçoivent automatiquement. **Régénérer la clé des images** la remplace : toutes
les adresses d'images données avant ne fonctionnent plus, et le panneau et les box passent
d'eux-mêmes à la nouvelle. La clé est aussi régénérée automatiquement quand une box Kodi est
retirée.

## Lecture sur Kodi

Quand tu appuies sur **▶ Lire**, Médiathèque lance le script de préparation de la pièce
s'il existe, attend que Kodi réponde, cherche le fichier dans la bibliothèque Kodi (pour
garder la reprise et l'état vu) ou à défaut dans ses sources, puis lance la lecture.

Le partage du NAS doit aussi être visible par Kodi (même NAS, n'importe quel protocole).

### Choisir les lecteurs

**Paramètres → Appareils et services → Médiathèque → Configurer** :

- **Lecteurs Kodi** – les pièces proposées quand tu appuies sur **▶ Lire** ;
- **Lecteur par défaut** – la pièce proposée en premier (chaque navigateur peut en
  choisir une autre et s'en souvient).

### Script de préparation (facultatif)

Le script de préparation est lancé juste avant la lecture pour allumer ce dont la pièce
a besoin : TV, ampli, choix de l'entrée, réveil de la box Kodi (Wake-on-LAN), lumières…
Sans script, Médiathèque attend simplement que Kodi réponde.

**Son nom indique à Médiathèque à quelle pièce il appartient :**
`script.mediatheque_avant_` suivi de la fin du nom de l'entité Kodi
(`script.mediatheque_before_…` fonctionne aussi).

| Lecteur Kodi | Script |
| --- | --- |
| `media_player.kodi_salon` | `script.mediatheque_avant_kodi_salon` |
| `media_player.kodi_chambre` | `script.mediatheque_avant_kodi_chambre` |

**Pour le créer :**

1. **Paramètres → Automatisations et scènes → Scripts → + Créer un script → Créer un
   nouveau script**.
2. ⋮ (en haut à droite) → **Modifier en YAML**, colle l'exemple ci-dessous et adapte les
   entités, l'adresse MAC et l'entrée de l'ampli.
3. **Enregistrer**. Dans la fenêtre, ouvre les paramètres avancés et mets comme
   **identifiant d'entité** le nom du tableau (ex. `script.mediatheque_avant_kodi_salon`).
4. Teste-le avec **⋮ → Exécuter** avant d'essayer depuis Médiathèque.

Pour le modifier ensuite : **Paramètres → Automatisations et scènes → Scripts**, puis clic
sur le script. L'éditeur visuel fonctionne aussi.

**Cases à cocher.** Chaque **champ booléen** du script devient une case à cocher affichée
avant la lecture (« Quels appareils faut-il allumer ? ») quand la box Kodi est éteinte. Le
choix est mémorisé par lecteur et transmis au script. Ajoute un champ, une case apparaît ;
sans champ, aucune question n'est posée.

**Exemple** (TV + ampli + box Kodi) :

```yaml
alias: Médiathèque – préparer le salon
mode: single
fields:
  tv:
    name: TV
    default: true
    selector: { boolean: {} }
  ampli:
    name: Ampli
    default: true
    selector: { boolean: {} }
  box:
    name: Box Kodi (Wake-on-LAN)
    default: true
    selector: { boolean: {} }
variables:
  on_tv: "{{ tv | default(true) | bool }}"
  on_ampli: "{{ ampli | default(true) | bool }}"
  on_box: "{{ box | default(true) | bool }}"
sequence:
  - parallel:
      - if: "{{ on_tv }}"
        then:
          - action: media_player.turn_on
            target: { entity_id: media_player.tv_salon }
            continue_on_error: true
      - if: "{{ on_box }}"
        then:
          - action: wake_on_lan.send_magic_packet
            data:
              mac: "AA:BB:CC:DD:EE:FF"
              broadcast_address: 192.168.1.255
      - if: "{{ on_ampli }}"
        then:
          - action: media_player.turn_on
            target: { entity_id: media_player.ampli_salon }
            continue_on_error: true
          - wait_template: "{{ not is_state('media_player.ampli_salon', 'off') }}"
            timeout: "00:00:20"
            continue_on_timeout: true
          - action: media_player.select_source
            target: { entity_id: media_player.ampli_salon }
            data: { source: "Media Center" }
            continue_on_error: true
```

Un script plus simple, pour une pièce où il suffit de réveiller la box (la TV s'allume à
la main) :

```yaml
alias: Médiathèque – préparer la chambre
mode: single
sequence:
  - action: wake_on_lan.send_magic_packet
    data:
      mac: "AA:BB:CC:DD:EE:01"
      broadcast_address: 192.168.1.255
```

**Le Wake-on-LAN** demande :

- l'intégration [Wake on LAN](https://www.home-assistant.io/integrations/wake_on_lan/)
  (Paramètres → Appareils et services → Ajouter une intégration → Wake on LAN) ;
- le Wake-on-LAN activé dans la box (LibreELEC : *Paramètres → LibreELEC → Réseau →
  Wake-on-LAN*), puis la box éteinte depuis le menu d'arrêt de Kodi ;
- l'adresse MAC de la box : Kodi → *Paramètres → Informations système → Réseau* ;
- `broadcast_address` = ton réseau terminé par `.255` (ex. `192.168.1.255`). Home
  Assistant doit être sur le même réseau que la box.

### État vu / en cours

L'état vu / en cours est lu dans la bibliothèque du premier Kodi allumé (toutes les
15 minutes et 20 secondes après l'arrêt d'une lecture). Une bibliothèque partagée
MySQL/MariaDB donne le même état sur toutes les box.

## Extension Kodi

L'extension **Médiathèque pour Kodi** (`plugin.video.mediatheque`, zip à installer
avec *Installer depuis un fichier zip*) affiche le catalogue dans l'interface de
Kodi et lit sur la box elle-même, avec la reprise et l'état vu de la bibliothèque
Kodi. Elle utilise l'API HTTP `/api/mediatheque/kodi/…` ; chaque box s'**associe par un code** à
valider dans *Configurer → Associer une box Kodi* (accès révocable dans *Box Kodi associées*).

Home Assistant sert aussi un **dépôt Kodi** (`http://<HA>:8123/api/mediatheque/repo/`) avec
l'extension et le skin « Médiathèque » : ajouté une fois comme source dans Kodi, il met les box
à jour automatiquement à chaque nouvelle version de l'intégration. Détails dans le README de
l'extension.


## Carte

```yaml
type: custom:mediatheque-card
height: 600px
kind: movie            # movie | show | album
# category: Enfants
# hide_filters: true
```

## Services et événement

- `mediatheque.check` : cherche les nouveautés (automatique toutes les 10 minutes).
- `mediatheque.scan` : rescanne tout ou un dossier (`path: "Séries/Breaking Bad"`), `full: true` pour tout relire.
- `mediatheque.play` : lance un élément sur un Kodi.
- Événement `mediatheque_new_media` : `title`, `kind`, `section`, `year`, `image`, `new_episodes`, `is_new`.
  `image` est une adresse d'affiche signée par Home Assistant, valable 24 heures (sans la clé
  des images) : elle peut être envoyée dans une notification.

## Sauvegardes

L'index du catalogue peut peser plusieurs dizaines de Mo et se reconstruit à tout moment
par un scan. Il est donc gardé dans `<config>/.cache/mediatheque`, que Home Assistant OS
exclut de ses sauvegardes, avec les miniatures des affiches. Après une restauration, la
médiathèque est simplement rescannée. Les listes « À voir », l'état vu / en cours et le
la clé des images restent dans `.storage` et sont sauvegardés.

## Licence

[MIT](LICENSE)
