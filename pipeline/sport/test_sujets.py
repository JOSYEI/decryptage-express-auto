#!/usr/bin/env python3
"""Tests du rapprochement sujet <-> articles (pipeline/sport/sujets.py).

Titres réels relevés dans la veille du 23/12/2026, pour les quatre sujets du plan
du jour qui donnaient « moins de 2 médias (0) » et bloquaient toute publication.
Usage : python3 pipeline/sport/test_sujets.py
"""
import unittest

from sujets import mots, mots_sujet, articles_du_sujet, sujet_de_repli

ARTICLES = [
    ("Sports.fr", "Mercato: Antonio Nusa au PSG, le prix du transfert est fixé !"),
    ("MadeInFoot", "Mercato PSG - Le RB Leipzig fixe un prix démentiel pour Antonio Nusa"),
    ("L'Équipe", "Nusa ou un autre ? Dénicher le bon profil et ne pas le surpayer, la difficile quête d'un ailier gauche pour Luis Campos et le PSG"),
    ("Foot01", "Le PSG se déplace à Londres, coup de foudre à 65 ME"),
    ("But! Football Club", "PSG Mercato : Paris fonce sur une révélation du Mondial pour remplacer Doué et Kvaratskhelia"),
    ("L'Équipe", "Portés par un Cooper Flagg décisif, les Dallas Mavericks éteignent des Golden State Warriors"),
    ("CANAL+", "Golden State Warriors / Dallas Mavericks"),
    ("SportyTrader", "Pronostic Golden State Warriors - Dallas Mavericks, NBA - 22/12/2026"),
    ("Basket USA", "Les Pistons font tomber la pluie à Oklahoma City"),
    ("TrashTalk", "Match du 22 décembre 2026 : Oklahoma City Thunder vs Detroit Pistons"),
    ("L'Équipe", "NBA : le résumé vidéo de Oklahoma City Thunder - Detroit Pistons | Basket - NBA"),
    ("France 24", "NBA : Detroit se relance face à Oklahoma, Flagg porte encore Dallas"),
    ("Basket USA", "Les jeunes Wizards éclipsent les 40 points d’Immanuel Quickley"),
    ("L'Équipe", "À quelle heure et sur quelle chaîne voir Washington Wizards-Toronto Raptors en NBA ?"),
    ("BeBasket", "Les Wizards s'imposent face aux Raptors et résistent aux 40 points d'Immanuel Quickley"),
]


def pool():
    return [{"media": m, "titre": t, "_m": mots(t), "_ms": mots_sujet(t)} for m, t in ARTICLES]


class TestSujetsDuPlan(unittest.TestCase):
    def test_sigle_court_conserve(self):
        # « psg » fait trois lettres : l'ancien découpage le perdait, le sujet ne matchait plus rien.
        self.assertIn("psg", mots_sujet("transfert psg"))

    def test_transfert_psg(self):
        medias = {x["media"] for x in articles_du_sujet(pool(), "transfert psg")}
        self.assertGreaterEqual(len(medias), 2, medias)
        self.assertIn("Sports.fr", medias)

    def test_warriors_mavericks(self):
        medias = {x["media"] for x in articles_du_sujet(pool(), "warriors – mavericks")}
        self.assertGreaterEqual(len(medias), 2, medias)

    def test_thunder_pistons(self):
        medias = {x["media"] for x in articles_du_sujet(pool(), "thunder – pistons")}
        self.assertGreaterEqual(len(medias), 2, medias)

    def test_wizards_raptors(self):
        medias = {x["media"] for x in articles_du_sujet(pool(), "wizards – raptors")}
        self.assertGreaterEqual(len(medias), 2, medias)

    def test_alias_club(self):
        p = [{"media": "L'Équipe", "titre": "Paris Saint-Germain : Luis Enrique explique son choix",
              "_m": mots("Paris Saint-Germain : Luis Enrique explique son choix"),
              "_ms": mots_sujet("Paris Saint-Germain : Luis Enrique explique son choix")}]
        self.assertEqual(len(articles_du_sujet(p, "PSG")), 1)

    def test_sujet_hors_veille(self):
        self.assertEqual(articles_du_sujet(pool(), "tour de france cyclisme"), [])

    def test_mots_cles_du_modele_restent_stricts(self):
        # Deux mots-clés exigés quand le modèle les fournit : un seul mot commun ne suffit pas.
        self.assertEqual(articles_du_sujet(pool(), "mercato", ["mercato", "entraîneur"]), [])


class TestRepli(unittest.TestCase):
    def test_repli_quand_la_tendance_est_absente(self):
        repli = sujet_de_repli(pool(), [])
        self.assertIsNotNone(repli)
        sujet, lies = repli
        self.assertGreaterEqual(len({x["media"] for x in lies}), 2, sujet)

    def test_repli_ignore_les_sujets_deja_traites(self):
        p = pool()
        deja = [p[0]["titre"]] * 8  # tout ce qui recoupe le premier sujet est écarté
        repli = sujet_de_repli(p, deja)
        if repli:
            self.assertNotEqual(repli[0], p[0]["titre"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
