"""Tests du schéma 2D interactif du clavier."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import schema_clavier  # noqa: E402
from geometrie import charger_yaml  # noqa: E402

NS_SVG = "{http://www.w3.org/2000/svg}"


class SchemaClavierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modele = charger_yaml(ROOT / "config" / "geometry" / "_modele.yaml")

    def test_preparer_schema_deux_mains(self):
        donnees = schema_clavier.preparer_schema(self.modele)
        self.assertTrue(donnees["geometrie"]["symetrique"])
        self.assertEqual(donnees["geometrie"]["nb_touches_par_main"], 39)
        self.assertEqual(len(donnees["touches"]), 78)
        self.assertEqual(set(donnees["enveloppes"]), {"droite", "gauche"})
        self.assertEqual(len(donnees["enveloppes"]["droite"]), len(donnees["enveloppes"]["gauche"]))
        self.assertEqual(len(donnees["paires"]), 48)  # 24 paires par main
        self.assertIn("deux", donnees["vues"])

        touches = {t["cle"]: t for t in donnees["touches"]}
        # Les coordonnées du modèle restent intactes et servent aux distances.
        self.assertEqual(touches["droite:c3_l0"]["x_original_mm"], 0.0)
        self.assertEqual(touches["gauche:c3_l0"]["x_original_mm"], 0.0)
        self.assertAlmostEqual(touches["droite:p+3"]["x_original_mm"], -58.5)
        self.assertAlmostEqual(touches["droite:p+3"]["y_original_mm"], -49.5)
        # L'affichage sépare les deux moitiés autour de l'espace central (2 pas).
        self.assertAlmostEqual(touches["droite:p+3"]["x"], 19.5)
        self.assertAlmostEqual(touches["gauche:p+3"]["x"], -19.5)
        self.assertAlmostEqual(touches["droite:c3_l-1"]["y"], 19.5)

    def test_espace_central_affichage_seulement(self):
        donnees = schema_clavier.preparer_schema(self.modele, espace_central_mm=50.0)
        touches = {t["cle"]: t for t in donnees["touches"]}
        self.assertAlmostEqual(touches["droite:p+3"]["x"], 25.0)
        self.assertAlmostEqual(touches["gauche:p+3"]["x"], -25.0)
        self.assertAlmostEqual(touches["droite:p+3"]["x_original_mm"], -58.5)
        self.assertEqual(donnees["geometrie"]["espace_central_mm"], 50.0)

    def test_disposition_plate_et_par_main(self):
        plate = schema_clavier.normaliser_disposition(
            {"nom": "plate", "touches": {"c3_l0": "Do3"}}, self.modele
        )
        self.assertEqual(plate["touches"]["droite"]["c3_l0"]["contenu"], "Do3")
        self.assertEqual(plate["touches"]["gauche"]["c3_l0"]["contenu"], "Do3")

        par_main = schema_clavier.normaliser_disposition(
            {
                "nom": "deux_mains",
                "statut": "testé",
                "touches": {
                    "droite": {"c3_l0": {"contenu": "Do4", "couleur": "#FFCC00"}},
                    "gauche": {"c3_l0": "Do3"},
                },
            },
            self.modele,
        )
        self.assertEqual(par_main["statut"], "testé")
        self.assertEqual(par_main["touches"]["droite"]["c3_l0"]["couleur"], "#ffcc00")
        self.assertEqual(par_main["touches"]["gauche"]["c3_l0"]["contenu"], "Do3")

    def test_disposition_invalide(self):
        with self.assertRaisesRegex(ValueError, "touche inconnue"):
            schema_clavier.normaliser_disposition(
                {"touches": {"droite": {"inconnue": "X"}}}, self.modele
            )
        with self.assertRaisesRegex(ValueError, "couleur invalide"):
            schema_clavier.normaliser_disposition(
                {"touches": {"c3_l0": {"couleur": "rouge"}}}, self.modele
            )
        with self.assertRaisesRegex(ValueError, "champ"):
            schema_clavier.normaliser_disposition(
                {"touches": {"c3_l0": {"texte": "Do3"}}}, self.modele
            )
        asymetrique = copy.deepcopy(self.modele)
        asymetrique["symetrique"] = False
        with self.assertRaisesRegex(ValueError, "n'existe pas"):
            schema_clavier.normaliser_disposition(
                {"touches": {"gauche": {"c3_l0": "Do3"}}}, asymetrique
            )

    def test_svg_initial_et_html(self):
        disposition = schema_clavier.normaliser_disposition(
            {
                "nom": "Essai <1>",
                "statut": "testé",
                "touches": {"droite": {"c3_l0": {"contenu": "Do <b>3"}}, "gauche": {}},
            },
            self.modele,
        )
        donnees = schema_clavier.preparer_schema(self.modele, disposition)
        svg = schema_clavier.rendre_svg(donnees)
        racine = ET.fromstring(svg)
        touches = [
            element
            for element in racine.iter()
            if element.tag == NS_SVG + "g"
            and "touche" in (element.get("class") or "").split()
        ]
        self.assertEqual(len(touches), 78)
        self.assertEqual(len(list(racine.iter(NS_SVG + "polygon"))), 2)
        self.assertEqual(len(list(racine.iter(NS_SVG + "line"))), 48)
        self.assertEqual(racine.get("viewBox"), donnees["vues"]["deux"])

        page = schema_clavier.generer_html(donnees)
        self.assertIn("Essai &lt;1&gt;", page)
        self.assertIn('data-cle="droite:c3_l0"', page)
        self.assertIn("Do &lt;b&gt;3", page)
        self.assertNotIn("Do <b>3", page)
        self.assertIn("const DATA = ", page)

        # Le JSON embarqué reste du JSON valide malgré les caractères spéciaux.
        debut = page.index("const DATA = ") + len("const DATA = ")
        fin = page.index(";\n\nconst COULEURS_DOIGTS", debut)
        donnees_lues = json.loads(page[debut:fin])
        self.assertEqual(donnees_lues["disposition"]["nom"], "Essai <1>")

    def test_charger_disposition_et_cli(self):
        with tempfile.TemporaryDirectory() as dossier:
            dossier = Path(dossier)
            chemin_disposition = dossier / "essai.json"
            chemin_disposition.write_text(
                json.dumps(
                    {
                        "nom": "essai_cli",
                        "statut": "testé",
                        "touches": {"droite": {"p0": "Do3"}, "gauche": {}},
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            sortie = dossier / "schema.html"
            code = schema_clavier.main(
                [
                    str(ROOT / "config" / "geometry" / "_modele.yaml"),
                    "--disposition",
                    str(chemin_disposition),
                    "--sortie",
                    str(sortie),
                ]
            )
            self.assertEqual(code, 0)
            contenu = sortie.read_text(encoding="utf-8")
            self.assertIn("essai_cli", contenu)
            self.assertIn("Do3", contenu)


if __name__ == "__main__":
    unittest.main()
