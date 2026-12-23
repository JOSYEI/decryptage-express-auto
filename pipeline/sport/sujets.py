"""Rapprochement d'un sujet (tendance Google ou mots-clés du modèle) avec les titres de la veille."""

import re

STOP = set("pour dans avec cette sont plus tout mais être avoir leur leurs entre après avant contre sans sous très ligue france français française football match saison joueur joueurs équipe club selon alors comme aussi encore".split())

# Sigles et surnoms : la presse écrit rarement « Paris Saint-Germain » en entier.
ALIAS = {
    "psg": {"paris", "saint-germain", "parisien", "parisienne"},
    "om": {"marseille", "marseillais", "olympique"},
    "ol": {"lyon", "lyonnais"},
    "asse": {"saint-etienne", "stephanois"},
    "los": {"lille", "lillois"},
    "ogc": {"nice", "nicois"},
    "srfc": {"rennes", "rennais"},
    "nba": {"nba", "basket"},
    "f1": {"formule", "grand-prix"},
    "ufc": {"ufc", "mma"},
    "xv": {"xv", "rugby"},
}


def mots(t):
    """Mots significatifs d'un texte (4 lettres et plus)."""
    return {w for w in re.findall(r"[a-zàâçéèêëîïôûùüÿ0-9]{4,}", (t or "").lower()) if w not in STOP}


def _bruts(t):
    """Mots du sujet avant développement des alias."""
    return {w for w in re.findall(r"[a-zàâçéèêëîïôûùüÿ0-9]{2,}", (t or "").lower())
            if (len(w) >= 4 and w not in STOP) or w in ALIAS}


def mots_sujet(t):
    """Comme mots(), mais garde les sigles courts (psg, om, nba) et les développe en alias."""
    bruts = _bruts(t)
    gardes = set(bruts)
    for w in bruts:
        gardes |= ALIAS.get(w, set())
    return gardes - STOP


def articles_du_sujet(pool, sujet, mots_cles=None):
    """Articles de la veille rattachés au sujet, les plus proches d'abord.

    Un sujet de plan (« transfert psg ») vient d'une tendance Google : il est court et
    parfois réduit à deux mots, donc un seul mot partagé suffit à le rattacher. Les
    mots-clés fournis par le modèle sont plus nombreux : on exige alors deux mots communs.
    """
    ref = mots_sujet(sujet) | mots(" ".join(mots_cles or []))
    if not ref:
        return []
    # Le seuil se juge sur le sujet d'origine, pas sur les alias qu'il a développés.
    seuil = 2 if mots_cles else (1 if len(_bruts(sujet)) <= 3 else 2)
    notes = [(len(set(x.get("_ms") or x.get("_m") or ()) & ref), x) for x in pool]
    return [x for n, x in sorted(notes, key=lambda p: -p[0]) if n >= seuil]


def sujet_de_repli(pool, deja):
    """Meilleur sujet déjà recoupé par la presse quand la tendance du plan n'a aucun article."""
    for x in pool[:10]:
        if any(len(x["_m"] & mots(d)) >= 3 for d in deja):
            continue
        essai = articles_du_sujet(pool, x["titre"], sorted(x["_m"]))
        if len({y["media"] for y in essai}) >= 2:
            return x["titre"], essai
    return None
