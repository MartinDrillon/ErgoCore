"""Tests de la génération du fichier regles.txt pour LilyCore."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import dispositions as disp  # noqa: E402
import regles_lilycore as regles  # noqa: E402
from geometrie import charger_yaml  # noqa: E402


GEOMETRIE_PONT_MINIMALE = """version: 1
keys:
  - {clavicore_pos: 25, bepo_label: "TAB", role: play, hand: left}
  - {clavicore_pos: 26, bepo_label: "à", role: play, hand: left}
  - {clavicore_pos: 36, bepo_label: "ç", role: toggle_music_layer, hand: right}
  - {clavicore_pos: 49, bepo_label: "w", role: play, hand: left}
  - {clavicore_pos: 60, bepo_label: "w", role: play, hand: right}
  - {clavicore_pos: 70, bepo_label: "RShift", role: play, hand: right}
"""

MODELE_REGLES = """# modèle de test
groupe_debut = (
groupe_fin   = )
ordre_groupe = grave_aigu
repli        = ✕
ornement.trill = +1 | 0 +1 0
do2 = ancien
ClefFa do4 = ancien
"""


def _contexte() -> disp.ContexteMain:
    modele = charger_yaml(ROOT / "config" / "geometry" / "_modele.yaml")
    ergonomie = charger_yaml(ROOT / "config" / "ergonomie.yaml")
    return disp.ContexteMain(
        modele,
        ergonomie,
        disp.lire_colonnes_accessibles("2-7"),
        repetition_penalite=0.0,
        tempo_bpm=60.0,
    )


def _ecrire(path: Path, contenu: str) -> Path:
    path.write_text(contenu, encoding="utf-8")
    return path


def _mappings_meme_note(
    ctx: disp.ContexteMain, midi: int = 60, pos_g: int = 26, pos_d: int = 70
) -> dict[str, list[int]]:
    """Mappings où la même note est placée sur la touche gauche et droite données."""
    correspondance = disp._position_physique_vers_modele(ctx, ctx.colonnes_accessibles)
    gauche, droite = disp.fenetres_etendue(ctx.nb_cles)
    mappings = {"G": list(range(ctx.nb_cles)), "D": list(range(ctx.nb_cles))}
    for main, pos, fenetre in (("G", pos_g, gauche), ("D", pos_d, droite)):
        pitch = midi - fenetre[0]
        cle_idx = ctx.index_cle[correspondance[pos]]
        mappings[main][pitch], mappings[main][cle_idx] = (
            mappings[main][cle_idx],
            mappings[main][pitch],
        )
    return mappings


class ReglesLilycoreTests(unittest.TestCase):
    def test_noms_scientifiques(self):
        self.assertEqual(regles.nom_lilycore(36), "do2")
        self.assertEqual(regles.nom_lilycore(60), "do4")
        self.assertEqual(regles.nom_lilycore(61), "do#4")
        self.assertEqual(regles.nom_lilycore(63), "ré#4")
        self.assertEqual(regles.nom_lilycore(84), "do6")
        self.assertEqual(regles.nom_lilycore(32), "sol#1")
        self.assertEqual(regles.nom_lilycore(85), "do#6")
        with self.assertRaisesRegex(ValueError, "plage"):
            regles.nom_lilycore(-1)

    def test_plage_etendue_45_octaves(self):
        cles_pont = [
            {"clavicore_pos": 25, "bepo_label": "TAB", "role": "play", "hand": "left"},
            {"clavicore_pos": 70, "bepo_label": "RShift", "role": "play", "hand": "right"},
        ]
        texte, diagnostic = regles.generer_section_notes_lilycore(
            {25: 32, 70: 85}, cles_pont, midi_min=32, midi_max=85
        )
        self.assertIn("sol#1    = ↹", texte)
        self.assertIn("do#6     = ⥓", texte)
        self.assertEqual(diagnostic["notes_ecrites"], 2)
        self.assertEqual(diagnostic["midi_min"], 32)
        self.assertEqual(diagnostic["midi_max"], 85)

    def test_symboles_speciaux_et_double_w(self):
        cles = [
            {"clavicore_pos": 25, "bepo_label": "TAB", "role": "play", "hand": "left"},
            {"clavicore_pos": 26, "bepo_label": ",", "role": "play", "hand": "left"},
            {"clavicore_pos": 27, "bepo_label": "'", "role": "play", "hand": "left"},
            {"clavicore_pos": 36, "bepo_label": "ç", "role": "toggle_music_layer", "hand": "right"},
            {"clavicore_pos": 49, "bepo_label": "w", "role": "play", "hand": "left"},
            {"clavicore_pos": 55, "bepo_label": "'", "role": "play", "hand": "right"},
            {"clavicore_pos": 60, "bepo_label": "w", "role": "play", "hand": "right"},
            {"clavicore_pos": 70, "bepo_label": "RShift", "role": "play", "hand": "right"},
            {"clavicore_pos": 71, "bepo_label": "LAlt", "role": "play", "hand": "right"},
        ]
        symboles = regles.symboles_des_touches(cles)
        self.assertEqual(symboles[25], "↹")
        self.assertEqual(symboles[26], "❟")
        self.assertEqual(symboles[27], "❜")
        self.assertEqual(symboles[49], "w")
        self.assertEqual(symboles[60], "Ϟ")
        self.assertEqual(symboles[70], "⥓")
        self.assertEqual(symboles[71], "⥢")
        self.assertNotIn(36, symboles)  # touche de bascule, pas de note

    def test_generation_regles_et_clefs(self):
        cles_pont = regles.charger_geometrie_pont(
            _ecrire(Path(tempfile.mkdtemp()) / "geometry.yaml", GEOMETRIE_PONT_MINIMALE)
        )
        midi_par_position = {25: 36, 26: 60, 70: 60, 36: 37, 49: 44, 60: 63}
        texte, diagnostic = regles.generer_regles_lilycore(
            midi_par_position, cles_pont
        )
        self.assertIn("do2      = ↹", texte)
        self.assertIn("do4      = à", texte)
        self.assertIn("ClefFa do4      = à", texte)
        self.assertIn("ClefSol do4      = ⥓", texte)
        self.assertIn("ré#4     = Ϟ", texte)
        self.assertIn("sol#2    = w", texte)
        # Note sur la seule touche de bascule ç : absente (repli LilyCore).
        self.assertNotIn("do#2", texte)
        self.assertEqual(diagnostic["notes_ecrites"], 4)
        self.assertEqual(diagnostic["regles_clef"], 1)
        self.assertEqual(diagnostic["notes_sans_symbole"], 45)

    def test_modele_reprend_les_lignes_fixes(self):
        dossier = Path(tempfile.mkdtemp())
        modele = _ecrire(dossier / "regles.txt", MODELE_REGLES)
        cles_pont = regles.charger_geometrie_pont(
            _ecrire(dossier / "geometry.yaml", GEOMETRIE_PONT_MINIMALE)
        )
        texte, diagnostic = regles.generer_regles_lilycore(
            {26: 60}, cles_pont, modele_regles=modele
        )
        self.assertIn("repli        = ✕", texte)
        self.assertIn("ornement.trill = +1 | 0 +1 0", texte)
        self.assertNotIn("ancien", texte)
        self.assertEqual(diagnostic["modele_regles"], str(modele))
        # Chaque ligne non commentée et non vide est bien « clé = valeur ».
        for ligne in texte.splitlines():
            brute = ligne.strip()
            if brute and not brute.startswith("#"):
                self.assertIn("=", brute)

    def test_ecriture_disposition_genere_keymap_et_regles(self):
        dossier = Path(tempfile.mkdtemp())
        pont = _ecrire(dossier / "geometry.yaml", GEOMETRIE_PONT_MINIMALE)
        ctx = _contexte()
        mappings = _mappings_meme_note(ctx)
        chemin = dossier / "essai.json"
        chemin_keymap = disp.ecrire_disposition(
            chemin,
            "essai",
            "description",
            "a_tester",
            "2026-12-25",
            mappings,
            ctx,
            bridge_geometry=pont,
        )
        self.assertEqual(chemin_keymap, chemin.with_suffix(".keymap.txt"))
        chemin_regles = chemin.with_suffix(".regles.txt")
        self.assertTrue(chemin_regles.is_file())
        texte = chemin_regles.read_text(encoding="utf-8")
        self.assertIn("groupe_debut = (", texte)
        self.assertIn("ClefFa", texte)
        self.assertIn("ClefSol", texte)

    def test_cli_regles_lilycore_et_keymap_firmware(self):
        dossier = Path(tempfile.mkdtemp())
        pont = _ecrire(dossier / "geometry.yaml", GEOMETRIE_PONT_MINIMALE)
        modele = _ecrire(dossier / "modele_regles.txt", MODELE_REGLES)
        ctx = _contexte()
        mappings = _mappings_meme_note(ctx)
        disposition = dossier / "essai.json"
        disp.ecrire_disposition(
            disposition,
            "essai",
            "description",
            "a_tester",
            "2026-12-25",
            mappings,
            ctx,
        )
        sortie_regles = dossier / "essai.regles.txt"
        diagnostic_regles = dossier / "diagnostic_regles.json"
        code = disp.main([
            "regles-lilycore",
            "--disposition", str(disposition),
            "--geometry", str(ROOT / "config" / "geometry" / "_modele.yaml"),
            "--ergonomie", str(ROOT / "config" / "ergonomie.yaml"),
            "--bridge-geometry", str(pont),
            "--modele-regles", str(modele),
            "--sortie", str(sortie_regles),
            "--sortie-diagnostic", str(diagnostic_regles),
        ])
        self.assertEqual(code, 0)
        self.assertTrue(sortie_regles.is_file())
        self.assertTrue(diagnostic_regles.is_file())
        self.assertIn("repli        = ✕", sortie_regles.read_text(encoding="utf-8"))

        sortie_keymap = dossier / "essai.keymap.txt"
        code = disp.main([
            "keymap-firmware",
            "--disposition", str(disposition),
            "--geometry", str(ROOT / "config" / "geometry" / "_modele.yaml"),
            "--ergonomie", str(ROOT / "config" / "ergonomie.yaml"),
            "--bridge-geometry", str(pont),
            "--sortie", str(sortie_keymap),
        ])
        self.assertEqual(code, 0)
        self.assertTrue(sortie_keymap.is_file())
        self.assertTrue((dossier / "essai.regles.txt").is_file())

    def test_generation_auto_avec_bridge_geometry(self):
        dossier = Path(tempfile.mkdtemp())
        pont = _ecrire(dossier / "geometry.yaml", GEOMETRIE_PONT_MINIMALE)
        ctx = _contexte()
        mappings = _mappings_meme_note(ctx)
        generation = dossier / "2026-12-25_essai"
        disp.ecrire_disposition_generation(
            generation,
            "essai",
            nom="essai",
            description="description",
            statut="a_tester",
            date="2026-12-25",
            mappings=mappings,
            ctx=ctx,
            geometry=ROOT / "config" / "geometry" / "_modele.yaml",
            bridge_geometry=pont,
        )
        self.assertTrue((generation / "disposition" / "essai.regles.txt").is_file())


if __name__ == "__main__":
    unittest.main()
