#!/usr/bin/env python3
"""Optimise une disposition avec la règle d'inversion à l'armure active.

Le corpus est partagé de façon déterministe en entraînement / validation ; la
disposition est optimisée uniquement sur l'entraînement, et la validation ne
sert qu'à l'évaluation finale. La règle d'inversion à l'armure écrite est
toujours active.

Commandes :
  python3 src/optimiser_armure.py                 # optimiser sur l'entraînement
  python3 src/optimiser_armure.py --evaluer train
  python3 src/optimiser_armure.py --evaluer validation
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dispositions as d  # noqa: E402
import optimiser_conflits as opt  # noqa: E402

DEFAUT_NOM = "candidat_armure"
NOM_GENERATION = "armure"
COMPARATEURS: list[str] = [
    "duo",
    "poc_regulier",
    "poc_libre",
    "poc_solidaire",
    "baseline_utilisateur",
    "baseline_standard_lineaire",
    "baseline_janko_adapte",
    "baseline_wicki_hayden_adapte",
    "pareto_lam0.25",
    "pareto_lam0.5",
    "pareto_lam2.0",
]

_ORDRE_DIESES = "FCGDAEB"
_ORDRE_BEMOLS = "BEADGCF"
_ORTHO = re.compile(r"^([A-G])([#b]*)(-?\d+)$")


def _alterations_armure(armure: int) -> dict[str, str]:
    if armure > 0:
        return {l: "#" for l in _ORDRE_DIESES[:armure]}
    if armure < 0:
        return {l: "b" for l in _ORDRE_BEMOLS[:-armure]}
    return {}


def _lire_meta(catalogue: str | Path) -> dict[str, dict[str, str]]:
    with open(catalogue, newline="", encoding="utf-8") as fichier:
        return {ligne["id"]: ligne for ligne in csv.DictReader(fichier)}


def audit_armures(
    dossier_processed: str | Path,
    catalogue: str | Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Contrôle l'orthographe, les armures et les positions déplacées."""
    meta = _lire_meta(catalogue)
    lignes_par_armure: dict[int, dict[str, Any]] = {}
    fichiers_multi_armure: list[dict[str, Any]] = []
    erreurs_orthographe = 0
    fichiers = 0
    fichiers_ecartes_rythme = 0
    fichiers_ecartes_a_trancher = 0
    notes_lues = 0
    notes_deplacees = 0
    notes_hors_etendue_logique = 0
    fichiers_hors_catalogue = 0
    for chemin in sorted(Path(dossier_processed).glob("*.csv")):
        if chemin.stem not in meta:
            fichiers_hors_catalogue += 1
            continue
        info = meta[chemin.stem]
        if (info.get("statut") or "").strip() == "a_trancher":
            fichiers_ecartes_a_trancher += 1
            continue
        if (info.get("rythme") or "").strip() in ("non_mesure", "libre"):
            fichiers_ecartes_rythme += 1
            continue
        fichiers += 1
        armures_piece: set[int] = set()
        with open(chemin, newline="", encoding="utf-8") as fichier:
            for ligne in csv.DictReader(fichier):
                if ligne.get("ornement") == "note_de_grace":
                    continue
                try:
                    debut = d.Fraction(ligne["debut"])
                    duree = d.Fraction(ligne["duree"])
                    midi = int(ligne["midi"])
                except (KeyError, ValueError, ZeroDivisionError):
                    continue
                ortho = (ligne.get("orthographe") or "").strip()
                armure = int((ligne.get("armure") or "0").strip())
                m = _ORTHO.fullmatch(ortho)
                if not m:
                    erreurs_orthographe += 1
                    continue
                lettre, alteration, octave_s = m.groups()
                base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[lettre]
                midi_ortho = (
                    12 * (int(octave_s) + 1) + base
                    + alteration.count("#") - alteration.count("b")
                )
                if midi_ortho != midi:
                    erreurs_orthographe += 1
                armures_piece.add(armure)
                entree = lignes_par_armure.setdefault(
                    armure,
                    {
                        "armure": armure,
                        "notes": 0,
                        "notes_alterees_armure": 0,
                        "notes_naturelles_sous_armure": 0,
                        "autres_accidents": 0,
                        "notes_deplacees": 0,
                        "notes_hors_etendue_logique": 0,
                    },
                )
                alteration_attendue = _alterations_armure(armure).get(lettre)
                if alteration_attendue is None:
                    categorie = "hors_armure"
                elif alteration == alteration_attendue:
                    categorie = "notes_alterees_armure"
                elif alteration == "":
                    categorie = "notes_naturelles_sous_armure"
                else:
                    categorie = "autres_accidents"
                if categorie != "hors_armure":
                    entree[categorie] += 1
                entree["notes"] += 1
                notes_lues += 1
                position = d.position_logique(midi, ortho, armure, True)
                if position != midi:
                    entree["notes_deplacees"] += 1
                    notes_deplacees += 1
                if not d.MIDI_MIN <= position <= d.MIDI_MAX:
                    entree["notes_hors_etendue_logique"] += 1
                    notes_hors_etendue_logique += 1
        if len(armures_piece) > 1:
            fichiers_multi_armure.append(
                {
                    "piece_id": chemin.stem,
                    "armures": sorted(armures_piece),
                    "changements": len(armures_piece) - 1,
                }
            )
    lignes = [lignes_par_armure[a] for a in sorted(lignes_par_armure)]
    resume = {
        "fichiers_analyses": fichiers,
        "fichiers_ecartes_rythme_non_mesure": fichiers_ecartes_rythme,
        "fichiers_ecartes_a_trancher": fichiers_ecartes_a_trancher,
        "fichiers_hors_catalogue": fichiers_hors_catalogue,
        "notes_lues": notes_lues,
        "notes_deplacees": notes_deplacees,
        "notes_hors_etendue_logique": notes_hors_etendue_logique,
        "erreurs_orthographe_ou_midi": erreurs_orthographe,
        "fichiers_avec_changement_armure": fichiers_multi_armure,
        "armures_observees": [l["armure"] for l in lignes],
    }
    return lignes, resume


def _ecrire_csv(chemin: Path, colonnes: list[str], lignes: list[dict[str, Any]]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=colonnes)
        writer.writeheader()
        for ligne in lignes:
            writer.writerow({cle: ligne.get(cle, "") for cle in colonnes})


def _arrondi(valeur: Any, decimales: int = 5) -> Any:
    return round(valeur, decimales) if isinstance(valeur, float) else valeur


def _ligne_bilan(
    split: str,
    mode: str,
    nom: str,
    libelle: str,
    role: str,
    bilan: dict[str, Any],
    nb_pieces: int,
    nb_notes: int,
) -> dict[str, Any]:
    g = bilan["global"]
    r = bilan["regularite"]
    eq = bilan.get("equilibre") or {}
    return {
        "split": split,
        "mode": mode,
        "nom": nom,
        "libelle": libelle,
        "role": role,
        "conflits_pour_1000": _arrondi(float(g.get("conflits", 0.0))),
        "conflits_accord_pour_1000": _arrondi(float(g.get("conflits_accord", 0.0))),
        "conflits_tenue_pour_1000": _arrondi(float(g.get("conflits_tenue", 0.0))),
        "cout_ergo_par_note": _arrondi(float(g.get("cout", 0.0))),
        "cout_effort_par_note": _arrondi(float(g.get("cout_effort", 0.0))),
        "cout_distance_par_note": _arrondi(float(g.get("cout_distance", 0.0))),
        "cout_enchainement_par_note": _arrondi(float(g.get("cout_enchainement", 0.0))),
        "cout_paires_doigts_par_note": _arrondi(float(g.get("cout_paires_doigts", 0.0))),
        "changements_pour_1000": _arrondi(float(g.get("changements", 0.0))),
        "demi_ton_moyen_pas": _arrondi(float(r.get("distance_moyenne_demi_ton_pas", 0.0))),
        "ton_moyen_pas": _arrondi(float(r.get("distance_moyenne_ton_pas", 0.0))),
        "part_demi_tons_voisins": _arrondi(float(r.get("part_demi_ton_voisin", 0.0))),
        "part_tons_voisins": _arrondi(float(r.get("part_ton_voisin", 0.0))),
        "part_vecteur_dominant_demi_ton": _arrondi(
            float(r.get("part_vecteur_dominant_demi_ton", 0.0))
        ),
        "cv_doigts": _arrondi(float(eq.get("coefficient_variation", 0.0))),
        "pieces": nb_pieces,
        "notes": nb_notes,
    }


def _contexte_depuis_args(args: argparse.Namespace) -> d.ContexteMain:
    modele = d.charger_yaml(args.geometry)
    ergonomie = d.charger_yaml(args.ergonomie)
    return d.ContexteMain(
        modele,
        ergonomie,
        d.lire_colonnes_accessibles(args.colonnes_accessibles),
        args.repetition_penalite,
        args.tempo_bpm,
        inversion_armure=True,
    )


def _charger_et_partager(args: argparse.Namespace) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, list[dict[str, Any]]]]:
    ctx = _contexte_depuis_args(args)
    pieces, stats = d.charger_corpus(args.corpus, args.catalogue, ctx)
    meta = _lire_meta(args.catalogue)
    lots = opt.partager(pieces, meta, args.graine_partage)
    return pieces, stats, lots


def _dossier_generation(args: argparse.Namespace) -> Path:
    if args.sortie_dir:
        return Path(args.sortie_dir)
    return d.dossier_generation(args.date, NOM_GENERATION)


def mode_optimisation(args: argparse.Namespace) -> int:
    dossier = _dossier_generation(args)
    disposition_dir, sortie = d.preparer_dossier_generation(dossier)
    ctx = _contexte_depuis_args(args)
    lignes_audit, resume_audit = audit_armures(args.corpus, args.catalogue)
    _ecrire_csv(
        sortie / "audit_armure.csv",
        [
            "armure", "notes", "notes_alterees_armure",
            "notes_naturelles_sous_armure", "autres_accidents",
            "notes_deplacees", "notes_hors_etendue_logique",
        ],
        lignes_audit,
    )
    d._sortie_json(sortie / "audit_armure.json", resume_audit)
    print("audit armure:", resume_audit, file=sys.stderr)

    pieces, stats, lots = _charger_et_partager(args)
    print(
        "corpus :", stats,
        "| entraînement :", len(lots["train"]), "pièces",
        sum(p["notes"] for p in lots["train"]), "notes",
        "| validation :", len(lots["validation"]), "pièces",
        sum(p["notes"] for p in lots["validation"]), "notes",
        file=sys.stderr,
    )
    # Optimisation sur l'entraînement seulement.
    mappings = {
        main: opt.optimiser(
            opt.interactions(lots["train"], main, ctx),
            ctx,
            args,
            args.graine + i,
        )
        for i, main in enumerate("GD")
    }
    description = (
        "Disposition optimisée sur l'entraînement avec inversion à l'armure écrite "
        f"active ; priorité conflits ×{args.priorite:g}, poids de régularité "
        f"{args.poids_regularite:g}, {args.departs} départs × {args.iterations} "
        f"échanges par main, graines {args.graine}/{args.graine + 1}, "
        f"partage graine {args.graine_partage}, tempo {args.tempo_bpm:g} BPM, "
        f"pénalité de répétition {ctx.repetition_penalite:g}."
    )
    cible = disposition_dir / f"{args.nom}.json"
    d.ecrire_disposition(
        cible,
        nom=args.nom,
        description=description,
        statut="a_tester",
        date=args.date,
        mappings=mappings,
        ctx=ctx,
        bridge_geometry=args.bridge_geometry,
        modele_regles=args.modele_regles,
    )
    schema_html = disposition_dir / f"{args.nom}.html"
    d.ecrire_schema_html(
        args.geometry,
        cible,
        schema_html,
        titre=f"ErgoCore — {args.nom}",
    )
    print(f"écrit {cible}")
    print(f"écrit {schema_html}")

    # Évaluation d'entraînement seulement (la validation reste réservée).
    bilan_fixe = opt.bilan(lots["train"], mappings, ctx, flexible=False)
    bilan_flex = opt.bilan(lots["train"], mappings, ctx, flexible=True)
    train_lignes = [
        _ligne_bilan(
            "train", "main_fixe", args.nom, args.nom, "candidat",
            bilan_fixe, len(lots["train"]), sum(p["notes"] for p in lots["train"]),
        ),
        _ligne_bilan(
            "train", "redistribution", args.nom, args.nom, "candidat",
            bilan_flex, len(lots["train"]), sum(p["notes"] for p in lots["train"]),
        ),
    ]
    _ecrire_csv(
        sortie / "resultats_train_candidat.csv",
        list(train_lignes[0].keys()),
        train_lignes,
    )
    resultat = {
        "parametres": {
            "date": args.date,
            "nom": args.nom,
            "geometry": args.geometry,
            "ergonomie": args.ergonomie,
            "corpus": args.corpus,
            "catalogue": args.catalogue,
            "colonnes_accessibles": args.colonnes_accessibles,
            "tempo_bpm": args.tempo_bpm,
            "repetition_penalite": ctx.repetition_penalite,
            "inversion_armure": True,
            "priorite": args.priorite,
            "poids_regularite": args.poids_regularite,
            "departs": args.departs,
            "iterations": args.iterations,
            "graine_optimisation": args.graine,
            "graine_partage": args.graine_partage,
            "ponderation": "école, puis compositeur, puis recueil, puis notes",
        },
        "corpus": stats,
        "audit_armure": resume_audit,
        "entrainement": {
            "pieces": len(lots["train"]),
            "notes": sum(p["notes"] for p in lots["train"]),
            "main_fixe": bilan_fixe,
            "redistribution": bilan_flex,
        },
        "validation_reservee": {
            "pieces": len(lots["validation"]),
            "notes": sum(p["notes"] for p in lots["validation"]),
        },
        "mapping_lisible": d.resume_mapping_lisible(mappings, ctx),
        "description": description,
    }
    d._sortie_json(sortie / "optimisation_armure.json", resultat)
    print(f"écrit {sortie / 'optimisation_armure.json'}")
    print(f"entraînement main fixe : {bilan_fixe['global']}")
    print(f"entraînement redistribution : {bilan_flex['global']}")
    return 0


def mode_evaluation(args: argparse.Namespace) -> int:
    dossier = _dossier_generation(args)
    disposition_dir = dossier / "disposition"
    sortie = dossier / "resultats"
    sortie.mkdir(parents=True, exist_ok=True)
    ctx = _contexte_depuis_args(args)
    pieces, stats, lots = _charger_et_partager(args)
    lot = lots[args.evaluer]
    nb_pieces = len(lot)
    nb_notes = sum(p["notes"] for p in lot)
    chemin_candidat = disposition_dir / f"{args.nom}.json"
    if not chemin_candidat.is_file():
        raise FileNotFoundError(f"disposition candidate introuvable : {chemin_candidat}")
    dispositions: list[tuple[str, str, str, dict[str, list[int]]]] = [
        (args.nom, args.nom, "candidat", d.charger_mapping_disposition(chemin_candidat, ctx))
    ]
    for nom in COMPARATEURS:
        chemin_p = d.trouver_disposition(nom)
        dispositions.append(
            (nom, nom, "comparateur", d.charger_mapping_disposition(chemin_p, ctx))
        )

    lignes: list[dict[str, Any]] = []
    complet: dict[str, Any] = {
        "parametres": {
            "date": args.date,
            "nom": args.nom,
            "split": args.evaluer,
            "geometry": args.geometry,
            "ergonomie": args.ergonomie,
            "colonnes_accessibles": args.colonnes_accessibles,
            "tempo_bpm": args.tempo_bpm,
            "repetition_penalite": ctx.repetition_penalite,
            "inversion_armure": True,
            "graine_partage": args.graine_partage,
            "pieces": nb_pieces,
            "notes": nb_notes,
            "ponderation": "école, puis compositeur, puis recueil, puis notes",
        },
        "corpus": stats,
        "dispositions": {},
    }
    for nom, libelle, role, mappings in dispositions:
        bilans = {
            "main_fixe": opt.bilan(lot, mappings, ctx, flexible=False),
            "redistribution": opt.bilan(lot, mappings, ctx, flexible=True),
        }
        complet["dispositions"][nom] = {"libelle": libelle, "role": role, **bilans}
        for mode in ("main_fixe", "redistribution"):
            lignes.append(
                _ligne_bilan(
                    args.evaluer, mode, nom, libelle, role,
                    bilans[mode], nb_pieces, nb_notes,
                )
            )
    # Tri : mode puis conflits croissants puis coût croissant.
    for mode in ("main_fixe", "redistribution"):
        sous = [l for l in lignes if l["mode"] == mode]
        sous.sort(key=lambda l: (l["conflits_pour_1000"], l["cout_ergo_par_note"], l["nom"]))
        for rang, ligne in enumerate(sous, 1):
            ligne["rang"] = rang
    colonnes = [
        "split", "mode", "rang", "nom", "libelle", "role",
        "conflits_pour_1000", "conflits_accord_pour_1000",
        "conflits_tenue_pour_1000", "cout_ergo_par_note",
        "cout_effort_par_note", "cout_distance_par_note",
        "cout_enchainement_par_note", "cout_paires_doigts_par_note",
        "changements_pour_1000", "demi_ton_moyen_pas", "ton_moyen_pas",
        "part_demi_tons_voisins", "part_tons_voisins",
        "part_vecteur_dominant_demi_ton",
        "cv_doigts", "pieces", "notes",
    ]
    lignes.sort(key=lambda l: (0 if l["mode"] == "main_fixe" else 1, l["rang"]))
    _ecrire_csv(sortie / f"resultats_{args.evaluer}.csv", colonnes, lignes)
    d._sortie_json(sortie / f"resultats_{args.evaluer}.json", complet)
    print(f"écrit {sortie / f'resultats_{args.evaluer}.csv'}")
    print(f"écrit {sortie / f'resultats_{args.evaluer}.json'}")
    for mode in ("main_fixe", "redistribution"):
        print(f"--- {args.evaluer} / {mode}")
        for l in [x for x in lignes if x["mode"] == mode]:
            print(
                f"{l['rang']:>2} {l['nom']:<28} "
                f"conflits={l['conflits_pour_1000']:6.2f} "
                f"coût={l['cout_ergo_par_note']:5.2f}"
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    d._arguments_communs(parser)
    parser.add_argument(
        "--sortie-dir", default=None,
        help="Dossier de génération (défaut : reports/<date>_armure)",
    )
    parser.add_argument("--nom", default=DEFAUT_NOM)
    parser.add_argument("--graine-partage", type=int, default=20261225)
    parser.add_argument("--graine", type=int, default=20261225)
    parser.add_argument("--priorite", type=float, default=9.0)
    parser.add_argument("--departs", type=int, default=12)
    parser.add_argument("--iterations", type=int, default=30000)
    parser.add_argument("--date", default="2026-12-25")
    parser.add_argument("--evaluer", choices=["train", "validation"], default=None)
    args = parser.parse_args(argv)
    if args.evaluer:
        return mode_evaluation(args)
    if min(args.departs, args.iterations, args.priorite) <= 0:
        parser.error("départs, itérations et priorité doivent être positifs")
    return mode_optimisation(args)


if __name__ == "__main__":
    sys.exit(main())
