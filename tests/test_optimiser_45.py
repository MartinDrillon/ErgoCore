"""Tests du moteur d'optimisation sur 4,5 octaves (sol0..do5, MIDI 31..84)."""
import random
import sys
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))

import dispositions as d
import optimiser_45_octaves as o45


class TestContexteEtEnsembles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = o45.construire_contexte(
            RACINE / "config/geometry/_modele.yaml",
            RACINE / "config/ergonomie.yaml",
            tempo_bpm=60.0,
            repetition_penalite=0.0,
            inversion_armure=False,
        )
        cls.S_G, cls.S_D = o45.ensembles_intermediaires(cls.ctx.nb_cles)

    def test_contexte_74_touches_et_commandes(self):
        self.assertEqual(self.ctx.nb_cles, 37)
        for commande in o45.COMMANDES_DEFAUT:
            self.assertNotIn(commande, self.ctx.cles)
        self.assertEqual(len(self.ctx.cles), len(set(self.ctx.cles)))

    def test_ensembles_intermediaires(self):
        S_G, S_D = self.S_G, self.S_D
        self.assertEqual(len(S_G), 37)
        self.assertEqual(len(S_D), 37)
        self.assertEqual(len(S_G & S_D), 20)
        self.assertEqual(set(range(31, 62)), set(range(31, 62)) & S_G)
        self.assertTrue(set(range(62, 85)) <= S_D)
        self.assertEqual(S_G | S_D, set(range(31, 85)))
        self.assertEqual(min(S_G & S_D), 48)
        self.assertEqual(max(S_G & S_D), 67)

    def test_doublons_pertinents_respectent_la_regle_des_clefs(self):
        # Poids synthétiques pour vérifier la sélection.
        piece = {
            "id": "p", "compositeur": "C", "ecole": "E", "recueil": "R",
            "notes": 54, "poids_objectif": 1.0,
            "evenements": [
                (Fraction(i), Fraction(i + 1), pos, "G" if pos <= 61 else "D")
                for i, pos in enumerate(range(31, 85))
            ],
        }
        candidats = o45.candidats_doublons_pertinents([piece], self.ctx.nb_cles)
        self.assertGreaterEqual(len(candidats), 2)
        for nom, S_G, S_D in candidats:
            self.assertEqual(len(S_G), 37, nom)
            self.assertEqual(len(S_D), 37, nom)
            self.assertTrue(set(range(31, 62)) <= S_G, nom)
            self.assertTrue(set(range(62, 85)) <= S_D, nom)
            self.assertEqual(len(S_G & S_D), 20, nom)
            self.assertEqual(S_G | S_D, set(range(31, 85)), nom)

    def test_mapping_verifie(self):
        S = self.S_G
        mapping = [-1] * o45.NB_POSITIONS
        for pos, cle in zip(sorted(S), range(self.ctx.nb_cles)):
            mapping[pos - o45.BASE] = cle
        o45.verifier_mapping(mapping, S, self.ctx.nb_cles)
        mapping[sorted(S)[0] - o45.BASE] = mapping[sorted(S)[1] - o45.BASE]
        with self.assertRaises(ValueError):
            o45.verifier_mapping(mapping, S, self.ctx.nb_cles)


class TestGroupesEtEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = o45.construire_contexte(
            RACINE / "config/geometry/_modele.yaml",
            RACINE / "config/ergonomie.yaml",
            tempo_bpm=60.0,
            repetition_penalite=0.0,
            inversion_armure=False,
        )
        cls.S_G, cls.S_D = o45.ensembles_intermediaires(cls.ctx.nb_cles)

    def _piece(self):
        return {
            "id": "test", "compositeur": "C", "ecole": "E", "recueil": "R",
            "notes": 4, "poids_objectif": 1.0,
            "evenements": [
                (Fraction(0), Fraction(2), 50, "G"),
                (Fraction(0), Fraction(1), 64, "D"),
                (Fraction(1), Fraction(2), 50, "G"),
                (Fraction(2), Fraction(3), 62, "G"),
            ],
        }

    def test_groupes_routage_et_fusion(self):
        piece = self._piece()
        g = o45.construire_groupes(piece, self.S_G, self.S_D)
        # 50 (source G) reste à gauche, 64 (source D) à droite,
        # 62 (source G) est dans S_G (31..67) -> reste à gauche.
        # Les deux notes de 50 qui se chevauchent sont fusionnées en une tenue.
        self.assertEqual(g["G"], [(0.0, [(2.0, 50 - 31)]),
                                  (2.0, [(3.0, 62 - 31)])])
        self.assertEqual(g["D"], [(0.0, [(1.0, 64 - 31)])])

    def test_groupes_unissons_fusionnes(self):
        piece = {
            "id": "u", "compositeur": "C", "ecole": "E", "recueil": "R",
            "notes": 2, "poids_objectif": 1.0,
            "evenements": [
                (Fraction(0), Fraction(3), 60, "G"),
                (Fraction(1), Fraction(2), 60, "G"),
            ],
        }
        g = o45.construire_groupes(piece, self.S_G, self.S_D)
        self.assertEqual(g["G"], [(0.0, [(3.0, 29)])])

    def test_evaluation_etendue_egale_simulateur_officiel(self):
        piece = self._piece()
        mappings = {}
        for main, S in (("G", self.S_G), ("D", self.S_D)):
            m = [-1] * o45.NB_POSITIONS
            for i, pos in enumerate(sorted(S)):
                m[pos - o45.BASE] = i % self.ctx.nb_cles
            # permutation valide des touches
            cles = list(range(self.ctx.nb_cles))
            random.Random(3).shuffle(cles)
            for pos, cle in zip(sorted(S), cles):
                m[pos - o45.BASE] = cle
            mappings[main] = m
        ev = o45.evaluer_etendu(
            [piece], mappings, self.ctx, self.S_G, self.S_D, redistribuer=False
        )
        g = o45.construire_groupes(piece, self.S_G, self.S_D)
        rg = d._evaluer_groupes(g["G"], mappings["G"], self.ctx)
        rd = d._evaluer_groupes(g["D"], mappings["D"], self.ctx)
        notes_evaluees = rg["notes"] + rd["notes"]
        self.assertEqual(notes_evaluees, 3)  # les deux notes de 50 sont fusionnées
        self.assertAlmostEqual(
            ev["global_brut"]["conflits_pour_1000_notes"],
            1000.0 * (rg["conflits_accord"] + rg["conflits_tenue"] + rd["conflits_accord"] + rd["conflits_tenue"]) / notes_evaluees,
            places=9,
        )
        self.assertAlmostEqual(
            ev["global_brut"]["cout_ergo_par_note"],
            (rg["cout_effort"] + rg["cout_distance"] + rg["cout_enchainement"] + rg["cout_paires_doigts"]
             + rd["cout_effort"] + rd["cout_distance"] + rd["cout_enchainement"] + rd["cout_paires_doigts"]) / notes_evaluees,
            places=9,
        )

    def test_redistribution_deplace_une_note_commune_en_conflit(self):
        # Deux touches du même doigt pour créer un conflit à gauche.
        par_doigt = {}
        for i, doigt in enumerate(self.ctx.doigts):
            par_doigt.setdefault(doigt, []).append(i)
        memes = [cles for cles in par_doigt.values() if len(cles) >= 2][0]
        cle_a, cle_b = memes[0], memes[1]
        if (cle_a, cle_b) in self.ctx.paires_indices:
            # choisit une paire non autorisée
            for cle_b in memes[1:]:
                if (cle_a, cle_b) not in self.ctx.paires_indices:
                    break
        piece = {
            "id": "r", "compositeur": "C", "ecole": "E", "recueil": "R",
            "notes": 2, "poids_objectif": 1.0,
            "evenements": [
                (Fraction(0), Fraction(2), 60, "G"),
                (Fraction(0), Fraction(2), 50, "G"),
            ],
        }
        mappings = {m: [-1] * o45.NB_POSITIONS for m in ("G", "D")}
        mappings["G"][60 - 31] = cle_a
        mappings["G"][50 - 31] = cle_b
        mappings["D"][60 - 31] = 0
        groupes = o45.construire_groupes(piece, self.S_G, self.S_D)
        resultat, changes = o45.redistribuer_etendu(
            groupes, mappings, self.ctx, self.S_G, self.S_D
        )
        self.assertEqual(changes, 1)
        self.assertEqual([pos for _, acc in resultat["D"] for _, pos in acc], [60 - 31])
        self.assertEqual([pos for _, acc in resultat["G"] for _, pos in acc], [50 - 31])


class TestModeleQAP(unittest.TestCase):
    def test_delta_egale_difference_valeur_totale(self):
        ctx = o45.construire_contexte(
            RACINE / "config/geometry/_modele.yaml",
            RACINE / "config/ergonomie.yaml",
            tempo_bpm=60.0,
            repetition_penalite=0.0,
            inversion_armure=False,
        )
        S = set(range(50, 56))  # six positions suffisent pour un test
        stats = {
            "freq": Counter({50 - 31: 0.2, 52 - 31: 0.1, 55 - 31: 0.3}),
            "tenues": Counter({(50 - 31, 52 - 31): 0.05}),
            "accords": Counter({(50 - 31, 52 - 31): 0.04, (52 - 31, 55 - 31): 0.02}),
            "synchrones": Counter({(50 - 31, 52 - 31): 0.01}),
            "proches": Counter({(50 - 31, 55 - 31): 0.06}),
            "suites": Counter({(50 - 31, 52 - 31): 0.03}),
        }
        modele = o45.ModeleQAP(ctx, S, stats, priorite=20.0)
        rng = random.Random(7)
        for _ in range(5):
            assign = [-1] * o45.NB_POSITIONS
            cles = list(range(ctx.nb_cles))
            rng.shuffle(cles)
            for pos, cle in zip(sorted(S), cles):
                assign[pos - 31] = cle
            avant = modele.valeur_totale(assign)
            ra, rb = rng.sample([p - 31 for p in sorted(S)], 2)
            dv = modele.delta(assign, ra, rb)
            assign[ra], assign[rb] = assign[rb], assign[ra]
            apres = modele.valeur_totale(assign)
            self.assertAlmostEqual(dv, apres - avant, places=9)


if __name__ == "__main__":
    unittest.main()
