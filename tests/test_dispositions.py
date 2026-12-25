"""Tests du chargement du corpus, de l'évaluation et des dispositions."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import dispositions as disp  # noqa: E402
from geometrie import charger_yaml  # noqa: E402


def _contexte(repetition: float = 0.0, tempo: float = 60.0) -> disp.ContexteMain:
    modele = charger_yaml(ROOT / "config" / "geometry" / "_modele.yaml")
    ergonomie = charger_yaml(ROOT / "config" / "ergonomie.yaml")
    return disp.ContexteMain(
        modele,
        ergonomie,
        disp.lire_colonnes_accessibles("2-7"),
        repetition_penalite=repetition,
        tempo_bpm=tempo,
    )


def _mapping_identite(ctx: disp.ContexteMain) -> list[int]:
    return list(range(ctx.nb_cles))


def _index(ctx: disp.ContexteMain, cle: str) -> int:
    return ctx.index_cle[cle]


def _groupes(ctx: disp.ContexteMain, evenements: list[tuple[float, float, str]]) -> list:
    """evenements : (debut, fin, clé) -> mapping identité par hauteur relative."""
    par_debut: dict[float, list[tuple[float, int]]] = {}
    for debut, fin, cle in evenements:
        # La hauteur relative importe peu ici : on utilise l'index de clé comme
        # hauteur et un mapping identité pour que la clé soit celle demandée.
        idx = _index(ctx, cle)
        par_debut.setdefault(float(debut), []).append((float(fin), idx))
    return [(debut, sorted(notes)) for debut, notes in sorted(par_debut.items())]


class DispositionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = _contexte()

    def test_noms_et_fenetres(self):
        self.assertEqual(disp.nom_francais_note(60), "do3")
        self.assertEqual(disp.nom_francais_note(36), "do1")
        self.assertEqual(disp.nom_francais_note(84), "do5")
        gauche, droite = disp.fenetres_etendue(31)
        self.assertEqual((gauche[0], gauche[-1]), (36, 66))
        self.assertEqual((droite[0], droite[-1]), (54, 84))
        self.assertEqual(len(set(gauche) & set(droite)), 13)
        with self.assertRaisesRegex(ValueError, "ne suffisent pas"):
            disp.fenetres_etendue(20)

    def test_contexte_accessible_et_paires(self):
        ctx = self.ctx
        self.assertEqual(ctx.nb_cles, 31)
        self.assertEqual(len(ctx.cles_reservees), 8)
        self.assertEqual(len(ctx.paires_indices), 24)
        self.assertEqual(ctx.doigt_par_index[_index(ctx, "c3_l0")], "index")
        self.assertEqual(ctx.doigt_par_index[_index(ctx, "p+3")], "pouce")
        # Une paire autorisée : c3_l0 / c3_l1 ; une paire interdite : c3_l0 / c4_l0.
        self.assertIn(
            tuple(sorted((_index(ctx, "c3_l0"), _index(ctx, "c3_l1")))),
            ctx.paires_indices,
        )
        self.assertNotIn(
            tuple(sorted((_index(ctx, "c3_l0"), _index(ctx, "c4_l0")))),
            ctx.paires_indices,
        )
        with self.assertRaisesRegex(ValueError, "meme_touche_repetee"):
            modele = charger_yaml(ROOT / "config" / "geometry" / "_modele.yaml")
            ergonomie = charger_yaml(ROOT / "config" / "ergonomie.yaml")
            disp.ContexteMain(
                modele,
                ergonomie,
                disp.lire_colonnes_accessibles("2-7"),
                repetition_penalite=None,
            )

    def test_cout_effort_et_distance(self):
        ctx = self.ctx
        mapping = _mapping_identite(ctx)
        # Note isolée sur la touche de repos de l'index : effort 1, pas de distance.
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 1.0, "c3_l0")]), mapping, ctx
        )
        self.assertEqual(res["conflits_accord"], 0)
        self.assertEqual(res["conflits_tenue"], 0)
        self.assertAlmostEqual(res["cout_effort"], 1.0)
        self.assertAlmostEqual(res["cout_distance"], 0.0)
        self.assertAlmostEqual(res["cout_enchainement"], 0.0)

    def test_repetition_rapide_et_penalite_inconnue(self):
        ctx = _contexte(repetition=5.0)
        mapping = _mapping_identite(ctx)
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 1.0, "c3_l0"), (1.0, 1.5, "c3_l0")]), mapping, ctx
        )
        # 1er appui depuis le repos : effort 1. 2e appui rapide : effort 1 + 5 * 2.
        self.assertAlmostEqual(res["cout_effort"], 2.0)
        self.assertAlmostEqual(res["cout_enchainement"], 10.0)
        self.assertAlmostEqual(res["cout_distance"], 0.0)

    def test_geste_meme_doigt_et_multiplicateur_rapide(self):
        ctx = _contexte(repetition=0.0)
        mapping = _mapping_identite(ctx)
        # c3_l0 (effort 1) -> c3_l1 (effort 2), distance 1 pas, même doigt.
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 1.0, "c3_l0"), (1.0, 1.5, "c3_l1")]), mapping, ctx
        )
        # Base du 2e geste : (1*(1+2) + 1*(1^2)) / 1 = 4 ; enchaînement rapide 5*2 = 10.
        self.assertAlmostEqual(res["cout_effort"], 1.0 + 3.0)
        self.assertAlmostEqual(res["cout_distance"], 1.0)
        self.assertAlmostEqual(res["cout_enchainement"], 10.0)

    def test_pause_retour_au_repos(self):
        ctx = _contexte(repetition=0.0)
        mapping = _mapping_identite(ctx)
        # 1.0 noire = 1 s à 60 BPM ; pause de 1 s > retour_repos 0.3 s.
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 1.0, "c3_l0"), (1.0, 2.0, "c4_l0")]), mapping, ctx
        )
        # Le majeur repart de sa touche de repos c4_l0 : même touche, effort 1
        # divisé par son agilité 0.7.
        self.assertAlmostEqual(res["cout_effort"], 1.0 + 1.0 / 0.7)
        self.assertAlmostEqual(res["cout_enchainement"], 0.0)
        self.assertAlmostEqual(res["cout_distance"], 0.0)

    def test_conflits_simultanes_et_tenue(self):
        ctx = self.ctx
        mapping = _mapping_identite(ctx)
        # Paire autorisée c3_l0 / c3_l1, même début et même fin : jouable.
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 1.0, "c3_l0"), (0.0, 1.0, "c3_l1")]), mapping, ctx
        )
        self.assertEqual(res["conflits_accord"], 0)
        self.assertEqual(res["paires_un_doigt"], 1)
        self.assertAlmostEqual(res["cout_distance"], 0.0)
        self.assertAlmostEqual(res["cout_effort"], 1.0 + 2.0)

        # Même paire mais durées différentes : conflit d'accord.
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 1.0, "c3_l0"), (0.0, 2.0, "c3_l1")]), mapping, ctx
        )
        self.assertEqual(res["conflits_accord"], 1)
        self.assertEqual(res["paires_un_doigt"], 0)

        # Note tenue sur l'index puis nouvelle note sur le même doigt.
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 2.0, "c3_l0"), (1.0, 1.5, "c3_l1")]), mapping, ctx
        )
        self.assertEqual(res["conflits_tenue"], 1)
        self.assertEqual(res["conflits_accord"], 0)

        # Deux touches interdites au même doigt : conflit.
        res = disp._evaluer_groupes(
            _groupes(ctx, [(0.0, 1.0, "c3_l0"), (0.0, 1.0, "c3_l2")]), mapping, ctx
        )
        self.assertEqual(res["conflits_accord"], 1)

    def test_chargement_corpus_et_fusion(self):
        ctx = self.ctx
        with tempfile.TemporaryDirectory() as dossier_s:
            racine = Path(dossier_s)
            dossier = racine / "processed"
            dossier.mkdir()
            (racine / "catalogue.csv").write_text(
                "id,compositeur,ecole,format,rythme\n"
                "essai,Test,italien,lilypond,mesure\n",
                encoding="utf-8",
            )
            (dossier / "essai.csv").write_text(
                "piece_id,mesure,debut,duree,midi,orthographe,armure,portee,voix,main,main_origine,ornement\n"
                "essai,1,0,1,60,C4,0,1,1,D,source,non\n"
                "essai,1,0,1/2,60,C4,0,1,2,D,source,non\n"
                "essai,1,1/2,1/2,62,D4,0,1,1,D,source,non\n"
                "essai,1,0,1,36,C2,0,2,1,D,source,non\n"
                "essai,1,,1,64,E4,0,1,1,D,source,non\n"
                "essai,1,0,0,70,Bb4,0,1,1,D,source,note_de_grace\n"
                "essai,1,0,1,90,F#6,0,1,1,D,source,non\n",
                encoding="utf-8",
            )
            pieces, stats = disp.charger_corpus(dossier, racine / "catalogue.csv", ctx)
            self.assertEqual(len(pieces), 1)
            self.assertEqual(stats["notes_de_grace_ecartees"], 1)
            self.assertEqual(stats["lignes_temps_invalides"], 1)
            self.assertEqual(stats["notes_hors_4_octaves"], 1)
            # Le do1 (36) écrit main droite est redistribué à la main gauche.
            self.assertEqual(pieces[0]["notes_par_main"], {"G": 1, "D": 2})
            # Les deux do4 simultanés sont fusionnés en un seul.
            self.assertEqual(stats["unissons_fusionnes"], 1)
            self.assertEqual(stats["notes_analysees_apres_fusion"], 3)

    def test_baselines_et_regularite(self):
        ctx = self.ctx
        baselines = disp.generer_baselines(ctx)
        self.assertEqual(set(baselines), {"standard_lineaire", "janko_adapte", "wicki_hayden_adapte"})
        for nom, mappings in baselines.items():
            for main, mapping in mappings.items():
                self.assertEqual(sorted(mapping), list(range(ctx.nb_cles)), nom)
                self.assertEqual(len(set(mapping)), ctx.nb_cles, nom)
        reg_lin = disp.metriques_regularite(baselines["standard_lineaire"], ctx)["moyenne"]
        reg_wicki = disp.metriques_regularite(baselines["wicki_hayden_adapte"], ctx)["moyenne"]
        self.assertGreater(reg_lin["part_demi_ton_voisin"], reg_wicki["part_demi_ton_voisin"])

    def test_disposition_json_et_html(self):
        ctx = self.ctx
        mapping = _mapping_identite(ctx)
        mappings = {"G": mapping, "D": list(reversed(mapping))}
        with tempfile.TemporaryDirectory() as dossier_s:
            dossier = Path(dossier_s)
            chemin = dossier / "essai.json"
            disp.ecrire_disposition(
                chemin, "essai", "description", "a_tester", "2026-12-24", mappings, ctx
            )
            donnees = json.loads(chemin.read_text(encoding="utf-8"))
            self.assertEqual(len(donnees["touches"]["gauche"]), 39)
            self.assertIn("libre", {v["contenu"] for v in donnees["touches"]["gauche"].values()})
            relu = disp.charger_mapping_disposition(chemin, ctx)
            self.assertEqual(relu, mappings)
            page = dossier / "essai.html"
            disp.ecrire_schema_html(
                ROOT / "config" / "geometry" / "_modele.yaml", chemin, page, titre="Essai"
            )
            self.assertIn("Essai", page.read_text(encoding="utf-8"))

    def test_lecture_et_conversion_keymap_utilisateur(self):
        self.assertEqual(disp.note_keymap_utilisateur_vers_midi("n_do4"), 60)
        self.assertEqual(disp.note_keymap_utilisateur_vers_midi("n_do2"), 36)
        self.assertEqual(disp.note_keymap_utilisateur_vers_midi("n_red5"), 75)
        self.assertEqual(disp.note_keymap_utilisateur_vers_midi("n_red6"), 87)
        with self.assertRaisesRegex(ValueError, "inconnu"):
            disp.note_keymap_utilisateur_vers_midi("n_xyz4")
        keymap = disp.lire_keymap_utilisateur(
            ROOT / "reports" / "dispositions" / "keymap_utilisateur_source.txt"
        )
        self.assertEqual(len(keymap), 58)
        self.assertEqual(keymap[63], 36)
        self.assertEqual(keymap[26], 60)
        self.assertEqual(keymap[24], 87)

    def test_adaptation_keymap_utilisateur(self):
        ctx = self.ctx
        keymap = disp.lire_keymap_utilisateur(
            ROOT / "reports" / "dispositions" / "keymap_utilisateur_source.txt"
        )
        colonnes = disp.lire_colonnes_accessibles("2-7")
        mappings, diagnostic = disp.adapter_keymap_utilisateur(keymap, ctx, colonnes)
        mappings2, _ = disp.adapter_keymap_utilisateur(keymap, ctx, colonnes)
        self.assertEqual(mappings, mappings2)
        for main in ("G", "D"):
            self.assertEqual(sorted(mappings[main]), list(range(ctx.nb_cles)), main)
        # Quatre notes du keymap sortent des fenêtres courantes et sont repliées.
        self.assertEqual(len(diagnostic["notes_hors_fenetre_repliees"]), 4)
        self.assertEqual(
            [n["midi"] for n in diagnostic["notes_manquantes"]["G"]],
            [37, 42, 64, 65, 66],
        )
        self.assertEqual(
            [n["midi"] for n in diagnostic["notes_manquantes"]["D"]],
            [54, 55, 56, 57, 59, 61],
        )
        self.assertIn("c4_l2", diagnostic["doublons"]["G"][ "la♯2" ])
        # Note conservée à sa position d'origine (sol♯1 sur c7_l-1 à gauche).
        self.assertEqual(
            ctx.cles[mappings["G"][44 - 36]], "c7_l-1"
        )
        # Les description et JSON restent sérialisables et relisibles.
        desc = disp.description_keymap_utilisateur(mappings, ctx, diagnostic)
        self.assertIn("keymap", desc)

    def test_optimisation_deterministe(self):
        ctx = _contexte(repetition=0.0)
        # Petit corpus synthétique : deux notes en boucle, l'optimisation doit rester
        # déterministe pour une graine donnée.
        groupes = _groupes(
            ctx,
            [
                (0.0, 0.5, "c3_l0"),
                (0.5, 1.0, "c3_l1"),
                (1.0, 1.5, "c3_l0"),
                (1.5, 2.0, "c3_l1"),
            ],
        )
        piece = {
            "id": "synthetique",
            "compositeur": "Test",
            "ecole": "italien",
            "groupes": {"G": groupes, "D": []},
            "notes_par_main": {"G": 4, "D": 0},
            "notes": 4,
            "poids_objectif": 1.0,
        }
        m1, h1 = disp.optimiser_main([piece], "G", ctx, 1234, 15)
        m2, h2 = disp.optimiser_main([piece], "G", ctx, 1234, 15)
        self.assertEqual(m1, m2)
        self.assertEqual(h1, h2)
        self.assertEqual(sorted(m1), list(range(ctx.nb_cles)))
        # Le terme de régularité est bien pris en compte.
        self.assertGreater(disp.cout_regularite(list(range(ctx.nb_cles)), ctx), 0.0)


if __name__ == "__main__":
    unittest.main()
