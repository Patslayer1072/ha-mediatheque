/* Médiathèque NAS – sidebar panel and dashboard card (no dependencies). */
(() => {
  if (customElements.get("mediatheque-panel")) return;

  /* ---------- Language: French or English, from Home Assistant ---------- */
  let LANG = "en";
  let LOCALE = "en";
  let collator = new Intl.Collator("en", { numeric: true, sensitivity: "base" });
  const setLanguage = (hass) => {
    const l = hass?.locale?.language || hass?.language || navigator.language || "en";
    if (l === LOCALE) return;
    LOCALE = l;
    LANG = l.toLowerCase().startsWith("fr") ? "fr" : "en";
    collator = new Intl.Collator(LOCALE, { numeric: true, sensitivity: "base" });
  };
  // English text of each French string ({x} = placeholder).
  const EN = {
      "Médiathèque": "Media library",
      "Titre, acteur, réalisateur, genre, année…": "Title, actor, director, genre, year…",
      "Effacer": "Clear",
      "Tous les dossiers": "All folders",
      "Tous les genres": "All genres",
      "Toutes durées": "Any length",
      "Toutes qualités": "Any quality",
      "Titre A→Z": "Title A→Z",
      "Année (récent)": "Year (newest)",
      "Année (ancien)": "Year (oldest)",
      "Note": "Rating",
      "Ajouts récents": "Recently added",
      "Affichage grille / liste": "Grid / list view",
      "Au hasard, avec critères": "Random pick, with criteria",
      "Afficher en grille": "Show as grid",
      "Afficher en liste": "Show as list",
      "Chargement de la médiathèque…": "Loading the library…",
      "Impossible de charger la médiathèque : {e}": "Could not load the library: {e}",
      "★ À voir": "★ To watch",
      "▶ Continuer": "▶ Continue",
      "Tout": "All",
      "Filtrer sur ce genre": "Filter on this genre",
      "Filmographie": "Filmography",
      "{n} saison": "{n} season",
      "{n} saisons": "{n} seasons",
      "reste {t}": "{t} left",
      "{n} ép.": "{n} ep.",
      "À voir": "To watch",
      "{n} piste": "{n} track",
      "{n} pistes": "{n} tracks",
      "{n} épisode": "{n} episode",
      "{n} épisodes": "{n} episodes",
      "Choisis une catégorie ci-dessus<br>ou tape une recherche.": "Pick a category above<br>or type a search.",
      "Aucun résultat pour {q}.": "No results for {q}.",
      "Aucun résultat.": "No results.",
      "La médiathèque est vide pour l'instant.": "The library is empty for now.",
      "Le premier scan est en cours…": "The first scan is running…",
      "{n} élément dans la médiathèque": "{n} item in the library",
      "{n} éléments dans la médiathèque": "{n} items in the library",
      "{n} élément": "{n} item",
      "{n} éléments": "{n} items",
      "scan en cours…": "scanning…",
      "({n} dossiers lus)": "({n} folders read)",
      "vérifié {when}": "checked {when}",
      "à l'instant": "just now",
      "il y a {n} min": "{n} min ago",
      "à {t}": "at {t}",
      "le {d}": "on {d}",
      "Ne relit que les dossiers modifiés": "Only reads folders that changed",
      "Chercher les nouveautés": "Look for new media",
      "Doublons, épisodes manquants, fichiers sans .nfo, place occupée": "Duplicates, missing episodes, files without .nfo, disk usage",
      "Entretien": "Maintenance",
      "Relit tout le dossier": "Reads the whole folder again",
      "Rescanner {x}": "Rescan {x}",
      "« {x} »": "“{x}”",
      "Liste de": "List of",
      "(moi)": "(me)",
      "Recherche des nouveautés…": "Looking for new media…",
      "Rescan de {x}…": "Rescanning {x}…",
      "Erreur : {e}": "Error: {e}",
      "Réalisation": "Director",
      "Avec": "With",
      "Saga": "Collection",
      "Studio": "Studio",
      "{n} film dans la médiathèque": "{n} movie in the library",
      "{n} films dans la médiathèque": "{n} movies in the library",
      "Pistes": "Tracks",
      "Retour": "Back",
      "Relire ce dossier sur le NAS": "Read this folder again",
      "Changer de pièce": "Change room",
      "sur {room}": "on {room}",
      "Taille": "Size",
      "Infos techniques": "Technical details",
      "Vidéo": "Video",
      "Audio": "Audio",
      "Sous-titres": "Subtitles",
      "Source": "Source",
      "{n} fichiers": "{n} files",
      "Emplacement": "Location",
      "Copier": "Copy",
      "Chemin copié – colle-le dans l'Explorateur": "Path copied – paste it in your file manager",
      "Spéciaux": "Specials",
      "Saison {n}": "Season {n}",
      "Épisode {n}": "Episode {n}",
      "Lire cet épisode": "Play this episode",
      "Vu / non vu / remettre à zéro": "Watched / unwatched / reset",
      "Vu": "Watched",
      "Tout vu": "All watched",
      "✓ vu": "✓ watched",
      "✓ tout vu": "✓ all watched",
      "En cours : {p} sur {t}": "In progress: {p} of {t}",
      "✓ Vu le {d}": "✓ Watched on {d}",
      "✓ Vu": "✓ Watched",
      "✓ Tout vu": "✓ All watched",
      "{n} épisode vu sur {total}": "{n} episode watched of {total}",
      "{n} épisodes vus sur {total}": "{n} episodes watched of {total}",
      "↺ Remettre à zéro": "↺ Reset",
      "✓ Marquer comme vu": "✓ Mark as watched",
      "Marquer comme non vu": "Mark as unwatched",
      "Remis à zéro": "Reset",
      "Marqué comme vu": "Marked as watched",
      "Marqué comme non vu": "Marked as unwatched",
      "Impossible : {e}": "Failed: {e}",
      "Épisode": "Episode",
      "Déjà vu": "Already watched",
      "Annuler": "Cancel",
      "▶ Reprendre à {t}": "▶ Resume at {t}",
      "▶ Lire": "▶ Play",
      "▶ Épisode suivant · {x}": "▶ Next episode · {x}",
      "▶ Lire le 1er épisode": "▶ Play the first episode",
      "Rien à tirer au sort avec ces filtres": "Nothing to pick with these filters",
      "(déjà vu)": "(already watched)",
      "Au hasard": "Random pick",
      "Fermer": "Close",
      "Catégorie": "Category",
      "Films et séries": "Movies and TV shows",
      "Genre": "Genre",
      "Acteur ou réalisateur": "Actor or director",
      "Durée": "Length",
      "Peu importe": "Any",
      "Période": "Period",
      "{n} et plus": "{n} and up",
      "Seulement ce qui n'a pas encore été vu": "Only what hasn't been watched yet",
      "Tirer au sort": "Pick one",
      "{n} titre possible": "{n} possible title",
      "{n} titres possibles": "{n} possible titles",
      "Aucun titre ne correspond à ces critères.": "No title matches these criteria.",
      "Ouvrir la fiche": "Open details",
      "Un autre": "Another one",
      "Moins de 45 min": "Under 45 min",
      "45 min – 1 h 30": "45 min – 1h 30m",
      "1 h 30 – 2 h": "1h 30m – 2h",
      "2 h – 2 h 30": "2h – 2h 30m",
      "Plus de 2 h 30": "Over 2h 30m",
      "Depuis 2020": "Since 2020",
      "Années 2010": "2010s",
      "Années 2000": "2000s",
      "Années 90": "1990s",
      "Années 80": "1980s",
      "Avant 1980": "Before 1980",
      "Saga : {x}": "Collection: {x}",
      "{n} film, dans l'ordre de sortie": "{n} movie, in release order",
      "{n} films, dans l'ordre de sortie": "{n} movies, in release order",
      "Avec ou réalisé par {x}": "Starring or directed by {x}",
      "{n} titre dans la médiathèque": "{n} title in the library",
      "{n} titres dans la médiathèque": "{n} titles in the library",
      "▶ Prochain non vu": "▶ Next unwatched",
      "… et {n} autres": "… and {n} more",
      "Entretien de la médiathèque": "Library maintenance",
      "{x} au total": "{x} in total",
      "Place occupée": "Disk usage",
      "Doublons": "Duplicates",
      "Aucun doublon.": "No duplicates.",
      "Épisodes manquants": "Missing episodes",
      "Aucune saison incomplète.": "No incomplete season.",
      "Sans fichier .nfo": "Without .nfo file",
      "Tout a son .nfo.": "Everything has its .nfo.",
      "Sans affiche": "Without poster",
      "Tout a son affiche.": "Everything has a poster.",
      "Retirer de la liste À voir": "Remove from the To watch list",
      "Ajouter à la liste À voir": "Add to the To watch list",
      "Retirer de la liste À voir de {u}": "Remove from {u}'s To watch list",
      "Ajouter à la liste À voir de {u}": "Add to {u}'s To watch list",
      "★ Dans « À voir »": "★ In “To watch”",
      "☆ À voir": "☆ To watch",
      "Ajouté à « À voir »": "Added to “To watch”",
      "Ajouté à « À voir » de {u}": "Added to {u}'s “To watch”",
      "Retiré de « À voir »": "Removed from “To watch”",
      "Aucun lecteur Kodi configuré (options de l'intégration)": "No Kodi player configured (integration options)",
      "Lire sur quelle pièce ?": "Play in which room?",
      "Allumage de {x}… la lecture démarrera dès que Kodi répond": "Turning on {x}… playback starts as soon as Kodi answers",
      "Lancement sur {x}…": "Starting on {x}…",
      "▶ {t} sur {p}": "▶ {t} on {p}",
      "Lecture impossible : {e}": "Playback failed: {e}",
      "Allumer {x}": "Turn on {x}",
      "Quels appareils faut-il allumer ?": "Which devices should be turned on?",
      "▶ Lancer la lecture": "▶ Start playback",
      "par défaut": "default",
      "prêt": "ready",
      "sera allumé": "will be turned on",
      "éteint": "off",
      "Indéterminée": "Undetermined",
      "Go": "GB",
    "Dernières nouveautés": "Latest additions",
    "Tout voir": "See all",
    "Aujourd'hui": "Today",
    "Hier": "Yesterday",
    "Il y a {n} jours": "{n} days ago",
    "Saisons": "Seasons",
    "En cours": "In progress",
      "Mo": "MB"
  };
  /** Translate a French UI string (identity in French). */
  const tr = (fr, vars) => {
    let out = LANG === "fr" ? fr : (EN[fr] ?? fr);
    if (vars) out = out.replace(/\{(\w+)\}/g, (m, k) => (vars[k] ?? m));
    return out;
  };
  /** Singular / plural (French: 0 and 1 are singular). */
  const trn = (n, one, many, vars) =>
    tr((LANG === "fr" ? n > 1 : n !== 1) ? many : one, { n: fmtNum(n), ...vars });
  const fmtNum = (n) => (typeof n === "number" ? n.toLocaleString(LOCALE) : n);
  const quote = (x) => tr("« {x} »", { x }); // quoted text
  const seasonTitle = (num) => (num === 0 ? tr("Spéciaux") : tr("Saison {n}", { n: num }));
  const PAGE = 120;
  const WATCH = "__watch";
  const CONTINUE = "__continue";

  const norm = (s) =>
    (s || "")
      .toString()
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase();

  const esc = (s) =>
    (s ?? "")
      .toString()
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");


  const fmtHM = (h, m) => (LANG === "fr" ? `${h} h ${String(m).padStart(2, "0")}` : `${h}h ${String(m).padStart(2, "0")}m`);
  /** When an item was added (folder date, in seconds): today, yesterday, n days ago, or the date. */
  const fmtAdded = (sec) => {
    const d = new Date(sec * 1000);
    const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
    const days = Math.round((day(new Date()) - day(d)) / 86400000);
    if (days <= 0) return tr("Aujourd'hui");
    if (days === 1) return tr("Hier");
    if (days < 7) return tr("Il y a {n} jours", { n: days });
    const sameYear = d.getFullYear() === new Date().getFullYear();
    return d.toLocaleDateString(LOCALE, sameYear ? { day: "numeric", month: "short" } : { day: "numeric", month: "short", year: "numeric" });
  };
  const fmtRuntime = (min) => {
    if (!min) return "";
    const h = Math.floor(min / 60);
    const m = min % 60;
    return h ? fmtHM(h, m) : `${m} min`;
  };

  const fmtClock = (sec) => {
    const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60);
    return h ? fmtHM(h, m) : `${m} min`;
  };

  const fmtDate = (iso) => {
    if (!iso) return "";
    const d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleDateString(LOCALE, { day: "numeric", month: "long", year: "numeric" });
  };

  const fmtWhen = (iso) => {
    const d = new Date(iso);
    if (isNaN(d)) return "";
    const min = Math.round((Date.now() - d) / 60000);
    if (min < 1) return tr("à l'instant");
    if (min < 60) return tr("il y a {n} min", { n: min });
    if (min < 24 * 60) return tr("à {t}", { t: d.toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" }) });
    return tr("le {d}", { d: fmtDate(iso) });
  };

  // ISO 639-2 (3 letters, as in .nfo files) -> 639-1, for Intl.DisplayNames.
  const ISO3 = {
    fra: "fr", fre: "fr", eng: "en", ger: "de", deu: "de", ita: "it", spa: "es", jpn: "ja", por: "pt", nld: "nl",
    dut: "nl", swe: "sv", nor: "no", dan: "da", fin: "fi", rus: "ru", chi: "zh", zho: "zh", kor: "ko", ara: "ar",
    pol: "pl", tur: "tr", heb: "he", hin: "hi", ces: "cs", cze: "cs", hun: "hu", gre: "el", ell: "el", tha: "th",
  };
  const lang = (code) => {
    const c = (code || "").toLowerCase();
    if (!c) return "";
    if (c === "und") return tr("Indéterminée");
    try {
      const name = new Intl.DisplayNames([LOCALE], { type: "language" }).of(ISO3[c] || c);
      return name ? name.charAt(0).toLocaleUpperCase(LOCALE) + name.slice(1) : code;
    } catch (e) { return code; }
  };

  const fmtSize = (bytes) => {
    if (!bytes) return "";
    const gb = bytes / 1024 ** 3;
    return gb >= 1 ? `${gb.toLocaleString(LOCALE, { maximumFractionDigits: gb >= 100 ? 0 : 1 })} ${tr("Go")}`
      : `${Math.round(bytes / 1024 ** 2).toLocaleString(LOCALE)} ${tr("Mo")}`;
  };

  // Text badges in the style of the formats (no trademarked logos).
  const BADGE_CLASS = {
    "4K": "q-4k", "1080p": "q-hd", "720p": "q-hd", SD: "q-sd", HDR: "q-hdr", "Dolby Vision": "q-dv",
    Atmos: "q-atmos", DTS: "q-dts", TrueHD: "q-dolby", "DD+": "q-dolby", "3D": "q-sd", FLAC: "q-flac",
  };
  const badge = (tag, cls = "") => `<span class="q ${BADGE_CLASS[tag] || cls || "q-sd"}">${esc(tag)}</span>`;
  const QUALITY_ORDER = ["4K", "1080p", "720p", "SD", "Dolby Vision", "HDR", "Atmos", "DTS", "TrueHD", "DD+", "3D", "FLAC", "MP3"];

  // Duration steps (minutes) shared by the toolbar filter and the random draw.
  const DURATIONS = [
    { id: "d45", label: "Moins de 45 min", min: 0, max: 45 },
    { id: "d90", label: "45 min – 1 h 30", min: 45, max: 90 },
    { id: "d120", label: "1 h 30 – 2 h", min: 90, max: 120 },
    { id: "d150", label: "2 h – 2 h 30", min: 120, max: 150 },
    { id: "d999", label: "Plus de 2 h 30", min: 150, max: 1e9 },
  ];
  const inDuration = (it, id) => {
    if (!id) return true;
    const d = DURATIONS.find((x) => x.id === id);
    return !!(d && it.runtime && it.runtime >= d.min && it.runtime < d.max);
  };
  const PERIODS = [
    { id: "p2020", label: "Depuis 2020", min: 2020, max: 9999 },
    { id: "p2010", label: "Années 2010", min: 2010, max: 2020 },
    { id: "p2000", label: "Années 2000", min: 2000, max: 2010 },
    { id: "p1990", label: "Années 90", min: 1990, max: 2000 },
    { id: "p1980", label: "Années 80", min: 1980, max: 1990 },
    { id: "p0", label: "Avant 1980", min: 0, max: 1980 },
  ];
  const inPeriod = (it, id) => {
    if (!id) return true;
    const p = PERIODS.find((x) => x.id === id);
    return !!(p && it.year && it.year >= p.min && it.year < p.max);
  };

  const initials = (title) =>
    esc(
      (title || "?")
        .split(/\s+/)
        .filter(Boolean)
        .slice(0, 2)
        .map((w) => w[0])
        .join("")
        .toUpperCase()
    );

  const STYLE = `
  :host { display:block; height:100%; color:var(--primary-text-color); font-family:var(--paper-font-body1_-_font-family, inherit); }
  * { box-sizing:border-box; }
  .wrap { display:flex; flex-direction:column; height:100%; background:var(--primary-background-color); }
  :host([card]) .wrap { background:transparent; }
  header.top { display:flex; align-items:center; gap:8px; height:var(--header-height,56px); padding:0 12px;
    background:var(--app-header-background-color, var(--primary-color)); color:var(--app-header-text-color, #fff);
    border-bottom:var(--app-header-border-bottom, none); flex:none; }
  header.top .title { font-size:20px; flex:1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  :host([card]) header.top { display:none; }
  .toolbar { display:flex; flex-wrap:wrap; gap:8px; align-items:center; padding:12px 16px 4px; flex:none; }
  .search { flex:1 1 260px; display:flex; align-items:center; gap:6px; background:var(--card-background-color);
    border:1px solid var(--divider-color); border-radius:24px; padding:0 14px; height:40px; }
  .search input { flex:1; border:none; outline:none; background:transparent; color:var(--primary-text-color); font-size:15px; min-width:0; }
  .search .clear { cursor:pointer; opacity:.6; font-size:18px; border:none; background:none; color:inherit; }
  select { height:40px; border-radius:20px; border:1px solid var(--divider-color); background:var(--card-background-color);
    color:var(--primary-text-color); padding:0 12px; font-size:14px; max-width:220px; }
  .chips { display:flex; gap:6px; flex-wrap:wrap; padding:4px 16px 8px; flex:none; }
  .chip { border:1px solid var(--divider-color); border-radius:16px; padding:5px 12px; cursor:pointer; font-size:13px;
    background:var(--card-background-color); color:var(--primary-text-color); user-select:none; }
  .chip.on { background:var(--primary-color); color:var(--text-primary-color, #fff); border-color:var(--primary-color); }
  .chip .n { opacity:.7; margin-left:4px; font-size:12px; }
  .status { padding:0 16px 6px; font-size:12px; color:var(--secondary-text-color); flex:none; display:flex; gap:12px; align-items:center; }
  .status button { font-size:12px; border:none; background:none; color:var(--primary-color); cursor:pointer; padding:0; }
  .status { flex-wrap:wrap; }
  .scroll { flex:1; overflow:auto; padding:4px 16px 24px; }
  :host([card]) .scroll { max-height:var(--mt-height, 600px); }
  .grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(var(--mt-col,140px), 1fr)); gap:16px 12px; }
  .tile { cursor:pointer; min-width:0; }
  .home { display:block; }
  .nsec { margin:0 0 26px; }
  .nh { display:flex; align-items:baseline; gap:10px; margin:0 0 10px; }
  .nh > span:first-child { font-size:19px; font-weight:600; }
  .nh .nsub { font-size:13px; color:var(--secondary-text-color); }
  .nh .nall { margin-left:auto; border:none; background:none; color:var(--primary-color); cursor:pointer; font-size:14px;
    font-family:inherit; padding:4px 0; white-space:nowrap; }
  .nrow { display:grid; grid-auto-flow:column; grid-auto-columns:var(--mt-col,140px); gap:12px; overflow-x:auto;
    padding-bottom:10px; scroll-snap-type:x proximity; scrollbar-width:thin; }
  .nrow .tile { scroll-snap-align:start; }
  .poster { position:relative; width:100%; aspect-ratio:2/3; border-radius:8px; overflow:hidden;
    background:linear-gradient(135deg, var(--secondary-background-color), var(--divider-color));
    box-shadow:0 1px 3px rgba(0,0,0,.25); display:flex; align-items:center; justify-content:center; transition:transform .15s; }
  .tile.album .poster { aspect-ratio:1/1; }
  .tile:hover .poster { transform:translateY(-3px); box-shadow:0 6px 14px rgba(0,0,0,.35); }
  .poster img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; display:block; }
  .poster .ph { font-size:28px; font-weight:600; opacity:.5; }
  .poster .badge { position:absolute; top:6px; right:6px; background:rgba(0,0,0,.7); color:#fff; font-size:11px; padding:2px 6px; border-radius:10px; }
  .tile .t { font-size:13px; font-weight:500; margin-top:6px; line-height:1.25; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
  .tile .s { font-size:12px; color:var(--secondary-text-color); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .empty { padding:48px 16px; text-align:center; color:var(--secondary-text-color); }
  .grid .empty { grid-column:1 / -1; }
  .empty.welcome { font-size:16px; line-height:1.7; padding-top:72px; }
  .sentinel { height:1px; }
  .sugg { display:flex; gap:6px; flex-wrap:wrap; padding:2px 16px 6px; flex:none; }
  .sugg[hidden] { display:none; }
  .sg { border:1px dashed var(--primary-color); color:var(--primary-color); border-radius:16px; padding:4px 12px; cursor:pointer;
    font-size:13px; background:var(--card-background-color); user-select:none; }
  .sg .n { opacity:.7; margin-left:4px; font-size:12px; }
  .rdlg { position:fixed; inset:0; z-index:20; background:rgba(0,0,0,.55); display:flex; align-items:center; justify-content:center; padding:12px; }
  .rbox { background:var(--card-background-color); color:var(--primary-text-color); border-radius:16px; width:min(520px, 100%);
    max-height:100%; overflow:auto; padding:18px 20px; box-shadow:0 10px 40px rgba(0,0,0,.5); }
  .rbox h2 { margin:0 0 12px; font-size:20px; display:flex; align-items:center; }
  .rbox h2 .x { margin-left:auto; border:none; background:none; color:inherit; font-size:20px; cursor:pointer; opacity:.7; }
  .rgrid { display:grid; grid-template-columns:auto 1fr; gap:8px 12px; align-items:center; }
  .rgrid label { font-size:14px; color:var(--secondary-text-color); }
  .rgrid select, .rgrid input[type=text] { max-width:none; width:100%; }
  .rgrid input[type=text] { height:40px; border-radius:20px; border:1px solid var(--divider-color); background:var(--card-background-color);
    color:var(--primary-text-color); padding:0 14px; font-size:14px; outline:none; }
  .rperson { position:relative; }
  .rperson .plist2 { position:absolute; left:0; right:0; top:42px; z-index:2; background:var(--card-background-color);
    border:1px solid var(--divider-color); border-radius:12px; overflow:hidden; box-shadow:0 6px 18px rgba(0,0,0,.35); }
  .rperson .plist2 div { padding:8px 14px; cursor:pointer; font-size:14px; }
  .rperson .plist2 div:hover { background:var(--secondary-background-color); }
  .rcheck { grid-column:1 / -1; font-size:14px; display:flex; gap:8px; align-items:center; }
  .rcount { margin:12px 0 4px; font-size:13px; color:var(--secondary-text-color); }
  .ractions { display:flex; gap:8px; justify-content:flex-end; margin-top:12px; flex-wrap:wrap; }
  .ractions button { border-radius:20px; padding:9px 18px; font-size:14px; cursor:pointer; border:1px solid var(--divider-color);
    background:var(--card-background-color); color:var(--primary-text-color); }
  .ractions button.main { background:var(--primary-color); color:var(--text-primary-color, #fff); border-color:var(--primary-color); font-weight:600; }
  .ractions button:disabled { opacity:.5; cursor:default; }
  .rpick { display:flex; gap:14px; margin-top:14px; padding-top:14px; border-top:1px solid var(--divider-color); cursor:pointer; }
  .rpick .mini2 { width:90px; flex:none; aspect-ratio:2/3; border-radius:8px; overflow:hidden; position:relative;
    background:linear-gradient(135deg, var(--secondary-background-color), var(--divider-color)); display:flex; align-items:center; justify-content:center; font-weight:600; opacity:.95; }
  .rpick .mini2 img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }
  .rpick .pt { font-size:17px; font-weight:600; }
  .rpick .ps { font-size:13px; color:var(--secondary-text-color); margin-top:4px; line-height:1.5; }

  /* Detail */
  .detail { position:fixed; inset:0; z-index:10; background:var(--primary-background-color); overflow:auto; }
  :host([card]) .detail { position:fixed; }
  .hero { position:relative; min-height:280px; background-size:cover; background-position:center top; }
  .hero::after { content:""; position:absolute; inset:0;
    background:linear-gradient(to bottom, rgba(0,0,0,.35) 0%, rgba(0,0,0,.55) 50%, var(--primary-background-color) 100%); }
  .hero.nofan { background:linear-gradient(135deg, var(--primary-color), var(--secondary-background-color)); }
  .refresh { position:fixed; z-index:12; top:calc(env(safe-area-inset-top, 0px) + 12px); right:calc(env(safe-area-inset-right, 0px) + 12px); width:40px; height:40px; border-radius:50%; border:none;
    background:rgba(0,0,0,.55); color:#fff; font-size:20px; cursor:pointer; line-height:40px; }
  .back { position:fixed; z-index:12; top:calc(env(safe-area-inset-top, 0px) + 12px); left:calc(env(safe-area-inset-left, 0px) + 12px); width:40px; height:40px; border-radius:50%; border:none;
    background:rgba(0,0,0,.55); color:#fff; font-size:22px; cursor:pointer; line-height:40px; }
  .head { position:relative; z-index:1; display:flex; gap:24px; padding:calc(env(safe-area-inset-top, 0px) + 72px) 24px 16px; max-width:1200px; margin:0 auto; align-items:flex-end; }
  .head .poster { width:200px; flex:none; }
  .head.album .poster { aspect-ratio:1/1; width:220px; }
  .meta { color:#fff; text-shadow:0 1px 3px rgba(0,0,0,.7); min-width:0; }
  .meta h1 { margin:0 0 4px; font-size:30px; line-height:1.15; }
  .meta .orig { opacity:.85; font-style:italic; margin-bottom:6px; }
  .meta .line { display:flex; flex-wrap:wrap; gap:6px 14px; font-size:14px; opacity:.95; }
  .meta .logo { max-height:80px; max-width:320px; display:block; margin-bottom:8px; }
  .body { max-width:1200px; margin:0 auto; padding:8px 24px 48px; }
  .tagline { font-style:italic; color:var(--secondary-text-color); margin:4px 0 10px; }
  .plot { font-size:15px; line-height:1.6; max-width:900px; }
  .facts { display:grid; grid-template-columns:max-content 1fr; gap:4px 16px; font-size:14px; margin:16px 0; }
  .facts dt { color:var(--secondary-text-color); }
  .facts dd { margin:0; }
  .genres { display:flex; gap:6px; flex-wrap:wrap; margin:10px 0; }
  .genres span { font-size:12px; border:1px solid var(--divider-color); padding:2px 10px; border-radius:12px; }
  .crumbs { font-size:12px; color:var(--secondary-text-color); margin-bottom:6px; }
  .seasons { display:flex; gap:12px; overflow-x:auto; padding:10px 8px 12px; margin:0 -8px; }
  .season { flex:none; width:110px; cursor:pointer; text-align:center; font-size:13px; opacity:.75; }
  .season.on { opacity:1; font-weight:600; }
  .season.on .poster { outline:3px solid var(--primary-color); outline-offset:2px; }
  .season .poster { margin-bottom:6px; }
  .eps { display:flex; flex-direction:column; gap:10px; }
  .ep { display:flex; gap:14px; background:var(--card-background-color); border-radius:10px; padding:10px; cursor:pointer;
    box-shadow:var(--ha-card-box-shadow, 0 1px 2px rgba(0,0,0,.15)); }
  .epmenu { flex:none; align-self:center; order:4; width:32px; height:38px; border:none; background:none; cursor:pointer;
    color:var(--secondary-text-color); font-size:20px; border-radius:8px; }
  .epmenu:hover { background:var(--secondary-background-color); }
  .stact { display:flex; gap:8px; flex-wrap:wrap; margin-top:8px; }
  .stbtn { border:1px solid rgba(255,255,255,.4); background:rgba(0,0,0,.3); color:inherit; border-radius:16px; padding:5px 12px;
    font-size:12px; cursor:pointer; font-family:inherit; }
  .stbtn:hover { background:rgba(0,0,0,.5); }
  .ep .th { width:180px; flex:none; aspect-ratio:16/9; border-radius:6px; overflow:hidden; background:var(--secondary-background-color);
    display:flex; align-items:center; justify-content:center; color:var(--secondary-text-color); font-size:22px; font-weight:600; position:relative; }
  .ep .th img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }
  .ep .et { font-weight:500; }
  .ep .em { font-size:12px; color:var(--secondary-text-color); margin:2px 0 4px; }
  .ep .ep-plot { font-size:13px; line-height:1.45; color:var(--secondary-text-color); display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
  .ep.open .ep-plot { -webkit-line-clamp:unset; }
  .tracks { list-style:none; padding:0; margin:12px 0; max-width:700px; }
  .tracks li { display:flex; gap:12px; padding:8px 4px; border-bottom:1px solid var(--divider-color); font-size:14px; }
  .tracks .no { width:28px; text-align:right; color:var(--secondary-text-color); flex:none; }
  h2 { font-size:18px; margin:22px 0 4px; }
  .viewbtn { height:40px; width:40px; flex:none; border-radius:20px; border:1px solid var(--divider-color);
    background:var(--card-background-color); color:var(--primary-text-color); cursor:pointer; font-size:18px; line-height:1; }
  .q { display:inline-block; font-size:10.5px; font-weight:700; letter-spacing:.3px; padding:2px 6px; border-radius:4px;
    line-height:1.3; white-space:nowrap; border:1px solid transparent; }
  .q-4k { background:linear-gradient(135deg,#f5c84b,#d99a1e); color:#2b1d00; }
  .q-hd { background:#e8eaf0; color:#1f2430; }
  .q-sd { background:transparent; color:var(--secondary-text-color); border-color:var(--divider-color); }
  .q-hdr { background:linear-gradient(135deg,#ff8a3d,#e8459a); color:#fff; }
  .q-dv { background:#000; color:#fff; border-color:#555; }
  .q-atmos { background:#0c1a2b; color:#7fd3ff; border-color:#2c5a80; }
  .q-dts { background:#2a2f37; color:#ffb03a; border-color:#4a515c; }
  .q-dolby { background:#1d1d1f; color:#e6e6e6; border-color:#444; }
  .q-flac { background:#1e4f45; color:#c6f5e9; }
  .poster .qb { position:absolute; left:6px; bottom:6px; display:flex; gap:3px; }
  .list { display:flex; flex-direction:column; gap:2px; }
  .row { display:flex; gap:12px; align-items:center; padding:6px 8px; border-radius:8px; cursor:pointer; min-width:0; }
  .row:hover { background:var(--secondary-background-color); }
  .row .mini { width:40px; height:60px; flex:none; border-radius:4px; overflow:hidden; position:relative;
    background:var(--secondary-background-color); display:flex; align-items:center; justify-content:center; font-size:12px;
    color:var(--secondary-text-color); font-weight:600; }
  .row.album .mini { height:40px; }
  .row .mini img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }
  .row .main { flex:1; min-width:0; }
  .row .rt { font-size:14px; font-weight:500; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .row .rt .y { color:var(--secondary-text-color); font-weight:400; }
  .row .rs { font-size:12px; color:var(--secondary-text-color); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .row .rq { display:flex; gap:4px; flex:none; }
  .row .rr { width:88px; text-align:right; font-size:12px; color:var(--secondary-text-color); flex:none; }
  .tech { display:grid; grid-template-columns:max-content 1fr; gap:6px 16px; font-size:14px; margin:6px 0 16px; align-items:center; }
  .tech dt { color:var(--secondary-text-color); }
  .tech dd { margin:0; display:flex; flex-wrap:wrap; gap:4px 10px; align-items:center; }
  .techbadges { display:flex; flex-wrap:wrap; gap:6px; margin:14px 0 6px; }
  .techbadges .q { font-size:12px; padding:3px 8px; }
  .nas { display:flex; align-items:center; gap:8px; font-family:var(--code-font-family, monospace); font-size:12.5px;
    background:var(--secondary-background-color); border-radius:8px; padding:6px 6px 6px 10px; max-width:900px; margin:4px 0 16px; }
  .nas span { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; user-select:all; }
  .nas button { border:none; border-radius:6px; background:var(--primary-color); color:var(--text-primary-color,#fff);
    padding:5px 10px; cursor:pointer; font-size:12px; font-family:inherit; flex:none; }
  .ep .eq { display:inline-flex; gap:3px; margin-left:6px; vertical-align:1px; }
  .playbtn { margin-top:14px; border:none; border-radius:22px; padding:10px 22px; font-size:15px; font-weight:600; cursor:pointer;
    background:var(--primary-color); color:var(--text-primary-color,#fff); box-shadow:0 2px 8px rgba(0,0,0,.4); font-family:inherit; }
  .ep { position:relative; }
  .playep { flex:none; align-self:center; order:3; margin-left:auto; width:38px; height:38px; border-radius:50%; border:none;
    background:var(--primary-color); color:var(--text-primary-color,#fff); cursor:pointer; font-size:14px; }
  .ep > div:last-child { flex:1; min-width:0; }
  .sheet { position:fixed; inset:0; z-index:20; background:rgba(0,0,0,.55); display:flex; align-items:center; justify-content:center; padding:16px; }
  .sheet-box { background:var(--card-background-color); border-radius:16px; width:100%; max-width:380px; padding:16px;
    box-shadow:0 10px 30px rgba(0,0,0,.5); display:flex; flex-direction:column; gap:6px; }
  .sheet-title { font-weight:600; margin:2px 4px 10px; line-height:1.35; }
  .sheet-item { display:flex; align-items:center; gap:12px; border:none; border-radius:10px; padding:14px 12px; cursor:pointer;
    background:var(--secondary-background-color); color:var(--primary-text-color); font-size:15px; text-align:left; font-family:inherit; }
  .sheet-item:hover { filter:brightness(1.15); }
  .sheet-item .pn { flex:1; }
  .sheet-item .ps { font-size:12px; color:var(--secondary-text-color); }
  .dot { width:10px; height:10px; border-radius:50%; background:#777; flex:none; }
  .dot.on { background:#3ecf6e; }
  .sheet-item.cur { outline:2px solid var(--primary-color); }
  .prep { display:flex; align-items:center; gap:12px; border-radius:10px; padding:12px; cursor:pointer;
    background:var(--secondary-background-color); font-size:15px; }
  .prep input { width:20px; height:20px; accent-color:var(--primary-color); flex:none; margin:0; }
  .prep > span { display:flex; flex-direction:column; gap:2px; }
  .prep .ps { font-size:12px; color:var(--secondary-text-color); }
  .sheet-go { margin-top:8px; border:none; border-radius:22px; padding:11px; font-size:15px; font-weight:600; cursor:pointer;
    background:var(--primary-color); color:var(--text-primary-color,#fff); font-family:inherit; }
  .sheet-item .def { font-size:11px; color:var(--secondary-text-color); margin-left:6px; }
  .playrow { display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-top:14px; }
  .playrow .playbtn { margin-top:0; }
  .roombtn { border:1px solid rgba(255,255,255,.5); background:rgba(0,0,0,.35); color:#fff; border-radius:18px; padding:7px 14px;
    font-size:13px; cursor:pointer; font-family:inherit; text-shadow:none; }
  .chip.cont { border-color:#3ecf6e; }
  .chip.cont.on { background:#3ecf6e; border-color:#3ecf6e; color:#06240f; }
  .seen { position:absolute; top:5px; right:5px; width:24px; height:24px; border-radius:50%; background:#2e9d55; color:#fff;
    font-size:14px; line-height:24px; text-align:center; font-weight:700; box-shadow:0 1px 3px rgba(0,0,0,.5); }
  .pbar { position:absolute; left:0; right:0; bottom:0; height:4px; background:rgba(0,0,0,.55); }
  .pbar > span { display:block; height:100%; background:#e53935; }
  .pbar.big { height:5px; }
  .pbar.wide { position:relative; display:block; height:5px; border-radius:3px; max-width:320px; margin-top:6px; overflow:hidden; background:rgba(255,255,255,.25); }
  .stline { margin-top:10px; font-size:14px; opacity:.95; }
  .poster .qb { bottom:10px; }
  .epw { position:absolute; top:6px; right:6px; width:22px; height:22px; border-radius:50%; background:#2e9d55; color:#fff; font-size:13px;
    line-height:22px; text-align:center; font-weight:700; }
  .ep.epseen .et { opacity:.75; }
  .randbtn { height:40px; width:40px; flex:none; border-radius:20px; border:1px solid var(--divider-color);
    background:var(--card-background-color); cursor:pointer; font-size:18px; line-height:1; }
  .banner { display:flex; align-items:center; gap:12px; flex-wrap:wrap; padding:10px 14px; margin-bottom:14px; border-radius:10px;
    background:var(--secondary-background-color); font-size:14px; }
  .banner[hidden] { display:none; }
  .banner span { flex:1; min-width:200px; }
  .banner .bplay { border:none; border-radius:16px; padding:7px 14px; background:var(--primary-color); color:var(--text-primary-color,#fff); cursor:pointer; font-family:inherit; }
  .banner .bclose { border:none; background:none; color:var(--secondary-text-color); font-size:18px; cursor:pointer; }
  .plink, .slink { color:var(--primary-color); cursor:pointer; text-decoration:none; }
  .plink:hover, .slink:hover { text-decoration:underline; }
  .muted { color:var(--secondary-text-color); font-size:.9em; font-weight:400; }
  .space { display:flex; flex-direction:column; gap:6px; max-width:760px; }
  .srow { display:grid; grid-template-columns:130px 1fr 150px; gap:10px; align-items:center; font-size:14px; }
  .sbar { height:10px; background:var(--secondary-background-color); border-radius:5px; overflow:hidden; }
  .sbar span { display:block; height:100%; background:var(--primary-color); }
  .sv { color:var(--secondary-text-color); font-size:13px; text-align:right; }
  .plist { display:flex; flex-direction:column; max-width:900px; }
  .pitem { display:flex; gap:12px; padding:7px 6px; border-bottom:1px solid var(--divider-color); cursor:pointer; font-size:14px; }
  .pitem:hover { background:var(--secondary-background-color); }
  .pitem .pt { flex:1; min-width:0; }
  .pitem .pd { color:var(--secondary-text-color); font-size:12.5px; text-align:right; }
  .chip.watch { border-color:#e0a82e; }
  .chip.watch.on { background:#e0a82e; border-color:#e0a82e; color:#1b1300; }
  .wmark { position:absolute; top:5px; left:5px; width:24px; height:24px; border-radius:50%; background:rgba(0,0,0,.65);
    color:#ffcb45; font-size:14px; line-height:24px; text-align:center; }
  .wstar { color:#e0a82e; }
  .watchbtn { margin-top:12px; border:1px solid rgba(255,255,255,.55); background:rgba(0,0,0,.35); color:#fff; border-radius:18px;
    padding:7px 14px; font-size:13px; cursor:pointer; font-family:inherit; text-shadow:none; }
  .watchbtn.on { background:#e0a82e; border-color:#e0a82e; color:#1b1300; font-weight:600; }
  .wluser { display:flex; align-items:center; gap:6px; color:var(--primary-text-color); }
  .wluser select { height:28px; border-radius:14px; font-size:12px; padding:0 8px; }
  .sheet-cancel { border:none; background:none; color:var(--primary-color); padding:10px; cursor:pointer; font-size:14px; font-family:inherit; }
  @media (max-width:700px) {
    .row .rr { display:none; }
    .row .rq .q:nth-child(n+3) { display:none; }
    .head { flex-direction:column; align-items:flex-start; padding-top:calc(env(safe-area-inset-top, 0px) + 76px); }
    .back, .refresh { top:calc(env(safe-area-inset-top, 0px) + 20px); width:44px; height:44px; line-height:44px;
      box-shadow:0 2px 8px rgba(0,0,0,.4); }
    .back { left:calc(env(safe-area-inset-left, 0px) + 14px); }
    .refresh { right:calc(env(safe-area-inset-right, 0px) + 14px); }
    .head .poster { width:140px; }
    .meta h1 { font-size:24px; }
    .ep .th { width:120px; }
    .toolbar, .chips, .status, .scroll { padding-left:10px; padding-right:10px; }
    .grid, .home { --mt-col:105px; gap:12px 8px; }
    .nh .nsub { display:none; }
    .toolbar select { flex:1 1 calc(33% - 8px); min-width:0; max-width:none; font-size:13px; padding:0 6px; height:36px; }
    .search { flex-basis:100%; }
  }`;

  class MediathequeView extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._lib = null;
      this._query = "";
      this._kind = "";
      this._section = "";
      this._genre = "";
      this._duration = "";
      this._sort = "title";
      this._quality = "";
      this._view = "grid";
      try { this._view = localStorage.getItem("mediatheque.view") || "grid"; } catch (e) { /* ignore */ }
      this._shown = PAGE;
      this._detail = null;
      this._season = null;
      this._config = {};
      this._loading = false;
      this._wasScanning = false;
    }

    /* ---------- HA plumbing ---------- */
    set hass(hass) {
      const first = !this._hass;
      setLanguage(hass);
      this._hass = hass;
      if (first) {
        this._renderShell();
        this._load();
      }
      this._watchSensor();
      const menu = this.shadowRoot.querySelector("ha-menu-button");
      if (menu) menu.hass = hass;
    }
    get hass() { return this._hass; }
    set narrow(v) {
      this._narrow = v;
      const menu = this.shadowRoot && this.shadowRoot.querySelector("ha-menu-button");
      if (menu) menu.narrow = v;
    }
    set panel(p) { this._entryId = p?.config?.entry_id; }

    _sensor() {
      if (!this._hass || !this._lib) return null;
      return Object.values(this._hass.states).find(
        (s) => s.attributes && s.attributes.mediatheque_entry_id === this._lib.entry_id
      );
    }

    _watchSensor() {
      const s = this._sensor();
      if (!s) return;
      const rev = s.attributes.revision;
      if (this._rev !== undefined && rev !== undefined && rev !== this._rev) this._load(true);
      this._rev = rev;
      const wrev = s.attributes.watchlist_revision;
      if (this._wl && wrev !== undefined && wrev !== this._wl.revision) this._loadWatchlist(true);
      const krev = s.attributes.kodi_revision;
      if (this._st && krev !== undefined && krev !== this._st.revision) this._loadStatus(true);
      if (s !== this._lastSensor) {
        this._lastSensor = s;
        this._renderStatus(s.attributes);
      }
    }

    async _load(keepView = false) {
      if (this._loading) return;
      this._loading = true;
      try {
        const msg = { type: "mediatheque/library" };
        if (this._entryId) msg.entry_id = this._entryId;
        const lib = await this._hass.connection.sendMessagePromise(msg);
        for (const it of lib.items) {
          it._sort = norm(it.sort_title || it.title).replace(/^(le |la |les |l'|the |a |un |une )/, "");
          it._title = norm([it.title, it.original_title, it.artist, it.collection].join(" "));
          it._search = norm(
            [it.title, it.original_title, it.artist, it.year, it.collection, ...(it.crumbs || []), ...(it.people || []), ...(it.genres || [])].join(" ")
          );
        }
        const people = new Map();
        for (const it of lib.items) for (const n of it.people || []) people.set(n, (people.get(n) || 0) + 1);
        this._people = [...people.entries()].map(([name, n]) => ({ name, n, k: norm(name) }));
        this._lib = lib;
        if (lib.can_play && !this._players) await this._loadPlayers();
        if (!this._wl) await this._loadWatchlist(false);
        if (!this._st) await this._loadStatus(false);
        if (this._rev === undefined) this._rev = lib.revision;
        if (!keepView) this._shown = PAGE;
        const scroll = this.shadowRoot.querySelector(".scroll");
        const top = scroll.scrollTop;
        this._renderFilters();
        this._renderGrid();
        if (keepView) scroll.scrollTop = top;
        this._watchSensor();
        if (keepView && this._detail) this._refreshDetail();
      } catch (err) {
        this._grid().innerHTML = `<div class="empty">${tr("Impossible de charger la médiathèque : {e}", { e: esc(err.message || err.code || err) })}</div>`;
      } finally {
        this._loading = false;
      }
    }

    _img(item, art, w) {
      const L = this._lib;
      return `${L.image_url}/${L.entry_id}/${item.id}/${art}?t=${encodeURIComponent(L.token)}&v=${item.v || ""}${w ? `&w=${w}` : ""}`;
    }

    /* ---------- Rendering: shell, filters, grid ---------- */
    _renderShell() {
      const c = this._config;
      if (c.height) this.style.setProperty("--mt-height", c.height);
      if (c.column_width) this.style.setProperty("--mt-col", c.column_width);
      this.shadowRoot.innerHTML = `
        <style>${STYLE}</style>
        <div class="wrap">
          <header class="top"><ha-menu-button></ha-menu-button><div class="title">${tr("Médiathèque")}</div></header>
          <div class="toolbar">
            <label class="search">🔍<input type="text" enterkeyhint="search" placeholder="${tr("Titre, acteur, réalisateur, genre, année…")}" autocomplete="off">
              <button class="clear" title="${tr("Effacer")}" hidden>✕</button></label>
            <select class="section"><option value="">${tr("Tous les dossiers")}</option></select>
            <select class="genre"><option value="">${tr("Tous les genres")}</option></select>
            <select class="duration"><option value="">${tr("Toutes durées")}</option>${DURATIONS.map((d) => `<option value="${d.id}">${tr(d.label)}</option>`).join("")}</select>
            <select class="quality"><option value="">${tr("Toutes qualités")}</option></select>
            <select class="sort">
              <option value="title">${tr("Titre A→Z")}</option>
              <option value="year_desc">${tr("Année (récent)")}</option>
              <option value="year">${tr("Année (ancien)")}</option>
              <option value="rating">${tr("Note")}</option>
              <option value="added">${tr("Ajouts récents")}</option>
            </select>
            <button class="viewbtn" title="${tr("Affichage grille / liste")}"></button>
            <button class="randbtn" title="${tr("Au hasard, avec critères")}">🎲</button>
          </div>
          <div class="sugg" hidden></div>
          <div class="chips"></div>
          <div class="status"></div>
          <div class="scroll"><div class="banner" hidden></div><div class="grid"></div><div class="sentinel"></div></div>
        </div>`;
      const root = this.shadowRoot;
      const menu = root.querySelector("ha-menu-button");
      if (menu) { menu.hass = this._hass; menu.narrow = this._narrow; }
      const input = root.querySelector("input");
      const clear = root.querySelector(".clear");
      let t;
      input.addEventListener("input", () => {
        clearTimeout(t);
        clear.hidden = !input.value;
        t = setTimeout(() => { this._query = input.value; this._shown = PAGE; this._renderSuggest(); this._renderGrid(); }, 150);
      });
      clear.addEventListener("click", (e) => {
        e.preventDefault(); input.value = ""; clear.hidden = true; this._query = ""; this._renderSuggest(); this._renderGrid(); input.focus();
      });
      root.querySelector(".section").addEventListener("change", (e) => { this._section = e.target.value; this._shown = PAGE; this._renderGrid(); });
      this._clock = setInterval(() => this._renderCount(), 60000);
      root.querySelector(".genre").addEventListener("change", (e) => { this._genre = e.target.value; this._shown = PAGE; this._renderGrid(); });
      root.querySelector(".duration").addEventListener("change", (e) => { this._duration = e.target.value; this._shown = PAGE; this._renderGrid(); });
      root.querySelector(".sugg").addEventListener("click", (e) => {
        const sg = e.target.closest(".sg"); if (!sg) return;
        if (sg.dataset.person) { this._showList({ person: sg.dataset.person }); return; }
        if (sg.dataset.genre) {
          this._genre = sg.dataset.genre;
          input.value = ""; clear.hidden = true; this._query = "";
          this._shown = PAGE; this._renderFilters(); this._renderSuggest(); this._renderGrid();
        }
      });
      root.querySelector(".quality").addEventListener("change", (e) => { this._quality = e.target.value; this._shown = PAGE; this._renderGrid(); });
      root.querySelector(".randbtn").addEventListener("click", () => this._openRandom());
      root.querySelector(".banner").addEventListener("click", (e) => {
        if (e.target.closest(".bclose")) { this._saga = null; this._person = null; this._shown = PAGE; this._renderFilters(); this._renderGrid(); }
        if (e.target.closest(".bplay")) this._playNextInSaga();
      });
      const viewBtn = root.querySelector(".viewbtn");
      const setViewIcon = () => { viewBtn.textContent = this._view === "list" ? "▦" : "☰"; viewBtn.title = this._view === "list" ? tr("Afficher en grille") : tr("Afficher en liste"); };
      setViewIcon();
      viewBtn.addEventListener("click", () => {
        this._view = this._view === "list" ? "grid" : "list";
        try { localStorage.setItem("mediatheque.view", this._view); } catch (e) { /* ignore */ }
        setViewIcon(); this._shown = PAGE; this._renderGrid();
      });
      root.querySelector(".sort").addEventListener("change", (e) => { this._sort = e.target.value; this._shown = PAGE; this._renderGrid(); });
      root.querySelector(".chips").addEventListener("click", (e) => {
        const chip = e.target.closest(".chip"); if (!chip) return;
        // Clicking the active category again deselects it.
        this._kind = this._kind === chip.dataset.kind ? "" : chip.dataset.kind;
        this._saga = null; this._person = null;
        this._shown = PAGE; this._renderFilters(); this._renderGrid();
      });
      root.querySelector(".grid").addEventListener("click", (e) => {
        const all = e.target.closest(".nall");
        if (all) {
          // "See all": the category, newest first.
          this._kind = all.dataset.cat; this._sort = "added";
          const sel = root.querySelector(".sort"); if (sel) sel.value = "added";
          this._shown = PAGE; this._renderFilters(); this._renderGrid();
          return;
        }
        const tile = e.target.closest(".tile, .row"); if (tile) this._open(tile.dataset.id);
      });
      root.querySelector(".status").addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.classList.contains("check")) this._rescan({ mode: "check" });
        if (b.classList.contains("rescan")) this._rescan({ path: this._section });
        if (b.classList.contains("maint")) this._openMaintenance();
      });
      const scroll = root.querySelector(".scroll");
      this._observer = new IntersectionObserver((entries) => {
        if (entries.some((en) => en.isIntersecting) && this._filtered && this._shown < this._filtered.length) {
          this._shown += PAGE; this._renderGrid(true);
        }
      }, { root: this._config.height || this.hasAttribute("card") ? scroll : null, rootMargin: "600px" });
      this._observer.observe(root.querySelector(".sentinel"));
      this._grid().innerHTML = `<div class="empty">${tr("Chargement de la médiathèque…")}</div>`;
      if (c.category) this._kind = c.category;
      else if (c.kind) this._kindWanted = c.kind;
      if (c.section) this._section = c.section;
      if (c.hide_filters) root.querySelector(".chips").style.display = "none";
    }

    _grid() { return this.shadowRoot.querySelector(".grid, .list, .home"); }

    _renderFilters() {
      if (!this._lib) return;
      const root = this.shadowRoot;
      const cats = this._lib.categories || [];
      if (this._kindWanted) {
        // Card option "kind: movie|show|album": first category of that type.
        this._kind = cats.find((c) => c.kind === this._kindWanted)?.id || "";
        this._kindWanted = null;
      }
      if (this._kind && ![ "all", WATCH, CONTINUE ].includes(this._kind) && !cats.some((c) => c.id === this._kind)) this._kind = "";
      const watch = this._wl ? [{ id: WATCH, title: tr("★ À voir"), count: this._watchIds().size, cls: "watch" }] : [];
      const cont = this._continueIds();
      const contChip = cont.size ? [{ id: CONTINUE, title: tr("▶ Continuer"), count: cont.size, cls: "cont" }] : [];
      if (this._kind === CONTINUE && !cont.size) this._kind = "";
      root.querySelector(".chips").innerHTML = [...contChip, ...watch, ...cats, { id: "all", title: tr("Tout"), count: this._lib.items.length }]
        .map((c) => `<span class="chip ${c.cls || ""} ${this._kind === c.id ? "on" : ""}" data-kind="${esc(c.id)}">${esc(c.title)}<span class="n">${fmtNum(c.count)}</span></span>`)
        .join("");
      const sel = root.querySelector(".section");
      const sections = this._lib.sections.filter((s) =>
        this._allCats() || this._lib.items.some((i) => i.section === s.title && i.category === this._kind)
      );
      sel.innerHTML = `<option value="">${tr("Tous les dossiers")}</option>` +
        sections.map((s) => `<option value="${esc(s.title)}" ${s.title === this._section ? "selected" : ""}>${esc(s.title)} (${s.count})</option>`).join("");
      if (this._section && !sections.some((s) => s.title === this._section)) this._section = "";
      sel.hidden = sections.length < 2;
      const genres = new Map();
      for (const it of this._lib.items) {
        if (!this._allCats() && it.category !== this._kind) continue;
        for (const g of it.genres || []) genres.set(g, (genres.get(g) || 0) + 1);
      }
      const gsel = root.querySelector(".genre");
      gsel.hidden = genres.size === 0;
      gsel.innerHTML = `<option value="">${tr("Tous les genres")}</option>` +
        [...genres.entries()].sort((a, b) => collator.compare(a[0], b[0]))
          .map(([g, n]) => `<option value="${esc(g)}" ${g === this._genre ? "selected" : ""}>${esc(g)} (${n})</option>`).join("");
      if (this._genre && !genres.has(this._genre)) this._genre = "";
      const qualities = new Map();
      for (const it of this._lib.items) {
        if (!this._allCats() && it.category !== this._kind) continue;
        for (const q of it.quality || []) qualities.set(q, (qualities.get(q) || 0) + 1);
      }
      const qsel = root.querySelector(".quality");
      qsel.hidden = qualities.size === 0;
      const qrank = (q) => { const i = QUALITY_ORDER.indexOf(q); return i < 0 ? 99 : i; };
      qsel.innerHTML = `<option value="">${tr("Toutes qualités")}</option>` +
        [...qualities.entries()].sort((a, b) => qrank(a[0]) - qrank(b[0]) || collator.compare(a[0], b[0]))
          .map(([q, n]) => `<option value="${esc(q)}" ${q === this._quality ? "selected" : ""}>${esc(q)} (${n})</option>`).join("");
      if (this._quality && !qualities.has(this._quality)) this._quality = "";
    }

    /** No category chosen: filters apply to everything. */
    _allCats() { return !this._kind || this._kind === "all" || this._kind === WATCH || this._kind === CONTINUE; }

    /** Nothing chosen yet: show the welcome message instead of the whole library. */
    _idle() {
      return !this._kind && !this._saga && !this._person && !norm(this._query).trim() && !this._section && !this._genre && !this._quality && !this._duration;
    }

    _filter(ignoreIdle = false) {
      const words = norm(this._query).split(/\s+/).filter(Boolean);
      if (this._idle() && !ignoreIdle) return [];
      const watch = this._kind === WATCH ? this._watchIds() : null;
      const cont = this._kind === CONTINUE ? this._continueIds() : null;
      const saga = this._saga, person = this._person;
      let items = this._lib.items.filter((it) =>
        (saga ? it.collection === saga : person ? (it.people || []).includes(person) : true) &&
        (saga || person || this._allCats() || it.category === this._kind) &&
        (!watch || watch.has(it.id)) &&
        (!cont || cont.has(it.id)) &&
        (!this._section || it.section === this._section) &&
        (!this._genre || (it.genres || []).includes(this._genre)) &&
        (!this._quality || (it.quality || []).includes(this._quality)) &&
        inDuration(it, this._duration) &&
        words.every((w) => it._search.includes(w))
      );
      // Title matches first, then hits on actors / directors / genres.
      const titleHit = (it) => (words.length && words.every((w) => it._title.includes(w)) ? 0 : 1);
      const byTitle = (a, b) => collator.compare(a._sort, b._sort) || (a.year || 0) - (b.year || 0);
      const sorters = {
        title: byTitle,
        year_desc: (a, b) => (b.year || 0) - (a.year || 0) || byTitle(a, b),
        year: (a, b) => (a.year || 9999) - (b.year || 9999) || byTitle(a, b),
        rating: (a, b) => (b.rating || 0) - (a.rating || 0) || byTitle(a, b),
        added: watch
          ? (a, b) => (this._watchAdded(b.id) || "").localeCompare(this._watchAdded(a.id) || "") || byTitle(a, b)
          : (a, b) => (b.m || 0) - (a.m || 0) || byTitle(a, b),
      };
      if (saga) return items.sort((a, b) => (a.year || 0) - (b.year || 0) || byTitle(a, b));
      if (cont && this._sort === "title") return items.sort((a, b) => (this._lastPlayed(b.id) || "").localeCompare(this._lastPlayed(a.id) || ""));
      const sorter = sorters[this._sort] || byTitle;
      return items.sort(words.length ? (a, b) => titleHit(a) - titleHit(b) || sorter(a, b) : sorter);
    }

    /* ---------- Search suggestions (people, genres) ---------- */
    _matchPeople(q, max = 6) {
      const words = norm(q).split(/\s+/).filter(Boolean);
      if (!words.length || norm(q).trim().length < 3 || !this._people) return [];
      return this._people
        .filter((p) => words.every((w) => p.k.includes(w)))
        .map((p) => ({ ...p, pre: words.every((w) => p.k.split(/[\s-]+/).some((t) => t.startsWith(w))) ? 0 : 1 }))
        .sort((a, b) => a.pre - b.pre || b.n - a.n || collator.compare(a.name, b.name))
        .slice(0, max);
    }

    _renderSuggest() {
      const el = this.shadowRoot.querySelector(".sugg");
      if (!el || !this._lib) return;
      const q = norm(this._query).trim();
      const people = this._matchPeople(this._query);
      const genres = new Map();
      if (q.length >= 3) {
        for (const it of this._lib.items) for (const g of it.genres || []) if (norm(g).includes(q)) genres.set(g, (genres.get(g) || 0) + 1);
      }
      const html = [
        ...[...genres.entries()].slice(0, 3).map(([g, n]) => `<span class="sg" data-genre="${esc(g)}" title="${tr("Filtrer sur ce genre")}">🏷 ${esc(g)}<span class="n">${n}</span></span>`),
        ...people.map((p) => `<span class="sg" data-person="${esc(p.name)}" title="${tr("Filmographie")}">👤 ${esc(p.name)}<span class="n">${p.n}</span></span>`),
      ].join("");
      el.innerHTML = html;
      el.hidden = !html;
    }

    _tile(it, subOverride) {
      const sub = subOverride ??
        (it.kind === "album" ? esc(it.artist || it.crumbs?.slice(-1)[0] || "") + (it.year ? ` · ${it.year}` : "")
        : it.kind === "show" ? (this._kind === CONTINUE && this._showSt(it.id)?.next ? `▶ ${esc(this._showSt(it.id).next.label)}`
          : `${it.year ? it.year + " · " : ""}${trn(it.season_count, "{n} saison", "{n} saisons")}`)
        : this._kind === CONTINUE && this._movieSt(it.id)?.p ? tr("reste {t}", { t: fmtRuntime(Math.round((this._movieSt(it.id).t - this._movieSt(it.id).p) / 60)) })
        : (it.year || ""));
      const img = it.art.includes("poster")
        ? `<img loading="lazy" src="${this._img(it, "poster", 320)}" alt="" onerror="this.remove()">`
        : "";
      const count = it.kind === "show" ? `<span class="badge">${tr("{n} ép.", { n: it.episode_count })}</span>` : "";
      const q = (it.quality || []).filter((t) => t === "4K" || t === "HDR" || t === "Dolby Vision");
      const qb = q.length ? `<span class="qb">${q.map((t) => badge(t === "Dolby Vision" ? "DV" : t, BADGE_CLASS[t])).join("")}</span>` : "";
      return `<div class="tile ${it.kind}" data-id="${it.id}" title="${esc(it.title)}">
        <div class="poster"><span class="ph">${initials(it.title)}</span>${img}${it.kind === "show" && this._showSt(it.id) ? "" : count}${qb}${this._inWatch(it.id) ? `<span class="wmark" title="${tr("À voir")}">★</span>` : ""}${this._stBadge(it)}</div>
        <div class="t">${esc(it.title)}</div><div class="s">${sub}</div></div>`;
    }

    _row(it) {
      const img = it.art.includes("poster")
        ? `<img loading="lazy" src="${this._img(it, "poster", 160)}" alt="" onerror="this.remove()">` : "";
      const info =
        it.kind === "album" ? [it.artist, it.track_count ? trn(it.track_count, "{n} piste", "{n} pistes") : ""]
        : it.kind === "show" ? [trn(it.season_count, "{n} saison", "{n} saisons"), trn(it.episode_count, "{n} épisode", "{n} épisodes")]
        : [it.runtime ? fmtRuntime(it.runtime) : ""];
      const sub = [this._allCats() ? it.category : "", ...info, (it.genres || []).slice(0, 3).join(", ")].filter(Boolean).join(" · ");
      const qs = (it.quality || []).slice().sort((a, b) => QUALITY_ORDER.indexOf(a) - QUALITY_ORDER.indexOf(b)).map((t) => badge(t)).join("");
      return `<div class="row ${it.kind}" data-id="${it.id}">
        <div class="mini">${initials(it.title)}${img}</div>
        <div class="main"><div class="rt">${this._inWatch(it.id) ? '<span class="wstar">★</span> ' : ""}${esc(it.title)}${it.year ? ` <span class="y">(${it.year})</span>` : ""}</div>
          <div class="rs">${esc(sub)}</div></div>
        <div class="rq">${qs}</div>
        <div class="rr">${this._stText(it) || (it.rating ? `★ ${it.rating}` : "")}</div></div>`;
    }

    _renderGrid(append = false) {
      if (!this._lib) return;
      if (!append) this._filtered = this._filter();
      const list = this._filtered;
      const grid = this._grid();
      if (!list.length) {
        const home = this._lib.items.length && this._idle() ? this._homeHtml() : "";
        grid.className = home ? "home" : this._view === "list" ? "list" : "grid";
        grid.innerHTML = home || (this._lib.items.length && this._idle()
          ? `<div class="empty welcome">🎬<br>${tr("Choisis une catégorie ci-dessus<br>ou tape une recherche.")}</div>`
          : this._lib.items.length
          ? `<div class="empty">${this._query ? tr("Aucun résultat pour {q}.", { q: quote(esc(this._query)) }) : tr("Aucun résultat.")}</div>`
          : `<div class="empty">${tr("La médiathèque est vide pour l'instant.")} ${this._sensor()?.attributes.scanning ? tr("Le premier scan est en cours…") : ""}</div>`);
        this._renderCount();
        return;
      }
      const start = append ? grid.children.length : 0;
      grid.className = this._view === "list" ? "list" : "grid";
      if (!append) this._renderBanner(list.length);
      const render = this._view === "list" ? (it) => this._row(it) : (it) => this._tile(it);
      const html = list.slice(start, this._shown).map(render).join("");
      if (append) grid.insertAdjacentHTML("beforeend", html);
      else { grid.innerHTML = html; if (!append) this.shadowRoot.querySelector(".scroll").scrollTop = 0; }
      this._renderCount();
    }

    /** Home page (nothing chosen): the latest additions, one row per category. */
    _homeHtml() {
      const asList = this._view === "list";
      const PER_ROW = asList ? 6 : 16;
      const groups = new Map();
      for (const it of this._lib.items) {
        if (!it.m) continue;
        const g = groups.get(it.category);
        if (g) g.push(it); else groups.set(it.category, [it]);
      }
      const rows = (this._lib.categories || []).map((c) => {
        const items = (groups.get(c.id) || []).sort((a, b) => b.m - a.m).slice(0, PER_ROW);
        if (!items.length) return "";
        return `<section class="nsec">
          <div class="nh"><span>${esc(c.title)}</span><span class="nsub">${tr("Dernières nouveautés")}</span>
            <button class="nall" data-cat="${esc(c.id)}">${tr("Tout voir")} →</button></div>
          ${asList
            ? `<div class="list">${items.map((it) => this._row(it)).join("")}</div>`
            : `<div class="nrow">${items.map((it) => this._tile(it, esc(fmtAdded(it.m)))).join("")}</div>`}</section>`;
      }).join("");
      return rows;
    }

    _renderCount() {
      const s = this._sensor();
      this._renderStatus(s ? s.attributes : {});
    }

    _renderStatus(attrs) {
      const el = this.shadowRoot.querySelector(".status");
      if (!el || !this._lib) return;
      const n = this._filtered ? this._filtered.length : 0;
      let txt = this._idle()
        ? trn(this._lib.items.length, "{n} élément dans la médiathèque", "{n} éléments dans la médiathèque")
        : trn(n, "{n} élément", "{n} éléments");
      const last = attrs.last_check || attrs.last_scan || this._lib.last_scan;
      if (attrs.scanning) txt += ` · ${tr("scan en cours…")} ${attrs.progress ? tr("({n} dossiers lus)", { n: fmtNum(attrs.progress) }) : ""}`;
      else if (last) txt += ` · ${tr("vérifié {when}", { when: fmtWhen(last) })}`;
      if (attrs.error) txt += ` · ⚠️ ${esc(attrs.error)}`;
      const admin = this._hass?.user?.is_admin && !attrs.scanning && !this._config.hide_rescan;
      const buttons = admin
        ? `<button class="check" title="${tr("Ne relit que les dossiers modifiés")}">${tr("Chercher les nouveautés")}</button>` +
          `<button class="maint" title="${tr("Doublons, épisodes manquants, fichiers sans .nfo, place occupée")}">${tr("Entretien")}</button>` +
          (this._section ? `<button class="rescan" title="${tr("Relit tout le dossier")}">${tr("Rescanner {x}", { x: quote(esc(this._section)) })}</button>` : "")
        : "";
      const picker = this._kind === WATCH && this._wl
        ? `<label class="wluser">${tr("Liste de")} <select class="wlsel">${this._wl.users.map((u) =>
            `<option value="${esc(u.id)}" ${u.id === this._wlUser() ? "selected" : ""}>${esc(u.name)}${u.id === this._wl.current ? ` ${tr("(moi)")}` : ""}</option>`).join("")}</select></label>`
        : "";
      el.innerHTML = `${picker}<span>${txt}</span>${buttons}`;
      const sel = el.querySelector(".wlsel");
      if (sel) sel.addEventListener("change", (e) => {
        try { localStorage.setItem("mediatheque.wluser", e.target.value); } catch (err) { /* ignore */ }
        this._renderFilters(); this._shown = PAGE; this._renderGrid();
      });
    }

    async _rescan(opts) {
      const msg = { type: "mediatheque/scan", entry_id: this._lib?.entry_id };
      if (opts.mode) msg.mode = opts.mode;
      if (opts.path) msg.path = opts.path;
      if (!msg.entry_id) delete msg.entry_id;
      try {
        await this._hass.connection.sendMessagePromise(msg);
        this._toast(opts.mode === "check" ? tr("Recherche des nouveautés…") : tr("Rescan de {x}…", { x: quote(opts.path) }));
      } catch (err) { this._toast(tr("Erreur : {e}", { e: err.message || err.code })); }
    }

    _toast(message) {
      this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
    }

    async _refreshDetail() {
      try {
        const fresh = await this._hass.connection.sendMessagePromise({ type: "mediatheque/item", item_id: this._detail.id, entry_id: this._lib.entry_id });
        if (!this._detail || fresh.id !== this._detail.id) return;
        this._detail = fresh;
        if (fresh.seasons && !fresh.seasons.some((s) => s.number === this._season)) this._season = fresh.seasons[0]?.number;
        this._keepScroll = true;
        this._renderDetail();
        this._keepScroll = false;
      } catch (err) { /* item removed */ }
    }

    /* ---------- Detail view ---------- */
    async _open(id) {
      try {
        const msg = { type: "mediatheque/item", item_id: id, entry_id: this._lib.entry_id };
        this._detail = await this._hass.connection.sendMessagePromise(msg);
        this._season = this._detail.seasons ? this._detail.seasons[0]?.number : null;
        this._renderDetail();
        if (!this._popHandler) {
          this._popHandler = () => this._closeDetail(true);
          window.addEventListener("popstate", this._popHandler);
        }
        history.pushState({ mediatheque: id }, "");
      } catch (err) { console.error("Médiathèque", err); }
    }

    _closeDetail(fromPop = false) {
      const d = this.shadowRoot.querySelector(".detail");
      if (d) d.remove();
      this._detail = null;
      if (!fromPop && history.state && history.state.mediatheque) history.back();
    }

    _renderDetail() {
      const it = this._detail;
      let d = this.shadowRoot.querySelector(".detail");
      if (!d) {
        d = document.createElement("div");
        d.className = "detail";
        d.tabIndex = -1;
        this.shadowRoot.querySelector(".wrap").appendChild(d);
        d.addEventListener("click", (e) => this._detailClick(e));
        d.addEventListener("keydown", (e) => { if (e.key === "Escape") this._closeDetail(); });
      }
      const hasFan = it.art.includes("fanart");
      const fan = hasFan ? `style="background-image:url('${this._img(it, "fanart", 1280)}')"` : "";
      const poster = it.art.includes("poster")
        ? `<img src="${this._img(it, "poster", 480)}" alt="" onerror="this.remove()">` : "";
      const logo = it.art.includes("logo") ? `<img class="logo" src="${this._img(it, "logo")}" alt="${esc(it.title)}" onerror="this.remove()">` : "";
      const line = [
        it.year,
        it.runtime && it.kind === "movie" ? fmtRuntime(it.runtime) : "",
        it.kind === "show" ? `${trn(it.seasons.length, "{n} saison", "{n} saisons")} · ${trn(it.episode_count, "{n} épisode", "{n} épisodes")}` : "",
        it.kind === "album" ? trn(it.tracks.length, "{n} piste", "{n} pistes") : "",
        it.rating ? `★ ${it.rating}` : "",
        it.mpaa || "",
      ].filter(Boolean).map((x) => `<span>${esc(x)}</span>`).join("");
      const people = (names) => names.map((n) => `<a class="plink" data-person="${esc(n)}">${esc(n)}</a>`).join(", ");
      const sagaCount = it.collection ? this._lib.items.filter((x) => x.collection === it.collection).length : 0;
      const facts = [
        [tr("Réalisation"), (it.directors || []).length ? people(it.directors) : ""],
        [tr("Avec"), (it.actors || []).length ? people(it.actors) : ""],
        [tr("Saga"), it.collection ? `<a class="slink" data-saga="${esc(it.collection)}">${esc(it.collection)}</a> <span class="muted">(${trn(sagaCount, "{n} film dans la médiathèque", "{n} films dans la médiathèque")})</span>` : ""],
        [tr("Studio"), esc((it.studios || []).join(", "))],
      ].filter(([, v]) => v).map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
      const crumbs = [it.section, ...(it.crumbs || [])].filter(Boolean).join(" › ");

      let extra = "";
      if (it.kind === "show") extra = this._seasonsHtml(it);
      if (it.kind === "album")
        extra = `<h2>${tr("Pistes")}</h2><ol class="tracks">${it.tracks.map((t, i) =>
          `<li><span class="no">${t.disc ? t.disc + "-" : ""}${t.number ?? i + 1}</span><span>${esc(t.title)}</span></li>`).join("")}</ol>`;

      d.innerHTML = `
        <div class="hero ${hasFan ? "" : "nofan"}" ${fan}>
          <button class="back" title="${tr("Retour")}">←</button>
          ${this._hass?.user?.is_admin && it.path ? `<button class="refresh" title="${tr("Relire ce dossier sur le NAS")}">↻</button>` : ""}
          <div class="head ${it.kind}">
            <div class="poster"><span class="ph">${initials(it.title)}</span>${poster}</div>
            <div class="meta">
              ${logo}
              <h1>${esc(it.title)}</h1>
              ${it.artist ? `<div class="orig">${esc(it.artist)}</div>` : ""}
              ${it.original_title && it.original_title !== it.title ? `<div class="orig">${esc(it.original_title)}</div>` : ""}
              <div class="line">${line}</div>
              ${this._wl ? this._watchBtn(it) : ""}
              ${this._stLine(it)}
              ${this._stActions(it)}
              ${this._lib.can_play && (it.kind === "movie" || it.kind === "show") ? `<div class="playrow">
                ${this._playBtn(it)}
                <button class="roombtn" title="${tr("Changer de pièce")}">${tr("sur {room}", { room: esc(this._roomName()) })} ▾</button></div>` : ""}
            </div>
          </div>
        </div>
        <div class="body">
          <div class="crumbs">${esc(crumbs)}</div>
          ${it.genres?.length ? `<div class="genres">${it.genres.map((g) => `<span>${esc(g)}</span>`).join("")}</div>` : ""}
          ${it.tagline ? `<div class="tagline">${esc(it.tagline)}</div>` : ""}
          ${it.plot ? `<div class="plot">${esc(it.plot)}</div>` : ""}
          ${facts ? `<dl class="facts">${facts}</dl>` : ""}
          ${this._techHtml(it)}
          ${this._nasHtml(it)}
          ${extra}
        </div>`;
      d.focus();
      if (!this._keepScroll) d.scrollTop = 0;
    }

    _techHtml(it) {
      const t = it.tech;
      const tags = (it.quality || []).slice().sort((a, b) => QUALITY_ORDER.indexOf(a) - QUALITY_ORDER.indexOf(b));
      const badges = tags.length ? `<div class="techbadges">${tags.map((q) => badge(q)).join("")}</div>` : "";
      if (!t) {
        const size = it.size ? `<dl class="tech"><dt>${tr("Taille")}</dt><dd>${fmtSize(it.size)}</dd></dl>` : "";
        return badges || size ? `<h2>${tr("Infos techniques")}</h2>${badges}${size}` : "";
      }
      const rows = [];
      const video = [t.res && badge(t.res), t.hdr && badge(t.hdr === "Dolby Vision" ? "Dolby Vision" : "HDR"),
        esc([t.hdr && t.hdr !== "Dolby Vision" && t.hdr !== "HDR" ? t.hdr : "", t.vcodec, t.size_px, t.aspect ? `${Number(t.aspect).toFixed(2)}:1` : "", t["3d"] ? "3D" : ""].filter(Boolean).join(" · "))]
        .filter(Boolean).join(" ");
      if (video.trim()) rows.push([tr("Vidéo"), video]);
      if (t.audio?.length) {
        rows.push([tr("Audio"), t.audio.map((a) => {
          const tag = /Atmos/.test(a.codec) ? "Atmos" : /^DTS/.test(a.codec) ? "DTS" : /TrueHD|DD\+/.test(a.codec) ? "TrueHD" : "";
          return `<span>${tag ? badge(a.codec, BADGE_CLASS[tag]) : esc(a.codec)}${a.ch ? " " + esc(a.ch) : ""}${a.lang ? ` <span style="opacity:.75">(${esc(lang(a.lang))})</span>` : ""}</span>`;
        }).join("")]);
      }
      if (t.subs?.length) rows.push([tr("Sous-titres"), esc(t.subs.map(lang).join(", "))]);
      if (t.source || t.edition) rows.push([tr("Source"), esc([t.source, t.edition].filter(Boolean).join(" · "))]);
      if (t.size) rows.push([tr("Taille"), fmtSize(t.size) + (it.files > 1 ? ` (${tr("{n} fichiers", { n: it.files })})` : "")]);
      return `<h2>${tr("Infos techniques")}</h2>${badges}<dl class="tech">${rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("")}</dl>`;
    }

    _nasPath(it) {
      const base = (this._lib.network_path || "").replace(/[\\/]+$/, "");
      if (!it.path) return "";
      const sep = base.includes("/") && !base.includes("\\") ? "/" : "\\";
      return (base ? base + sep : "") + it.path.split("/").join(sep);
    }

    _nasHtml(it) {
      const p = this._nasPath(it);
      return p ? `<h2>${tr("Emplacement")}</h2><div class="nas"><span title="${esc(p)}">${esc(p)}</span><button class="copy">${tr("Copier")}</button></div>` : "";
    }

    async _copy(text) {
      try {
        await navigator.clipboard.writeText(text);
      } catch (e) {
        const ta = document.createElement("textarea");
        ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
        document.body.appendChild(ta); ta.select();
        try { document.execCommand("copy"); } catch (err) { /* ignore */ }
        ta.remove();
      }
      this._toast(tr("Chemin copié – colle-le dans l'Explorateur"));
    }

    _seasonsHtml(it) {
      const seasons = it.seasons.map((s) => {
        const img = s.art.includes("poster") ? `<img loading="lazy" src="${this._img(it, "s" + s.number, 240)}" alt="" onerror="this.remove()">`
          : it.art.includes("poster") ? `<img loading="lazy" src="${this._img(it, "poster", 240)}" alt="" onerror="this.remove()">` : "";
        return `<div class="season ${s.number === this._season ? "on" : ""}" data-season="${s.number}">
          <div class="poster"><span class="ph">${s.number === 0 ? "SP" : s.number}</span>${img}</div>${esc(seasonTitle(s.number))}<div class="s">${tr("{n} ép.", { n: s.episodes.length })}</div></div>`;
      }).join("");
      const season = it.seasons.find((s) => s.number === this._season) || it.seasons[0];
      const eps = season.episodes.map((e) => {
        const th = e.art.includes("thumb") ? `<img loading="lazy" src="${this._img(it, "e" + e.id, 320)}" alt="" onerror="this.remove()">` : "";
        const num = e.episode != null ? `${e.episode}${e.episode_end ? "-" + e.episode_end : ""}` : "";
        const em = [num ? tr("Épisode {n}", { n: num }) : "", fmtDate(e.aired), e.runtime ? fmtRuntime(e.runtime) : "", e.rating ? `★ ${e.rating}` : "",
          e.tech?.audio?.length ? e.tech.audio.map((a) => `${a.codec}${a.ch ? " " + a.ch : ""}`).filter((v, i, arr) => arr.indexOf(v) === i).join(", ") : "",
          e.tech?.size ? fmtSize(e.tech.size) : ""].filter(Boolean).join(" · ");
        const eq = [e.tech?.res, e.tech?.hdr ? (e.tech.hdr === "Dolby Vision" ? "Dolby Vision" : "HDR") : ""].filter(Boolean).map((q) => badge(q)).join("");
        const play = this._lib.can_play ? `<button class="playep" data-ep="${e.id}" title="${tr("Lire cet épisode")}">▶</button>${this._st ? `<button class="epmenu" data-ep="${e.id}" title="${tr("Vu / non vu / remettre à zéro")}">⋯</button>` : ""}` : "";
        const est = this._st?.episodes?.[e.id];
        const emark = est?.w ? `<span class="epw" title="${tr("Vu")}">✓</span>` : "";
        const ebar = est?.p && est?.t ? `<span class="pbar"><span style="width:${Math.min(100, Math.round(est.p / est.t * 100))}%"></span></span>` : "";
        return `<div class="ep ${est?.w ? "epseen" : ""}">${play}<div class="th">${esc(num) || "▶"}${th}${emark}${ebar}</div>
          <div><div class="et">${esc(e.title)}${eq ? `<span class="eq">${eq}</span>` : ""}</div><div class="em">${esc(em)}</div>
          ${e.plot ? `<div class="ep-plot">${esc(e.plot)}</div>` : ""}</div></div>`;
      }).join("");
      return `<h2>${tr("Saisons")}</h2><div class="seasons">${seasons}</div>
        <h2>${esc(seasonTitle(season.number))}</h2><div class="eps">${eps}</div>`;
    }

    _detailClick(e) {
      if (e.target.closest(".back")) { this._closeDetail(); return; }
      if (e.target.closest(".refresh")) { this._rescan({ path: this._detail.path }); return; }
      if (e.target.closest(".nas .copy")) { this._copy(this._nasPath(this._detail)); return; }
      const s = e.target.closest(".season");
      if (s) {
        this._season = Number(s.dataset.season);
        this._keepScroll = true;
        this._renderDetail();
        this._keepScroll = false;
        return;
      }
      if (e.target.closest(".roombtn")) { this._changeRoom(); return; }
      if (e.target.closest(".watchbtn")) { this._toggleWatch(this._detail); return; }
      const pi = e.target.closest(".pitem");
      if (pi) { this._open(pi.dataset.id); return; }
      const pl = e.target.closest(".plink");
      if (pl) { this._showList({ person: pl.dataset.person }); return; }
      const sl = e.target.closest(".slink");
      if (sl) { this._showList({ saga: sl.dataset.saga }); return; }
      const sb = e.target.closest(".stbtn");
      if (sb) { this._setStatus(this._detail, null, sb.dataset.act); return; }
      const em = e.target.closest(".epmenu");
      if (em) { e.stopPropagation(); this._episodeMenu(this._detail, em.dataset.ep); return; }
      const play = e.target.closest(".playbtn, .playep");
      if (play) { e.stopPropagation(); this._play(this._detail, play.dataset.ep || null); return; }
      const ep = e.target.closest(".ep");
      if (ep) ep.classList.toggle("open");
    }

    /* ---------- Watched status (from Kodi) ---------- */
    async _loadStatus(render, sync = false) {
      try {
        this._st = await this._hass.connection.sendMessagePromise({ type: "mediatheque/status", entry_id: this._lib.entry_id, sync });
      } catch (err) { this._st = this._st || null; return; }
      if (render) {
        const scroll = this.shadowRoot.querySelector(".scroll");
        const top = scroll.scrollTop;
        this._renderFilters();
        this._renderGrid();
        scroll.scrollTop = top;
        if (this._detail) { this._keepScroll = true; this._renderDetail(); this._keepScroll = false; }
      }
    }

    _movieSt(id) { return this._st?.movies?.[id]; }
    _showSt(id) { return this._st?.shows?.[id]; }

    _lastPlayed(id) { return this._movieSt(id)?.l || this._showSt(id)?.l || ""; }

    /** Started films and series with a next episode, most recent first. */
    _continueIds() {
      const ids = new Set();
      if (!this._st) return ids;
      for (const [id, st] of Object.entries(this._st.movies || {})) if (st.p && !st.w) ids.add(id);
      for (const [id, st] of Object.entries(this._st.shows || {})) if (st.next && !st.all) ids.add(id);
      return ids;
    }

    _stBadge(it) {
      if (it.kind === "movie") {
        const st = this._movieSt(it.id);
        if (!st) return "";
        if (st.w && !st.p) return `<span class="seen" title="${tr("Vu")}">✓</span>`;
        if (st.p && st.t) return `<span class="pbar big" title="${tr("En cours")}"><span style="width:${Math.min(100, Math.round(st.p / st.t * 100))}%"></span></span>`;
        return "";
      }
      if (it.kind === "show") {
        const st = this._showSt(it.id);
        if (!st) return "";
        if (st.all) return `<span class="seen" title="${tr("Tout vu")}">✓</span>`;
        return `<span class="badge">${st.watched}/${st.total}</span><span class="pbar big"><span style="width:${Math.round(st.watched / Math.max(1, st.total) * 100)}%"></span></span>`;
      }
      return "";
    }

    _stText(it) {
      if (it.kind === "movie") {
        const st = this._movieSt(it.id);
        if (st?.p && st?.t) return `▶ ${Math.round(st.p / st.t * 100)} %`;
        if (st?.w) return tr("✓ vu");
      }
      if (it.kind === "show") {
        const st = this._showSt(it.id);
        if (st?.all) return tr("✓ tout vu");
        if (st) return `${st.watched}/${st.total} vus`;
      }
      return "";
    }

    _stLine(it) {
      if (it.kind === "movie") {
        const st = this._movieSt(it.id);
        if (!st) return "";
        if (st.p && st.t) {
          return `<div class="stline">${tr("En cours : {p} sur {t}", { p: fmtClock(st.p), t: fmtClock(st.t) })}<span class="pbar wide"><span style="width:${Math.round(st.p / st.t * 100)}%"></span></span></div>`;
        }
        return st.w ? `<div class="stline">${st.l ? tr("✓ Vu le {d}", { d: esc(fmtDate(st.l.replace(" ", "T"))) }) : tr("✓ Vu")}</div>` : "";
      }
      if (it.kind === "show") {
        const st = this._showSt(it.id);
        if (!st) return "";
        return `<div class="stline">${st.all ? tr("✓ Tout vu") : trn(st.watched, "{n} épisode vu sur {total}", "{n} épisodes vus sur {total}", { total: fmtNum(st.total) })}<span class="pbar wide"><span style="width:${Math.round(st.watched / Math.max(1, st.total) * 100)}%"></span></span></div>`;
      }
      return "";
    }

    /** Small buttons under the status line (films): reset / mark watched. */
    _stActions(it) {
      if (it.kind !== "movie" || !this._lib.can_play || !this._st) return "";
      const st = this._movieSt(it.id);
      const acts = st?.p ? [["reset", tr("↺ Remettre à zéro")], ["watched", tr("✓ Marquer comme vu")]]
        : st?.w ? [["unwatched", tr("Marquer comme non vu")]]
        : [["watched", tr("✓ Marquer comme vu")]];
      return `<div class="stact">${acts.map(([a, l]) => `<button class="stbtn" data-act="${a}">${l}</button>`).join("")}</div>`;
    }

    async _setStatus(item, episodeId, action) {
      const labels = { reset: tr("Remis à zéro"), watched: tr("Marqué comme vu"), unwatched: tr("Marqué comme non vu") };
      try {
        const msg = { type: "mediatheque/status/set", entry_id: this._lib.entry_id, item_id: item.id, action };
        if (episodeId) msg.episode_id = episodeId;
        this._st = await this._hass.connection.sendMessagePromise(msg);
        this._toast(labels[action]);
        const scroll = this.shadowRoot.querySelector(".scroll");
        const top = scroll.scrollTop;
        this._renderFilters(); this._renderGrid(); scroll.scrollTop = top;
        if (this._detail) { this._keepScroll = true; this._renderDetail(); this._keepScroll = false; }
      } catch (err) {
        this._toast(tr("Impossible : {e}", { e: err.message || err.code }));
      }
    }

    _episodeMenu(item, epId) {
      const est = this._st?.episodes?.[epId];
      const ep = item.seasons.flatMap((s) => s.episodes.map((e) => ({ ...e, season: s.number }))).find((e) => e.id === epId);
      const acts = [
        ...(est?.p ? [["reset", tr("↺ Remettre à zéro")]] : []),
        est?.w ? ["unwatched", tr("Marquer comme non vu")] : ["watched", tr("✓ Marquer comme vu")],
      ];
      const sheet = document.createElement("div");
      sheet.className = "sheet";
      sheet.innerHTML = `<div class="sheet-box">
        <div class="sheet-title">${esc(ep ? `S${String(ep.season).padStart(2, "0")}E${String(ep.episode ?? 0).padStart(2, "0")} · ${ep.title}` : tr("Épisode"))}
          ${est?.p && est?.t ? `<div class="muted">${tr("En cours : {p} sur {t}", { p: fmtClock(est.p), t: fmtClock(est.t) })}</div>` : est?.w ? `<div class="muted">${tr("Déjà vu")}</div>` : ""}</div>
        ${acts.map(([a, l]) => `<button class="sheet-item" data-act="${a}"><span class="pn">${l}</span></button>`).join("")}
        <button class="sheet-cancel">${tr("Annuler")}</button></div>`;
      sheet.addEventListener("click", (e) => {
        const b = e.target.closest(".sheet-item");
        if (b) { sheet.remove(); this._setStatus(item, epId, b.dataset.act); }
        else if (e.target === sheet || e.target.closest(".sheet-cancel")) sheet.remove();
      });
      this.shadowRoot.querySelector(".wrap").appendChild(sheet);
    }

    _playBtn(it) {
      if (it.kind === "movie") {
        const st = this._movieSt(it.id);
        const label = st?.p ? tr("▶ Reprendre à {t}", { t: fmtClock(st.p) }) : tr("▶ Lire");
        return `<button class="playbtn" data-ep="">${label}</button>`;
      }
      const st = this._showSt(it.id);
      if (st?.next) return `<button class="playbtn" data-ep="${esc(st.next.id)}" title="${esc(st.next.title || "")}">${tr("▶ Épisode suivant · {x}", { x: esc(st.next.label) })}</button>`;
      return `<button class="playbtn" data-ep="">${tr("▶ Lire le 1er épisode")}</button>`;
    }

    /* ---------- Random, sagas, filmographies ---------- */
    _random() {
      if (!this._lib) return;
      let pool = this._filter(true).filter((it) => it.kind !== "album");
      if (this._idle()) pool = pool.filter((it) => it.kind === "movie");
      const unseen = pool.filter((it) => it.kind === "movie" ? !this._movieSt(it.id)?.w : !this._showSt(it.id)?.all);
      const list = unseen.length ? unseen : pool;
      if (!list.length) { this._toast(tr("Rien à tirer au sort avec ces filtres")); return; }
      const pick = list[Math.floor(Math.random() * list.length)];
      this._toast(`🎲 ${pick.title}${unseen.length ? "" : ` ${tr("(déjà vu)")}`}`);
      this._open(pick.id);
    }

    /** Random draw with criteria (category, genre, person, duration, period, rating). */
    _openRandom() {
      if (!this._lib) return;
      const cats = (this._lib.categories || []).filter((c) => this._lib.items.some((i) => i.category === c.id && i.kind !== "album"));
      let saved = {};
      try { saved = JSON.parse(localStorage.getItem("mediatheque.random") || "{}"); } catch (e) { /* ignore */ }
      const cur = cats.some((c) => c.id === this._kind) ? this._kind : null;
      const r = this._rnd = {
        cat: cur || (cats.some((c) => c.id === saved.cat) ? saved.cat : (cats.find((c) => c.kind === "movie")?.id || "")),
        genre: cur ? (this._genre || "") : (saved.genre || ""),
        person: this._person || "",
        duration: cur ? (this._duration || "") : (saved.duration || ""),
        period: saved.period || "", rating: saved.rating || "", unseen: saved.unseen !== false,
        recent: [],
      };
      const old = this.shadowRoot.querySelector(".rdlg"); if (old) old.remove();
      const d = document.createElement("div");
      d.className = "rdlg";
      const opt = (v, label, sel) => `<option value="${esc(v)}" ${v === sel ? "selected" : ""}>${esc(label)}</option>`;
      d.innerHTML = `<div class="rbox" role="dialog" aria-label="${tr("Au hasard")}">
        <h2>🎲 ${tr("Au hasard")}<button class="x" title="${tr("Fermer")}">✕</button></h2>
        <div class="rgrid">
          <label>${tr("Catégorie")}</label><select data-k="cat">${opt("", tr("Films et séries"), r.cat)}${cats.map((c) => opt(c.id, c.title, r.cat)).join("")}</select>
          <label>${tr("Genre")}</label><select data-k="genre"></select>
          <label>${tr("Avec")}</label><div class="rperson"><input type="text" data-k="person" placeholder="${tr("Acteur ou réalisateur")}" value="${esc(r.person)}" autocomplete="off"><div class="plist2" hidden></div></div>
          <label>${tr("Durée")}</label><select data-k="duration">${opt("", tr("Peu importe"), r.duration)}${DURATIONS.map((x) => opt(x.id, tr(x.label), r.duration)).join("")}</select>
          <label>${tr("Période")}</label><select data-k="period">${opt("", tr("Peu importe"), r.period)}${PERIODS.map((x) => opt(x.id, tr(x.label), r.period)).join("")}</select>
          <label>${tr("Note")}</label><select data-k="rating">${opt("", tr("Peu importe"), r.rating)}${["6", "7", "8"].map((x) => opt(x, tr("{n} et plus", { n: x }), r.rating)).join("")}</select>
          <label class="rcheck"><input type="checkbox" data-k="unseen" ${r.unseen ? "checked" : ""}> ${tr("Seulement ce qui n'a pas encore été vu")}</label>
        </div>
        <div class="rcount"></div>
        <div class="rres"></div>
        <div class="ractions"><button class="cancel">${tr("Fermer")}</button><button class="main draw">🎲 ${tr("Tirer au sort")}</button></div>
      </div>`;
      this.shadowRoot.querySelector(".wrap").appendChild(d);
      const close = () => d.remove();
      const save = () => {
        try {
          const { recent, person, ...keep } = this._rnd;
          localStorage.setItem("mediatheque.random", JSON.stringify(keep));
        } catch (e) { /* ignore */ }
      };
      const plist = d.querySelector(".plist2");
      const pinput = d.querySelector("[data-k=person]");
      d.addEventListener("click", (e) => {
        if (e.target === d || e.target.closest(".x") || e.target.closest(".cancel")) { close(); return; }
        const pi = e.target.closest(".plist2 div");
        if (pi) { pinput.value = pi.dataset.name; this._rnd.person = pi.dataset.name; plist.hidden = true; this._rndRefresh(d); return; }
        if (e.target.closest(".draw")) { save(); this._rndDraw(d); return; }
        const pick = e.target.closest(".rpick");
        if (pick) { close(); this._open(pick.dataset.id); }
      });
      d.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
      d.addEventListener("change", (e) => {
        const k = e.target.dataset.k; if (!k || k === "person") return;
        this._rnd[k] = e.target.type === "checkbox" ? e.target.checked : e.target.value;
        if (k === "cat") this._rnd.genre = "";
        this._rnd.recent = [];
        this._rndRefresh(d);
      });
      let pt;
      pinput.addEventListener("input", () => {
        clearTimeout(pt);
        pt = setTimeout(() => {
          const v = pinput.value.trim();
          const hits = this._matchPeople(v, 8);
          const exact = this._people?.find((p) => p.k === norm(v));
          this._rnd.person = exact ? exact.name : (v ? v : "");
          plist.innerHTML = hits.map((p) => `<div data-name="${esc(p.name)}">${esc(p.name)} <span class="muted">· ${p.n}</span></div>`).join("");
          plist.hidden = !hits.length || (hits.length === 1 && exact);
          this._rnd.recent = [];
          this._rndRefresh(d);
        }, 150);
      });
      this._rndRefresh(d);
      d.querySelector(".draw").focus();
    }

    _rndPool(ignoreGenre = false) {
      const r = this._rnd;
      const person = norm(r.person).trim();
      return this._lib.items.filter((it) =>
        it.kind !== "album" &&
        (r.cat ? it.category === r.cat : true) &&
        (ignoreGenre || !r.genre || (it.genres || []).includes(r.genre)) &&
        (!person || (it.people || []).some((p) => norm(p).includes(person))) &&
        inDuration(it, r.duration) && inPeriod(it, r.period) &&
        (!r.rating || (it.rating || 0) >= Number(r.rating)) &&
        (!r.unseen || (it.kind === "movie" ? !this._movieSt(it.id)?.w : !this._showSt(it.id)?.all))
      );
    }

    _rndRefresh(d) {
      const r = this._rnd;
      const genres = new Map();
      for (const it of this._rndPool(true)) for (const g of it.genres || []) genres.set(g, (genres.get(g) || 0) + 1);
      if (r.genre && !genres.has(r.genre)) genres.set(r.genre, 0);
      d.querySelector("[data-k=genre]").innerHTML = `<option value="">${tr("Tous les genres")}</option>` +
        [...genres.entries()].sort((a, b) => collator.compare(a[0], b[0]))
          .map(([g, n]) => `<option value="${esc(g)}" ${g === r.genre ? "selected" : ""}>${esc(g)} (${n})</option>`).join("");
      const n = this._rndPool().length;
      d.querySelector(".rcount").textContent = n ? trn(n, "{n} titre possible", "{n} titres possibles") : tr("Aucun titre ne correspond à ces critères.");
      d.querySelector(".draw").disabled = !n;
    }

    _rndDraw(d) {
      const pool = this._rndPool();
      if (!pool.length) return;
      const r = this._rnd;
      let list = pool.filter((it) => !r.recent.includes(it.id));
      if (!list.length) { r.recent = []; list = pool; }
      const it = list[Math.floor(Math.random() * list.length)];
      r.recent.push(it.id);
      const img = it.art.includes("poster") ? `<img src="${this._img(it, "poster", 240)}" alt="" onerror="this.remove()">` : "";
      const info = [
        it.year,
        it.kind === "show" ? trn(it.season_count, "{n} saison", "{n} saisons") : fmtRuntime(it.runtime),
        it.rating ? `★ ${it.rating}` : "",
      ].filter(Boolean).join(" · ");
      const st = this._stText(it);
      d.querySelector(".rres").innerHTML = `<div class="rpick" data-id="${esc(it.id)}" title="${tr("Ouvrir la fiche")}">
        <div class="mini2">${initials(it.title)}${img}</div>
        <div><div class="pt">${esc(it.title)}</div>
          <div class="ps">${esc(info)}${it.genres?.length ? `<br>${esc(it.genres.slice(0, 4).join(", "))}` : ""}${it.people?.length ? `<br>${esc(it.people.slice(0, 3).join(", "))}` : ""}${st ? `<br>${st}` : ""}</div>
          <div class="ps" style="color:var(--primary-color)">${tr("Ouvrir la fiche")} →</div></div></div>`;
      d.querySelector(".draw").textContent = `🎲 ${tr("Un autre")}`;
    }

    _showList({ saga = null, person = null }) {
      this._closeDetail();
      this._saga = saga; this._person = person;
      this._kind = ""; this._section = ""; this._genre = ""; this._quality = ""; this._duration = "";
      const dsel = this.shadowRoot.querySelector(".duration"); if (dsel) dsel.value = "";
      const input = this.shadowRoot.querySelector("input"); input.value = ""; this._query = "";
      this._renderSuggest();
      this.shadowRoot.querySelector(".clear").hidden = true;
      this._shown = PAGE; this._renderFilters(); this._renderGrid();
    }

    _renderBanner(count) {
      const el = this.shadowRoot.querySelector(".banner");
      if (!el) return;
      if (!this._saga && !this._person) { el.hidden = true; el.innerHTML = ""; return; }
      el.hidden = false;
      const label = this._saga
        ? `${tr("Saga : {x}", { x: `<b>${esc(this._saga)}</b>` })} · ${trn(count, "{n} film, dans l'ordre de sortie", "{n} films, dans l'ordre de sortie")}`
        : `${tr("Avec ou réalisé par {x}", { x: `<b>${esc(this._person)}</b>` })} · ${trn(count, "{n} titre dans la médiathèque", "{n} titres dans la médiathèque")}`;
      const play = this._saga && this._lib.can_play ? `<button class="bplay">${tr("▶ Prochain non vu")}</button>` : "";
      el.innerHTML = `<span>${label}</span>${play}<button class="bclose" title="${tr("Fermer")}">✕</button>`;
    }

    _playNextInSaga() {
      const films = this._filter(true);
      const next = films.find((it) => !this._movieSt(it.id)?.w) || films[0];
      if (next) this._play(next, null);
    }

    /* ---------- Maintenance ---------- */
    async _openMaintenance() {
      let rep;
      try {
        rep = await this._hass.connection.sendMessagePromise({ type: "mediatheque/problems", entry_id: this._lib.entry_id });
      } catch (err) { this._toast(tr("Erreur : {e}", { e: err.message || err.code })); return; }
      this._detail = null;
      let d = this.shadowRoot.querySelector(".detail");
      if (!d) {
        d = document.createElement("div");
        d.className = "detail";
        d.tabIndex = -1;
        this.shadowRoot.querySelector(".wrap").appendChild(d);
        d.addEventListener("click", (e) => this._detailClick(e));
        d.addEventListener("keydown", (e) => { if (e.key === "Escape") this._closeDetail(); });
      }
      const max = Math.max(1, ...rep.space.map((b) => b.size));
      const section = (title, rows, empty) => `<h2>${title} <span class="muted">(${rows.length})</span></h2>` + (rows.length
        ? `<div class="plist">${rows.slice(0, 300).map((r) => `<a class="pitem" data-id="${esc(r.id)}"><span class="pt">${esc(r.title)}${r.year ? ` (${r.year})` : ""}</span><span class="pd">${esc([r.section, r.detail].filter(Boolean).join(" · "))}</span></a>`).join("")}${rows.length > 300 ? `<div class="muted">${tr("… et {n} autres", { n: fmtNum(rows.length - 300) })}</div>` : ""}</div>`
        : `<div class="muted">${empty}</div>`);
      d.innerHTML = `
        <div class="hero nofan" style="min-height:0">
          <button class="back" title="${tr("Retour")}">←</button>
          <div class="head" style="padding-bottom:8px"><div class="meta"><h1>${tr("Entretien de la médiathèque")}</h1>
          ${rep.total_size ? `<div class="line"><span>${tr("{x} au total", { x: fmtSize(rep.total_size) })}</span></div>` : ""}</div></div>
        </div>
        <div class="body">
          <h2>${tr("Place occupée")}</h2>
          <div class="space">${rep.space.map((b) => `<div class="srow"><span class="sl">${esc(b.category)}</span>
            <span class="sbar"><span style="width:${Math.round(b.size / max * 100)}%"></span></span>
            <span class="sv">${b.size ? fmtSize(b.size) : "—"} · ${fmtNum(b.count)}</span></div>`).join("")}</div>
          ${section(tr("Doublons"), rep.duplicates, tr("Aucun doublon."))}
          ${section(tr("Épisodes manquants"), rep.gaps, tr("Aucune saison incomplète."))}
          ${section(tr("Sans fichier .nfo"), rep.no_nfo, tr("Tout a son .nfo."))}
          ${section(tr("Sans affiche"), rep.no_poster, tr("Tout a son affiche."))}
        </div>`;
      d.scrollTop = 0;
      d.focus();
      if (!this._popHandler) {
        this._popHandler = () => this._closeDetail(true);
        window.addEventListener("popstate", this._popHandler);
      }
      history.pushState({ mediatheque: "maintenance" }, "");
    }

    /* ---------- « À voir » lists ---------- */
    async _loadWatchlist(render) {
      try {
        this._wl = await this._hass.connection.sendMessagePromise({ type: "mediatheque/watchlist", entry_id: this._lib.entry_id });
      } catch (err) { this._wl = this._wl || null; return; }
      if (render) {
        this._renderFilters();
        if (this._kind === WATCH) this._renderGrid(); else this._refreshMarks();
        if (this._detail) { this._keepScroll = true; this._renderDetail(); this._keepScroll = false; }
      }
    }

    /** List shown/edited on this device: chosen user, else the logged-in user. */
    _wlUser() {
      if (!this._wl) return null;
      let saved = null;
      try { saved = localStorage.getItem("mediatheque.wluser"); } catch (e) { /* ignore */ }
      if (saved && this._wl.users.some((u) => u.id === saved)) return saved;
      return this._wl.current;
    }

    _wlUserName() {
      const id = this._wlUser();
      return this._wl?.users.find((u) => u.id === id)?.name || "";
    }

    _watchIds() {
      return new Set(((this._wl?.lists || {})[this._wlUser()] || []).map((e) => e.id));
    }

    _watchAdded(id) {
      return ((this._wl?.lists || {})[this._wlUser()] || []).find((e) => e.id === id)?.added;
    }

    _inWatch(id) {
      if (!this._wl) return false;
      if (!this._watchSet || this._watchSetKey !== `${this._wl.revision}|${this._wlUser()}`) {
        this._watchSet = this._watchIds();
        this._watchSetKey = `${this._wl.revision}|${this._wlUser()}`;
      }
      return this._watchSet.has(id);
    }

    _watchBtn(it) {
      const on = this._inWatch(it.id);
      const mine = this._wlUser() === this._wl.current;
      const who = mine ? "" : ` · ${esc(this._wlUserName())}`;
      const title = mine ? (on ? tr("Retirer de la liste À voir") : tr("Ajouter à la liste À voir"))
        : tr(on ? "Retirer de la liste À voir de {u}" : "Ajouter à la liste À voir de {u}", { u: esc(this._wlUserName()) });
      return `<button class="watchbtn ${on ? "on" : ""}" title="${title}">
        ${on ? tr("★ Dans « À voir »") : tr("☆ À voir")}${who}</button>`;
    }

    async _toggleWatch(it) {
      const add = !this._inWatch(it.id);
      try {
        const res = await this._hass.connection.sendMessagePromise({
          type: "mediatheque/watchlist/set", entry_id: this._lib.entry_id, item_id: it.id, add, user_id: this._wlUser(),
        });
        // Local update right away; the sensor will sync other devices.
        const list = (this._wl.lists[res.user_id] || []).filter((e) => e.id !== it.id);
        if (add) list.unshift({ id: it.id, added: new Date().toISOString() });
        this._wl.lists[res.user_id] = list;
        this._wl.revision = (this._wl.revision || 0) + 0.001;
        this._toast(add ? (this._wlUser() === this._wl.current ? tr("Ajouté à « À voir »") : tr("Ajouté à « À voir » de {u}", { u: this._wlUserName() })) : tr("Retiré de « À voir »"));
        this._renderFilters();
        if (this._kind === WATCH) this._renderGrid(); else this._refreshMarks();
        this._keepScroll = true; this._renderDetail(); this._keepScroll = false;
      } catch (err) { this._toast(tr("Erreur : {e}", { e: err.message || err.code })); }
    }

    /** Update star markers on visible tiles without rebuilding the grid. */
    _refreshMarks() {
      this.shadowRoot.querySelectorAll(".tile[data-id]").forEach((tile) => {
        const on = this._inWatch(tile.dataset.id);
        const mark = tile.querySelector(".wmark");
        if (on && !mark) tile.querySelector(".poster").insertAdjacentHTML("beforeend", `<span class="wmark" title="${tr("À voir")}">★</span>`);
        if (!on && mark) mark.remove();
      });
    }

    /* ---------- Playback on Kodi ---------- */
    async _loadPlayers() {
      try {
        this._players = await this._hass.connection.sendMessagePromise({ type: "mediatheque/players", entry_id: this._lib.entry_id });
      } catch (err) { this._players = this._players || []; }
      return this._players;
    }

    /** Room used by "Lire": chosen on this device, else the default player. */
    _roomId() {
      const players = this._players || [];
      let saved = null;
      try { saved = localStorage.getItem("mediatheque.room"); } catch (e) { /* ignore */ }
      if (saved && players.some((p) => p.entity_id === saved)) return saved;
      return (players.find((p) => p.default) || players[0] || {}).entity_id || null;
    }

    _roomName() {
      const id = this._roomId();
      return (this._players || []).find((p) => p.entity_id === id)?.name || "…";
    }

    async _changeRoom() {
      const players = await this._loadPlayers();
      if (!players.length) { this._toast(tr("Aucun lecteur Kodi configuré (options de l'intégration)")); return; }
      const chosen = await this._choosePlayer(players, tr("Lire sur quelle pièce ?"));
      if (!chosen) return;
      try { localStorage.setItem("mediatheque.room", chosen); } catch (e) { /* ignore */ }
      this._keepScroll = true; this._renderDetail(); this._keepScroll = false;
    }

    async _play(item, episodeId) {
      const players = await this._loadPlayers();
      if (!players.length) { this._toast(tr("Aucun lecteur Kodi configuré (options de l'intégration)")); return; }
      const player = this._roomId();
      const p = players.find((x) => x.entity_id === player);
      const name = p?.name || player;
      // Devices to turn on: the preparation script's boolean fields.
      const fields = this._prepFields(p);
      let prepare = null;
      if (fields.length) {
        prepare = this._prepSaved(player, fields);
        if (!p.ready) {
          prepare = await this._askPrepare(p, fields, prepare);
          if (!prepare) return;
          try { localStorage.setItem(`mediatheque.prep.${player}`, JSON.stringify(prepare)); } catch (e) { /* ignore */ }
        }
      }
      this._toast(p && !p.ready ? tr("Allumage de {x}… la lecture démarrera dès que Kodi répond", { x: name }) : tr("Lancement sur {x}…", { x: name }));
      try {
        const msg = { type: "mediatheque/play", entry_id: this._lib.entry_id, item_id: item.id, player };
        if (episodeId) msg.episode_id = episodeId;
        if (prepare) msg.prepare = prepare;
        const res = await this._hass.connection.sendMessagePromise(msg);
        this._toast(tr("▶ {t} sur {p}", { t: res.title, p: res.player }));
      } catch (err) {
        this._toast(tr("Lecture impossible : {e}", { e: err.message || err.code }));
      }
    }

    _prepFields(p) {
      if (!p?.script) return [];
      const svc = this._hass?.services?.script?.[p.script.split(".")[1]];
      return Object.entries(svc?.fields || {})
        .filter(([, f]) => f && f.selector && "boolean" in f.selector)
        .map(([key, f]) => ({ key, name: f.name || key, desc: f.description || "", def: f.default !== false }));
    }

    _prepSaved(player, fields) {
      let saved = {};
      try { saved = JSON.parse(localStorage.getItem(`mediatheque.prep.${player}`) || "{}"); } catch (e) { /* ignore */ }
      return Object.fromEntries(fields.map((f) => [f.key, typeof saved[f.key] === "boolean" ? saved[f.key] : f.def]));
    }

    _askPrepare(p, fields, current) {
      return new Promise((resolve) => {
        const sheet = document.createElement("div");
        sheet.className = "sheet";
        sheet.innerHTML = `<div class="sheet-box">
          <div class="sheet-title">${tr("Allumer {x}", { x: esc(p.name) })}<div class="muted">${tr("Quels appareils faut-il allumer ?")}</div></div>
          ${fields.map((f) => `<label class="prep"><input type="checkbox" data-k="${esc(f.key)}" ${current[f.key] ? "checked" : ""}>
            <span><span class="pn">${esc(f.name)}</span>${f.desc ? `<span class="ps">${esc(f.desc)}</span>` : ""}</span></label>`).join("")}
          <button class="sheet-go">${tr("▶ Lancer la lecture")}</button>
          <button class="sheet-cancel">${tr("Annuler")}</button></div>`;
        const close = (value) => { sheet.remove(); resolve(value); };
        sheet.addEventListener("click", (e) => {
          if (e.target.closest(".sheet-go")) {
            close(Object.fromEntries([...sheet.querySelectorAll("input[data-k]")].map((i) => [i.dataset.k, i.checked])));
          } else if (e.target === sheet || e.target.closest(".sheet-cancel")) close(null);
        });
        this.shadowRoot.querySelector(".wrap").appendChild(sheet);
        sheet.querySelector(".sheet-go").focus();
      });
    }

    _choosePlayer(players, title) {
      return new Promise((resolve) => {
        const current = this._roomId();
        const sheet = document.createElement("div");
        sheet.className = "sheet";
        sheet.innerHTML = `<div class="sheet-box">
          <div class="sheet-title">${esc(title)}</div>
          ${players.map((p) => `<button class="sheet-item ${p.entity_id === current ? "cur" : ""}" data-player="${esc(p.entity_id)}">
              <span class="dot ${p.ready ? "on" : ""}"></span><span class="pn">${esc(p.name)}${p.default ? ` <span class="def">${tr("par défaut")}</span>` : ""}</span>
              <span class="ps">${p.ready ? tr("prêt") : p.script ? tr("sera allumé") : tr("éteint")}</span></button>`).join("")}
          <button class="sheet-cancel">${tr("Annuler")}</button></div>`;
        const close = (value) => { sheet.remove(); resolve(value); };
        sheet.addEventListener("click", (e) => {
          const b = e.target.closest(".sheet-item");
          if (b) close(b.dataset.player);
          else if (e.target === sheet || e.target.closest(".sheet-cancel")) close(null);
        });
        this.shadowRoot.querySelector(".wrap").appendChild(sheet);
      });
    }

    disconnectedCallback() {
      clearInterval(this._clock);
      if (this._popHandler) window.removeEventListener("popstate", this._popHandler);
      this._popHandler = null;
    }
  }

  customElements.define("mediatheque-panel", MediathequeView);

  /* ---------- Dashboard card ---------- */
  class MediathequeCard extends HTMLElement {
    setConfig(config) {
      this._config = { height: "600px", ...config };
      if (this._view) this._view.remove();
      this._view = null;
    }
    set hass(hass) {
      setLanguage(hass);
      if (!this._view) {
        this.innerHTML = "";
        const card = document.createElement("ha-card");
        if (this._config.title) card.header = this._config.title;
        const view = document.createElement("mediatheque-panel");
        view.setAttribute("card", "");
        view._config = this._config;
        if (this._config.entry_id) view._entryId = this._config.entry_id;
        card.appendChild(view);
        this.appendChild(card);
        this._view = view;
      }
      this._view.hass = hass;
    }
    getCardSize() { return 12; }
    getGridOptions() { return { columns: "full", rows: 8 }; }
    static getStubConfig() { return { height: "600px" }; }
  }
  customElements.define("mediatheque-card", MediathequeCard);

  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "mediatheque-card",
    name: "Médiathèque",
    description: (navigator.language || "").startsWith("fr")
      ? "Films, séries et albums du NAS avec recherche, pochettes et résumés."
      : "Movies, TV shows and albums from your NAS, with search, posters and plots.",
    preview: false,
  });
})();
