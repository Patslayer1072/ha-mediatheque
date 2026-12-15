# -*- coding: utf-8 -*-
"""Phrases of the home screen of the « Médiathèque » skin.

pick(style, name, ctx, now) -> (title, line, author)

    style   0 classique, 1 citations, 2 rigolo, 3 mélange
    name    first name, or "" for « Famille » (the greeting then has no name)
    ctx     figures of the library: films, series, lists [(name, count)]

In the templates {p} is " Patrick" (or nothing) and {v} is ", Patrick" (or nothing).
"""
import datetime
import random

CLASSIC, QUOTES, FUN, MIX = 0, 1, 2, 3

QUOTES_LIST = [
    ("Rien ne sert de courir ; il faut partir à point.", "Jean de La Fontaine"),
    ("La raison du plus fort est toujours la meilleure.", "Jean de La Fontaine"),
    ("On a souvent besoin d'un plus petit que soi.", "Jean de La Fontaine"),
    ("Patience et longueur de temps font plus que force ni que rage.", "Jean de La Fontaine"),
    ("Le cœur a ses raisons que la raison ne connaît point.", "Blaise Pascal"),
    ("Il faut manger pour vivre, et non pas vivre pour manger.", "Molière, L'Avare"),
    ("Le mieux est l'ennemi du bien.", "Voltaire"),
    ("Il faut cultiver notre jardin.", "Voltaire, Candide"),
    ("Je peux résister à tout, sauf à la tentation.", "Oscar Wilde"),
    ("Ce que l'on conçoit bien s'énonce clairement.", "Nicolas Boileau"),
    ("Vingt fois sur le métier remettez votre ouvrage.", "Nicolas Boileau"),
    ("À vaincre sans péril, on triomphe sans gloire.", "Pierre Corneille, Le Cid"),
    ("Je pense, donc je suis.", "René Descartes"),
    ("L'essentiel est invisible pour les yeux.", "Antoine de Saint-Exupéry"),
    ("Tout vient à point à qui sait attendre.", "Proverbe"),
    ("Petit à petit, l'oiseau fait son nid.", "Proverbe"),
    ("Après la pluie, le beau temps.", "Proverbe"),
    ("Qui vivra verra.", "Proverbe"),
    ("Il n'y a pas de fumée sans feu.", "Proverbe"),
    ("Les absents ont toujours tort.", "Proverbe"),
    ("Chose promise, chose due.", "Proverbe"),
    ("La nuit porte conseil.", "Proverbe"),
]

# (title, line) ; the title holds the greeting, the line the joke
FUN_ANY = [
    ("{hello}{p} !", "Le pop-corn est prêt ? Kodi, lui, l'est."),
    ("{hello}{p} !", "Bienvenue ! Les spoilers restent à la porte."),
    ("{hello}{p} !", "La chaise de bureau peut attendre. Le canapé, non."),
    ("{hello}{p} !", "Encore un épisode ? Personne ne juge ici. Enfin, presque."),
    ("{hello}{p} !", "La télécommande a été retrouvée. C'est déjà une victoire."),
    ("{hello}{p} !", "Rappel : « juste un épisode » n'a jamais été vrai."),
    ("{hello}{p} !", "Ici, on ne zappe pas : on choisit. Longtemps."),
    ("{hello}{p} !", "Coussins en place, plaid à portée : la séance peut commencer."),
    ("{hello}{p} !", "Les génériques de fin ont des sentiments aussi. Parfois."),
    ("{hello}{p} !", "Conseil du jour : le bouton Pause existe pour les pauses pipi."),
    ("{hello}{p} !", "Silence dans la salle, les téléphones en mode avion."),
    ("{hello}{p} !", "Ce soir au programme : un film. Lequel ? Grande question."),
    ("{hello}{p} !", "Les chips sont dans le placard. Vous n'avez rien entendu."),
    ("{hello}{p} !", "Aucun abonnement, aucune pub. Le luxe, quoi."),
    ("{hello}{p} !", "Le NAS ronronne, tout va bien."),
    ("{hello}{p} !", "Au hasard, c'est un peu comme le loto. Sauf qu'on gagne à chaque fois."),
]
FUN_DATA = [
    ("{hello}{p} !", "{films} films, et vous allez encore hésiter vingt minutes."),
    ("{hello}{p} !", "{series} séries. Statistiquement, il y en a une que vous n'avez pas finie."),
    ("{hello}{p} !", "{films} films. À deux par soir, rendez-vous dans {years} ans."),
    ("{hello}{p} !", "{wl_name} a {wl_count} titres à voir. Pas d'ennui en vue cet hiver."),
    ("{hello}{p} !", "{wl_count} titres dans la liste de {wl_name}. Il va falloir s'organiser."),
]
FUN_TIME = {
    "night": [
        ("Encore debout{v} ?", "Dernier épisode, promis ?"),
        ("Il est tard{v}.", "Les héros dorment aussi, vous savez."),
        ("Bonsoir{p}… ou bonjour ?", "À cette heure-ci, c'est difficile à dire."),
    ],
    "morning": [
        ("Bonjour{p} !", "Un film avant le café, c'est permis ?"),
        ("Bonjour{p} !", "Le matin, on dit « documentaire ». Ça fait sérieux."),
        ("Debout{v} !", "Le canapé n'est pas encore chaud, mais ça vient."),
    ],
    "noon": [
        ("Bon appétit{p} !", "Un épisode de 20 minutes, ça tient dans la pause."),
        ("Bon appétit{p} !", "Attention aux miettes sur la télécommande."),
    ],
    "afternoon": [
        ("Bon après-midi{p} !", "Une petite sieste devant un film ? On appelle ça « se reposer les yeux »."),
        ("Bon après-midi{p} !", "Le goûter est autorisé pendant la séance."),
    ],
    "evening": [
        ("Bonsoir{p} !", "Le canapé vous attendait."),
        ("Bonsoir{p} !", "La soirée commence. Le choix du film, lui, peut durer."),
        ("Bonsoir{p} !", "Pyjama : facultatif. Plaid : recommandé."),
    ],
}


def period(now):
    h = now.hour
    if h < 5:
        return "night"
    if h < 11:
        return "morning"
    if h < 14:
        return "noon"
    if h < 18:
        return "afternoon"
    return "evening"


def hello(now):
    h = now.hour
    if 5 <= h < 12:
        return "Bonjour"
    if 12 <= h < 18:
        return "Bon après-midi"
    return "Bonsoir"


def _special(now):
    """Phrases of the day (season, weekday): (title, line) list."""
    out = []
    d, wd, h = now.date(), now.weekday(), now.hour
    if d.month == 12 and d.day < 24:
        left = (datetime.date(d.year, 12, 24) - d).days
        out.append(("{hello}{p} !", "Plus que %d jours avant Noël, soit environ %d films de Noël." % (left, max(1, left // 2))))
    if d.month == 12 and d.day in (24, 25):
        out.append(("Joyeux Noël{p} !", "Un classique de Noël s'impose. Les autres films attendront."))
    if d.month == 12 and d.day == 31:
        out.append(("{hello}{p} !", "Dernier film de l'année : choisissez bien."))
    if d.month == 1 and d.day == 1:
        out.append(("Bonne année{p} !", "Résolution : finir les séries commencées en %d." % (d.year - 1)))
    if wd == 4 and h >= 17:
        out.append(("Vendredi soir{v} !", "La télécommande est à vous."))
    if wd == 5:
        out.append(("Samedi{v} !", "Pas de réveil demain : double programme autorisé."))
    if wd == 6 and 12 <= h < 19:
        out.append(("{hello}{p} !", "Dimanche pluvieux ou pas, c'est un dimanche à film."))
    if wd == 0 and h < 12:
        out.append(("Bonjour{p}.", "Lundi matin. Courage, vendredi arrive."))
    return out


def _fmt(n):
    return "{:,}".format(int(n)).replace(",", " ")


def _fun(now, ctx, rnd):
    pool = list(FUN_ANY) + FUN_TIME[period(now)] * 2 + _special(now) * 3
    data = {}
    if ctx.get("films"):
        data["films"] = _fmt(ctx["films"])
        data["years"] = max(1, round(ctx["films"] / 2 / 365))
    if ctx.get("series"):
        data["series"] = _fmt(ctx["series"])
    lists = [(n, c) for n, c in ctx.get("lists") or [] if c >= 5]
    if lists:
        name, count = rnd.choice(lists)
        data.update(wl_name=name, wl_count=count)
    for title, line in FUN_DATA:
        try:
            pool.append((title, line.format(**data)))
        except (KeyError, IndexError):
            pass
    return pool


def pick(style, name, ctx=None, now=None, avoid=None, rnd=random):
    """(title, line, author). ``avoid``: the line shown just before, not repeated."""
    ctx = ctx or {}
    now = now or datetime.datetime.now()
    names = {"p": (" " + name) if name else "", "v": (", " + name) if name else "", "hello": hello(now)}
    if style == CLASSIC:
        return "{hello}{p}".format(**names), "", ""
    if style == MIX:
        style = rnd.choice((QUOTES, FUN, FUN))
    if style == QUOTES:
        pool = [q for q in QUOTES_LIST if q[0] != avoid] or QUOTES_LIST
        line, author = rnd.choice(pool)
        return "{hello}{p}".format(**names), line, author
    pool = _fun(now, ctx, rnd)
    pool = [f for f in pool if f[1] != avoid] or pool
    title, line = rnd.choice(pool)
    return title.format(**names), line, ""
