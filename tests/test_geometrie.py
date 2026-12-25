"""Tests de la géométrie, des paires à un doigt et du coût d'un geste."""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from geometrie import (  # noqa: E402
    agilite_doigt,
    charger_yaml,
    cout_geste,
    cout_paire_simultane,
    cout_repetition,
    doigt_touche,
    effort_touche,
    paires_un_doigt,
    positions,
    touche_repos_doigt,
    valider_modele,
)


PAIRES_ATTENDUES = {
    ("c2_l-1", "c2_l0"),
    ("c2_l0", "c2_l1"),
    ("c2_l0", "c3_l0"),
    ("c3_l-1", "c3_l0"),
    ("c3_l0", "c3_l1"),
    ("c3_l1", "c3_l2"),
    ("c4_l-1", "c4_l0"),
    ("c4_l0", "c4_l1"),
    ("c4_l1", "c4_l2"),
    ("c5_l-1", "c5_l0"),
    ("c5_l0", "c5_l1"),
    ("c5_l1", "c5_l2"),
    ("c6_l-1", "c6_l0"),
    ("c6_l0", "c6_l1"),
    ("c6_l0", "c7_l0"),
    ("c6_l1", "c6_l2"),
    ("c7_l-1", "c7_l0"),
    ("c7_l0", "c7_l1"),
    ("p-1", "p-2"),
    ("p-1", "p0"),
    ("p-2", "p-3"),
    ("p+1", "p+2"),
    ("p+1", "p0"),
    ("p+2", "p+3"),
}


class GeometrieTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modele = charger_yaml(ROOT / "config" / "geometry" / "_modele.yaml")
        cls.ergonomie = charger_yaml(ROOT / "config" / "ergonomie.yaml")

    def ergonomie_test(self):
        return {
            "deplacement": {
                "poids_effort": 1.0,
                "poids_deplacement": 2.0,
                "exposant": 2.0,
                "retour_repos_s": 1.0,
            }
        }

    def test_positions(self):
        pos = positions(self.modele)
        self.assertEqual(pos["c3_l0"], (0.0, 0.0))
        self.assertEqual(pos["c4_l0"], (19.5, 0.0))
        self.assertEqual(pos["c3_l2"], (0.0, 39.0))
        self.assertEqual(pos["c3_l-1"], (0.0, -19.5))
        self.assertAlmostEqual(pos["p0"][0], 0.0)
        self.assertAlmostEqual(pos["p0"][1], -40.5)
        self.assertAlmostEqual(pos["p+1"][0], -19.5)
        self.assertAlmostEqual(pos["p+1"][1], -42.5)
        self.assertAlmostEqual(pos["p-3"][0], 58.5)
        self.assertAlmostEqual(pos["p-3"][1], -40.5)

    def test_paires_un_doigt(self):
        paires = paires_un_doigt(self.modele)
        self.assertEqual(len(paires), 24)
        self.assertEqual(set(paires), PAIRES_ATTENDUES)
        for a, b in paires:
            self.assertEqual(doigt_touche(self.modele, a), doigt_touche(self.modele, b))
        self.assertNotIn(("c3_l0", "c4_l0"), set(paires))
        self.assertNotIn(("c2_l-1", "c2_l1"), set(paires))

    def test_liste_explicite_et_paire_interdite(self):
        modele = copy.deepcopy(self.modele)
        modele["deux_touches_un_doigt"] = [["c3_l0", "c3_l1"]]
        self.assertEqual(paires_un_doigt(modele), [("c3_l0", "c3_l1")])
        modele["deux_touches_un_doigt"] = [["c3_l0", "c4_l0"]]
        with self.assertRaises(ValueError):
            paires_un_doigt(modele)

    def test_touches_de_repos(self):
        self.assertEqual(touche_repos_doigt(self.modele, "index"), "c3_l0")
        self.assertEqual(touche_repos_doigt(self.modele, "majeur"), "c4_l0")
        self.assertEqual(touche_repos_doigt(self.modele, "annulaire"), "c5_l0")
        self.assertEqual(touche_repos_doigt(self.modele, "auriculaire"), "c6_l0")
        self.assertEqual(touche_repos_doigt(self.modele, "pouce"), "p0")

    def test_cout_geste_somme_et_distance(self):
        ergo = self.ergonomie_test()
        # c3_l0 effort 1, c3_l1 effort 2, distance 1 pas.
        self.assertAlmostEqual(cout_geste(self.modele, ergo, "index", "c3_l0", "c3_l1"), 5.0)
        self.assertAlmostEqual(cout_geste(self.modele, ergo, "index", "c3_l1", "c3_l0"), 5.0)
        # c3_l2 effort 5, distance 2 pas.
        self.assertAlmostEqual(cout_geste(self.modele, ergo, "index", "c3_l0", "c3_l2"), 14.0)
        # Mêmes efforts (7), mais sauts de 1 et 3 pas : la distance compte.
        self.assertAlmostEqual(cout_geste(self.modele, ergo, "index", "c3_l2", "c3_l1"), 9.0)
        self.assertAlmostEqual(cout_geste(self.modele, ergo, "index", "c3_l2", "c3_l-1"), 25.0)
        # L'agilité divise le coût.
        self.assertAlmostEqual(cout_geste(self.modele, ergo, "majeur", "c4_l0", "c4_l1"), 5.0 / 0.7)

    def test_paire_simultane(self):
        ergo = self.ergonomie_test()
        # Même somme que le geste, sans terme de distance.
        self.assertAlmostEqual(cout_paire_simultane(self.modele, ergo, "c3_l0", "c3_l1"), 3.0)
        self.assertAlmostEqual(
            cout_paire_simultane(self.modele, ergo, "p-3", "p-2"),
            10.0 / agilite_doigt(self.modele, "pouce"),
        )
        with self.assertRaises(ValueError):
            cout_paire_simultane(self.modele, ergo, "c3_l0", "c2_l-1")
        with self.assertRaises(ValueError):
            cout_paire_simultane(self.modele, ergo, "c3_l0", "c4_l0")

    def test_repetition_sans_double_effort(self):
        ergo = self.ergonomie_test()
        self.assertAlmostEqual(cout_repetition(self.modele, ergo, "index", "c3_l1"), 2.0)
        with self.assertRaises(ValueError):
            cout_geste(self.modele, ergo, "index", "c3_l1", "c3_l1")

    def test_valeurs_inconnues(self):
        modele = copy.deepcopy(self.modele)
        modele["touches_pouce"][0]["effort"] = None
        ergonomie = copy.deepcopy(self.ergonomie)
        ergonomie["deplacement"]["poids_effort"] = None
        with self.assertRaisesRegex(ValueError, "p-3"):
            effort_touche(modele, "p-3")
        with self.assertRaisesRegex(ValueError, "poids_effort"):
            cout_geste(self.modele, ergonomie, "index", "c3_l0", "c3_l1")
        with self.assertRaisesRegex(ValueError, "p-3"):
            cout_paire_simultane(modele, self.ergonomie_test(), "p-3", "p-2")

    def test_validation_et_agilite(self):
        resultat = valider_modele(self.modele, self.ergonomie)
        # Une seule main décrite ; l'autre est obtenue par miroir.
        self.assertEqual(resultat["touches"], 39)
        self.assertEqual(len(resultat["paires"]), 24)
        self.assertIn("ergonomie.enchainements.meme_touche_repetee", resultat["nulls"])
        self.assertNotIn("ergonomie.deplacement.poids_effort", resultat["nulls"])
        self.assertNotIn("geometrie.sens_pouce", resultat["nulls"])
        self.assertEqual(agilite_doigt(self.modele, "index"), 1.0)


if __name__ == "__main__":
    unittest.main()
