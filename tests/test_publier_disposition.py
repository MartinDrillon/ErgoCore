"""Tests du script de publication d'une disposition vers les trois dépôts."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import publier_disposition as pub  # noqa: E402
import yaml  # noqa: E402


GEOMETRIE_PONT = """version: 1
keys:
  - {clavicore_pos: 25, bepo_label: "TAB", role: play, hand: left}
  - {clavicore_pos: 26, bepo_label: "à", role: play, hand: left}
  - {clavicore_pos: 36, bepo_label: "ç", role: toggle_music_layer, hand: right}
  - {clavicore_pos: 49, bepo_label: "w", role: play, hand: left}
  - {clavicore_pos: 60, bepo_label: "w", role: play, hand: right}
  - {clavicore_pos: 70, bepo_label: "RShift", role: play, hand: right}
"""


def _git(racine: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(racine),
        capture_output=True,
        text=True,
        check=True,
    )


def _init_repo(racine: Path, fichiers: dict[str, str]) -> Path:
    racine.mkdir(parents=True, exist_ok=True)
    _git(racine, "init", "-q", "-b", "main")
    _git(racine, "config", "user.name", "Test")
    _git(racine, "config", "user.email", "test@example.com")
    _git(racine, "config", "commit.gpgsign", "false")
    for nom, contenu in fichiers.items():
        chemin = racine / nom
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(contenu, encoding="utf-8")
    _git(racine, "add", "-A")
    _git(racine, "commit", "-q", "-m", "initial")
    bare = racine.parent / f"{racine.name}.git"
    subprocess.run(
        ["git", "init", "-q", "--bare", str(bare)], check=True,
        capture_output=True, text=True,
    )
    _git(racine, "remote", "add", "origin", str(bare))
    _git(racine, "push", "-q", "-u", "origin", "main")
    return bare


KEYMAP_FIXTURE = """static const uint16_t base_layer[] = {
    [0] = none,
//  [13] = n_ancien,
    [1] = t_oct_l_down, [12] = t_oct_r_down,
    // ERGOCORE_KEYMAP_BEGIN
    [13] = n_do4,
    // ERGOCORE_KEYMAP_END
    [78] = n_fa4,
};
"""

REGLES_FIXTURE = """# règles
groupe_debut = (
groupe_fin   = )
ordre_groupe = grave_aigu
repli        = ✕
silence      = ⏚
ornement.trill = +1 | 0 +1 0

# Notes (règle générique ; main gauche par défaut si la note est sur les deux mains).
# ERGOCORE_REGLES_BEGIN
do2 = ancien
# ERGOCORE_REGLES_END
"""

FAKE_GENERER_PAROLES = """#!/usr/bin/env python3
import sys
from pathlib import Path
args = sys.argv[1:]
dossier = Path(args[0])
regles = Path(args[args.index("--regles") + 1])
assert "ERGOCORE_REGLES_BEGIN" in regles.read_text(encoding="utf-8")
(dossier / "piece-lilycore.ly").write_text("% généré avec nouvelles règles\\n", encoding="utf-8")
(dossier / "piece-lilycore.pdf").write_bytes(b"nouveau-pdf")
print(f"=== [1/2] piece.ly ({dossier}) ===")
print("ERREUR : preludes.ly : échec de l'extraction (simulé)")
print("=== Résumé du lot ===")
print("Partitions traitées : 2")
print("Succès : 1 | Échec compilation : 0 | Erreurs : 1")
print("Résultat global : ERREUR")
sys.exit(2)
"""


class PublicationTests(unittest.TestCase):
    def test_balises_automatiques_keymap(self):
        dossier = Path(tempfile.mkdtemp())
        lignes = ["static const uint16_t base_layer[] = {", "//  [13] = n_ancien,"]
        groupes = [
            list(range(13, 25)),
            list(range(25, 37)),
            list(range(37, 49)),
            list(range(49, 61)),
            list(range(62, 72)),
        ]
        for groupe in groupes:
            lignes.append("  " + "  ".join(f"[{p}] = n_do4," for p in groupe))
        lignes.append("    [61] = none,")
        lignes.append("    [78] = n_fa4,")
        lignes.append("};")
        texte = "\n".join(lignes) + "\n"
        nouveau, ajoutees = pub.remplacer_zone(
            texte,
            "// ERGOCORE_KEYMAP_BEGIN",
            "// ERGOCORE_KEYMAP_END",
            "    [13] = n_dod2,",
            dossier / "keymap.c",
            mode="keymap",
        )
        self.assertTrue(ajoutees)
        self.assertIn("// ERGOCORE_KEYMAP_BEGIN", nouveau)
        self.assertIn("// ERGOCORE_KEYMAP_END", nouveau)
        self.assertIn("    [13] = n_dod2,", nouveau)
        self.assertNotIn("n_ancien,\n  [13]", nouveau)
        self.assertIn("[78] = n_fa4,", nouveau)
        self.assertIn("//  [13] = n_ancien,", nouveau)

    def test_balises_automatiques_regles(self):
        dossier = Path(tempfile.mkdtemp())
        texte = (
            "groupe_debut = (\nrepli = ✕\n\n"
            "# Notes\n\ndo2 = ↹\nClefSol do4 = ⥓\n\n# fin\n"
        )
        nouveau, ajoutees = pub.remplacer_zone(
            texte,
            "# ERGOCORE_REGLES_BEGIN",
            "# ERGOCORE_REGLES_END",
            "# Notes\n\ndo2 = nouveau\n",
            dossier / "regles.txt",
            mode="regles",
        )
        self.assertTrue(ajoutees)
        self.assertIn("# ERGOCORE_REGLES_BEGIN", nouveau)
        self.assertIn("do2 = nouveau", nouveau)
        self.assertNotIn("do2 = ↹", nouveau)
        self.assertIn("repli = ✕", nouveau)
        self.assertIn("# fin", nouveau)

    def test_balises_manquantes_ou_dupliquees(self):
        dossier = Path(tempfile.mkdtemp())
        texte = "groupe_debut = (\n"
        with self.assertRaises(pub.PublicationError):
            pub.remplacer_zone(
                texte, "# ERGOCORE_REGLES_BEGIN", "# ERGOCORE_REGLES_END",
                "x", dossier / "regles.txt", mode="regles",
            )
        # Un seulement une des deux balises doit être refusé.
        texte_partiel = "# ERGOCORE_REGLES_BEGIN\ndo2 = a\n"
        with self.assertRaises(pub.PublicationError):
            pub.remplacer_zone(
                texte_partiel, "# ERGOCORE_REGLES_BEGIN", "# ERGOCORE_REGLES_END",
                "x", dossier / "regles.txt", mode="regles",
            )
        # Un doublon de balises doit être refusé.
        texte_double = (
            "# ERGOCORE_REGLES_BEGIN\ndo2 = a\n# ERGOCORE_REGLES_END\n"
            "# ERGOCORE_REGLES_BEGIN\n# ERGOCORE_REGLES_END\n"
        )
        with self.assertRaises(pub.PublicationError):
            pub.remplacer_zone(
                texte_double, "# ERGOCORE_REGLES_BEGIN", "# ERGOCORE_REGLES_END",
                "x", dossier / "regles.txt", mode="regles",
            )

    def test_disposition_etendue_45_octaves(self):
        self.assertEqual(pub.nom_ergocore_vers_midi("sol♯0"), 32)
        self.assertEqual(pub.nom_ergocore_vers_midi("do3"), 60)
        dossier = Path(tempfile.mkdtemp())
        config = {
            "ergocore": {
                "racine": str(dossier),
                "geometry": str(ROOT / "config" / "geometry" / "_modele.yaml"),
                "ergonomie": str(ROOT / "config" / "ergonomie.yaml"),
                "colonnes_accessibles": "2-7",
            },
        }
        source = (
            ROOT / "reports" / "2026-12-25_optimisation_45_octaves"
            / "disposition" / "pertinents_sans_armure.json"
        )
        bloc, diagnostic = pub.extraire_keymap_disposition(source, config)
        self.assertEqual(len(diagnostic["midi_par_position"]), 58)
        self.assertEqual(len(diagnostic["notes_ignorees"]), 16)
        self.assertEqual(len(bloc.splitlines()), 5)
        self.assertIn("[13] = n_sold1", bloc)  # sol♯0 (MIDI 32) sur un slot gardé
        self.assertEqual(diagnostic["midi_par_position"][13], 32)

    def test_interpreter_sortie_lilypond(self):
        sortie_partielle = (
            "=== [1/2] bonne.ly (/tmp)\n"
            "ERREUR : preludes.ly : échec de l'extraction LilyPond (code 1) :\n"
            "    d\u00e9tails ignor\u00e9s\n"
            "=== R\u00e9sum\u00e9 du lot ===\n"
            "Partitions trait\u00e9es : 2\n"
            "Succ\u00e8s : 1 | \u00c9chec compilation : 0 | Erreurs : 1\n"
            "R\u00e9sultat global : ERREUR\n"
        )
        lot, resume, echecs = pub.interpreter_sortie_lilypond(2, sortie_partielle)
        self.assertTrue(lot)
        self.assertEqual(echecs, ["preludes.ly"])
        self.assertIn("Partitions traitées : 2", resume)
        self.assertEqual(
            pub.interpreter_sortie_lilypond(2, "ERREUR : aucune partition."),
            (False, [], []),
        )

    def test_lister_et_choisir_disposition(self):
        dossier = Path(tempfile.mkdtemp())
        for generation, nom in (("2026-12-25_a", "zeta"), ("2026-12-26_b", "alpha")):
            chemin = dossier / "reports" / generation / "disposition" / f"{nom}.json"
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text("{}", encoding="utf-8")
        dispo = pub.lister_dispositions(dossier)
        self.assertEqual(
            [(d["dossier_generation"], d["nom"]) for d in dispo],
            [("2026-12-26_b", "alpha"), ("2026-12-25_a", "zeta")],
        )
        with mock.patch("builtins.input", side_effect=["2"]):
            choix = pub.choisir_disposition(dispo)
        self.assertEqual(choix["nom"], "zeta")

    def test_publication_complete_sur_depots_temporaires(self):
        racine = Path(tempfile.mkdtemp())
        ergocore = racine / "ergocore"
        clavis = racine / "clavicore"
        lilycore = racine / "lilycore"

        # ErgoCore : seul un fichier de base est commité ; la génération est ajoutée après.
        bare_ergo = _init_repo(ergocore, {"README.md": "base\n"})
        generation = ergocore / "reports" / "2026-12-26_essai"
        disposition_dir = generation / "disposition"
        disposition_dir.mkdir(parents=True)
        source_dispo = ROOT / "reports" / "2026-12-25_armure" / "disposition" / "candidat_armure.json"
        shutil.copy2(source_dispo, disposition_dir / "essai.json")
        (generation / "resultats").mkdir()
        (generation / "resultats" / "notes.txt").write_text("résultat\n", encoding="utf-8")

        bare_clav = _init_repo(
            clavis,
            {
                "firmware/clavier/src/keymap.c": KEYMAP_FIXTURE,
                ".gitignore": "build/\n",
            },
        )
        bare_lily = _init_repo(
            lilycore,
            {
                "regles.txt": REGLES_FIXTURE,
                "generer_paroles.py": FAKE_GENERER_PAROLES,
                "docs/exemple/piece.ly": "% source\n",
                "docs/exemple/piece-lilycore.pdf": "ancien-pdf",
                "README.md": "avant\n",
            },
        )
        # Modification non liée qui doit être incluse dans le commit (règle « toutes
        # les modifications des projets »).
        (lilycore / "README.md").write_text("après\n", encoding="utf-8")

        pont = racine / "bridge_geometry.yaml"
        pont.write_text(GEOMETRIE_PONT, encoding="utf-8")

        commande_build = [
            sys.executable, "-c",
            "from pathlib import Path; p=Path('build/clavier/clavier.uf2'); "
            "p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b'fake-uf2')",
        ]
        config = {
            "ergocore": {
                "racine": str(ergocore),
                "geometry": str(ROOT / "config" / "geometry" / "_modele.yaml"),
                "ergonomie": str(ROOT / "config" / "ergonomie.yaml"),
                "colonnes_accessibles": "2-7",
            },
            "bridge": {"geometrie": str(pont)},
            "clavicore": {
                "racine": str(clavis),
                "keymap": "firmware/clavier/src/keymap.c",
                "balise_debut": "// ERGOCORE_KEYMAP_BEGIN",
                "balise_fin": "// ERGOCORE_KEYMAP_END",
                "commande_build": commande_build,
                "artefact_build": "build/clavier/clavier.uf2",
            },
            "lilycore": {
                "racine": str(lilycore),
                "regles": "regles.txt",
                "script_generation": "generer_paroles.py",
                "dossier_partitions": "docs/exemple",
                "recursif": False,
                "compiler_pdf": True,
                "balise_debut": "# ERGOCORE_REGLES_BEGIN",
                "balise_fin": "# ERGOCORE_REGLES_END",
            },
            "git": {
                "message": "publication disposition {nom} ({date})",
                "pousser": True,
                "exclusions_lilycore": ["*.pdf"],
            },
        }
        chemin_config = racine / "publication.yaml"
        chemin_config.write_text(
            yaml.safe_dump(config, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

        with mock.patch("builtins.input", side_effect=["1", "o"]), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            code = pub.main(["--config", str(chemin_config)])
        self.assertEqual(code, 0)

        # Les trois dépôts ont un nouveau commit poussé.
        for nom, racine_depot, bare in (
            ("ErgoCore", ergocore, bare_ergo),
            ("Clavicore", clavis, bare_clav),
            ("LilyCore", lilycore, bare_lily),
        ):
            sujet = _git(racine_depot, "log", "-1", "--pretty=%s").stdout.strip()
            self.assertRegex(
                sujet, r"^publication disposition essai \(\d{4}-\d{2}-\d{2}\)$", nom
            )
            self.assertEqual(
                _git(racine_depot, "rev-parse", "HEAD").stdout.strip(),
                _git(bare, "rev-parse", "refs/heads/main").stdout.strip(),
                nom,
            )

        # ErgoCore : tout le dossier de génération est commité.
        fichiers_ergo = _git(
            ergocore, "show", "--name-only", "--pretty=format:", "HEAD"
        ).stdout.splitlines()
        self.assertIn("reports/2026-12-26_essai/disposition/essai.json", fichiers_ergo)
        self.assertIn("reports/2026-12-26_essai/resultats/notes.txt", fichiers_ergo)

        # Clavicore : keymap remplacé entre les balises.
        keymap = (clavis / "firmware/clavier/src/keymap.c").read_text(encoding="utf-8")
        self.assertIn("// ERGOCORE_KEYMAP_BEGIN", keymap)
        self.assertIn("[25] = n_", keymap)
        self.assertIn("[71] = n_", keymap)
        self.assertNotIn("n_ancien,\n    // ERGOCORE_KEYMAP_BEGIN", keymap)
        self.assertIn("[78] = n_fa4,", keymap)

        # LilyCore : règles remplacées, fichier généré commité, PDF modifié non commité.
        regles = (lilycore / "regles.txt").read_text(encoding="utf-8")
        self.assertIn("# ERGOCORE_REGLES_BEGIN", regles)
        self.assertIn("do2      = ↹", regles)
        self.assertNotIn("do2 = ancien", regles)
        self.assertIn("repli        = ✕", regles)
        self.assertEqual(
            (lilycore / "docs/exemple/piece-lilycore.ly").read_text(encoding="utf-8"),
            "% généré avec nouvelles règles\n",
        )
        fichiers_lily = _git(
            lilycore, "show", "--name-only", "--pretty=format:", "HEAD"
        ).stdout.splitlines()
        self.assertIn("regles.txt", fichiers_lily)
        self.assertIn("docs/exemple/piece-lilycore.ly", fichiers_lily)
        self.assertIn("README.md", fichiers_lily)
        self.assertNotIn("docs/exemple/piece-lilycore.pdf", fichiers_lily)
        # Le PDF reste modifié dans l'arbre de travail mais pas dans le commit.
        self.assertEqual(
            _git(lilycore, "show", "HEAD:docs/exemple/piece-lilycore.pdf").stdout,
            "ancien-pdf",
        )
        self.assertEqual(
            (lilycore / "docs/exemple/piece-lilycore.pdf").read_text(encoding="utf-8"),
            "nouveau-pdf",
        )
        statut = _git(lilycore, "status", "--short").stdout
        self.assertIn("M docs/exemple/piece-lilycore.pdf", statut)

    def test_confirmation_globale_refusee(self):
        racine = Path(tempfile.mkdtemp())
        ergocore = racine / "ergocore"
        clavis = racine / "clavicore"
        lilycore = racine / "lilycore"
        _init_repo(ergocore, {"README.md": "base\n"})
        generation = ergocore / "reports" / "2026-12-26_essai" / "disposition"
        generation.mkdir(parents=True)
        shutil.copy2(
            ROOT / "reports" / "2026-12-25_armure" / "disposition" / "candidat_armure.json",
            generation / "essai.json",
        )
        _init_repo(
            clavis,
            {"firmware/clavier/src/keymap.c": KEYMAP_FIXTURE, ".gitignore": "build/\n"},
        )
        _init_repo(
            lilycore,
            {
                "regles.txt": REGLES_FIXTURE,
                "generer_paroles.py": FAKE_GENERER_PAROLES,
                "docs/exemple/piece.ly": "% source\n",
                "docs/exemple/piece-lilycore.pdf": "ancien-pdf",
            },
        )
        pont = racine / "bridge_geometry.yaml"
        pont.write_text(GEOMETRIE_PONT, encoding="utf-8")
        config = {
            "ergocore": {
                "racine": str(ergocore),
                "geometry": str(ROOT / "config" / "geometry" / "_modele.yaml"),
                "ergonomie": str(ROOT / "config" / "ergonomie.yaml"),
                "colonnes_accessibles": "2-7",
            },
            "bridge": {"geometrie": str(pont)},
            "clavicore": {
                "racine": str(clavis),
                "keymap": "firmware/clavier/src/keymap.c",
                "balise_debut": "// ERGOCORE_KEYMAP_BEGIN",
                "balise_fin": "// ERGOCORE_KEYMAP_END",
                "commande_build": [
                    sys.executable, "-c",
                    "from pathlib import Path; Path('build/clavier').mkdir(parents=True, exist_ok=True); "
                    "Path('build/clavier/clavier.uf2').write_bytes(b'fake')",
                ],
                "artefact_build": "build/clavier/clavier.uf2",
            },
            "lilycore": {
                "racine": str(lilycore),
                "regles": "regles.txt",
                "script_generation": "generer_paroles.py",
                "dossier_partitions": "docs/exemple",
                "recursif": False,
                "compiler_pdf": True,
                "balise_debut": "# ERGOCORE_REGLES_BEGIN",
                "balise_fin": "# ERGOCORE_REGLES_END",
            },
            "git": {
                "message": "publication disposition {nom} ({date})",
                "pousser": True,
                "exclusions_lilycore": ["*.pdf"],
            },
        }
        chemin_config = racine / "publication.yaml"
        chemin_config.write_text(
            yaml.safe_dump(config, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        with mock.patch("builtins.input", side_effect=["1", "n"]), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            code = pub.main(["--config", str(chemin_config)])
        self.assertEqual(code, 0)
        # Aucun nouveau commit dans les trois dépôts.
        for racine_depot in (ergocore, clavis, lilycore):
            self.assertEqual(
                _git(racine_depot, "log", "-1", "--pretty=%s").stdout.strip(),
                "initial",
            )


if __name__ == "__main__":
    unittest.main()
