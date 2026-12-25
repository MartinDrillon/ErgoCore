#!/usr/bin/env python3
"""Recalcule les dispositions sous la règle d'inversion à l'armure écrite.

Le script évalue chaque disposition sur tout le corpus converti dans deux
règles (sans inversion, avec inversion à l'armure écrite), et dans deux modes
de répartition des mains (main fixe, puis redistribution d'une note commune
qui réduit les conflits). Il écrit des CSV triés et un JSON complet.

Règle d'inversion : pour chaque lettre altérée par l'armure écrite (ex. si♭ en
ré mineur), la note altérée prend la position de sa naturelle et la naturelle
prend l'emplacement de l'altérée.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dispositions as d  # noqa: E402
import optimiser_conflits as opt  # noqa: E402

# Dispositions à comparer, dans un ordre stable et lisible.
DISPOSITIONS: list[tuple[str, str, str, str]] = [
    ("baseline_utilisateur", "baseline_utilisateur.json", "Keymap utilisateur adapté", "baseline"),
    ("baseline_standard_lineaire", "baseline_standard_lineaire.json", "Clavier standard adapté", "baseline"),
    ("baseline_janko_adapte", "baseline_janko_adapte.json", "Janko adapté", "baseline"),
    ("baseline_wicki_hayden_adapte", "baseline_wicki_hayden_adapte.json", "Wicki-Hayden adapté", "baseline"),
    ("poc_libre", "poc_libre.json", "POC libre", "exploration"),
    ("poc_regulier", "poc_regulier.json", "POC régulier", "candidat"),
    ("poc_solidaire", "poc_solidaire.json", "POC solidaire", "exploration"),
    ("duo", "duo.json", "duo", "candidat"),
    ("pareto_lam0.25", "pareto_lam0.25.json", "Pareto λ=0,25", "exploration"),
    ("pareto_lam0.5", "pareto_lam0.5.json", "Pareto λ=0,5", "exploration"),
    ("pareto_lam2.0", "pareto_lam2.0.json", "Pareto λ=2,0", "exploration"),
]

REGLES = [
    ("sans_inversion", False, "Sans inversion à l'armure"),
    ("avec_inversion", True, "Avec inversion à l'armure écrite"),
]
MODES = [
    ("main_fixe", "Main fixe (redistribution liée aux fenêtres seulement)"),
    ("redistribution", "Après redistribution des notes communes entre mains"),
]


def _ecrire_csv(chemin: Path, colonnes: list[str], lignes: list[dict[str, Any]]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=colonnes)
        writer.writeheader()
        for ligne in lignes:
            writer.writerow({cle: ligne.get(cle, "") for cle in colonnes})


def _arrondi(valeur: Any, decimales: int = 5) -> Any:
    if isinstance(valeur, float):
        return round(valeur, decimales)
    return valeur


def ponderer_par_recueil(pieces: list[dict[str, Any]], catalogue: str | Path) -> None:
    """Pondération imbriquée : école, compositeur, recueil, puis notes.

    Chaque école pèse pareil, chaque compositeur pareil dans son école, chaque
    recueil pareil chez ce compositeur ; à l'intérieur d'un recueil, les notes
    sont proportionnelles (une pièce longue pèse selon ses notes).
    """
    with open(catalogue, newline="", encoding="utf-8") as fichier:
        meta = {ligne["id"]: ligne for ligne in csv.DictReader(fichier)}
    for piece in pieces:
        info = meta.get(piece["id"], {})
        piece["recueil"] = (info.get("recueil") or "inconnu").strip() or "inconnu"
    ecoles: set[str] = set()
    auteurs: dict[str, set[str]] = defaultdict(set)
    livres: dict[tuple[str, str], set[str]] = defaultdict(set)
    effectif: Counter[tuple[str, str, str]] = Counter()
    for piece in pieces:
        ecole, comp, recueil = piece["ecole"], piece["compositeur"], piece["recueil"]
        ecoles.add(ecole)
        auteurs[ecole].add(comp)
        livres[ecole, comp].add(recueil)
        effectif[ecole, comp, recueil] += piece["notes"]
    for piece in pieces:
        ecole, comp, recueil = piece["ecole"], piece["compositeur"], piece["recueil"]
        piece["poids_objectif"] = 1.0 / (
            len(ecoles)
            * len(auteurs[ecole])
            * len(livres[ecole, comp])
            * effectif[ecole, comp, recueil]
        )


def effectifs_par_groupe(pieces: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Compte les pièces et notes par école et par compositeur."""
    resultat: dict[str, dict[str, Any]] = {
        "par_ecole": {},
        "par_compositeur": {},
    }
    for piece in pieces:
        for cle, nom in (("par_ecole", piece["ecole"]), ("par_compositeur", piece["compositeur"])):
            entree = resultat[cle].setdefault(nom, {"pieces": 0, "notes": 0})
            entree["pieces"] += 1
            entree["notes"] += piece["notes"]
    return resultat


def _ligne_resultat(
    regle: str,
    mode: str,
    nom: str,
    libelle: str,
    role: str,
    bilan: dict[str, Any],
    nb_pieces: int,
    nb_notes: int,
    poids_conflits: tuple[float, float],
) -> dict[str, Any]:
    g = bilan["global"]
    r = bilan["regularite"]
    conflits = g["conflits"]
    conflits_accord = g.get("conflits_accord", "")
    conflits_tenue = g.get("conflits_tenue", "")
    cout = g["cout"]
    effort = g.get("cout_effort", "")
    distance = g.get("cout_distance", "")
    enchainement = g.get("cout_enchainement", "")
    paires = g.get("cout_paires_doigts", "")
    score = cout + (
        poids_conflits[0] * float(conflits_accord or 0)
        + poids_conflits[1] * float(conflits_tenue or 0)
    ) / 1000.0
    demi = r.get("distance_moyenne_demi_ton_pas", "")
    ton = r.get("distance_moyenne_ton_pas", "")
    voisins = r.get("part_demi_ton_voisin", "")
    tons_voisins = r.get("part_ton_voisin", "")
    dominant = r.get("part_vecteur_dominant_demi_ton", "")
    eq = bilan.get("equilibre") or {}
    cv = eq.get("coefficient_variation", "")
    part_max = eq.get("part_max", "")
    changements = g.get("changements", 0.0)
    return {
        "regle": regle,
        "mode": mode,
        "disposition": nom,
        "libelle": libelle,
        "role": role,
        "conflits_pour_1000": _arrondi(float(conflits)),
        "conflits_accord_pour_1000": _arrondi(float(conflits_accord))
        if conflits_accord not in ("", None)
        else "",
        "conflits_tenue_pour_1000": _arrondi(float(conflits_tenue))
        if conflits_tenue not in ("", None)
        else "",
        "cout_ergo_par_note": _arrondi(float(cout)),
        "cout_effort_par_note": _arrondi(float(effort))
        if effort not in ("", None)
        else "",
        "cout_distance_par_note": _arrondi(float(distance))
        if distance not in ("", None)
        else "",
        "cout_enchainement_par_note": _arrondi(float(enchainement))
        if enchainement not in ("", None)
        else "",
        "cout_paires_doigts_par_note": _arrondi(float(paires))
        if paires not in ("", None)
        else "",
        "score_combine_par_note": _arrondi(float(score)),
        "demi_ton_moyen_pas": _arrondi(float(demi)) if demi != "" else "",
        "ton_moyen_pas": _arrondi(float(ton)) if ton != "" else "",
        "part_demi_tons_voisins": _arrondi(float(voisins)) if voisins != "" else "",
        "part_tons_voisins": _arrondi(float(tons_voisins)) if tons_voisins != "" else "",
        "part_vecteur_dominant_demi_ton": _arrondi(float(dominant))
        if dominant != ""
        else "",
        "cv_doigts": _arrondi(float(cv)) if cv != "" else "",
        "part_max_doigt": _arrondi(float(part_max)) if part_max != "" else "",
        "changements_pour_1000": _arrondi(float(changements)),
        "pieces": nb_pieces,
        "notes": nb_notes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    d._arguments_communs(parser)
    parser.add_argument(
        "--sortie-dir",
        default=None,
        help="Dossier d'étude (défaut : reports/etudes/inversion_armure_<date>)",
    )
    parser.add_argument("--racine-reports", default="reports",
                        help="Racine où chercher les générations (défaut : reports)")
    parser.add_argument("--date", default="2026-12-25")
    args = parser.parse_args(argv)
    if args.inversion_armure:
        raise SystemExit(
            "--inversion-armure n'est pas utilisé ici : le script évalue "
            "toujours les deux règles (sans et avec inversion)."
        )

    modele = d.charger_yaml(args.geometry)
    ergonomie = d.charger_yaml(args.ergonomie)
    colonnes = d.lire_colonnes_accessibles(args.colonnes_accessibles)
    racine = Path(args.racine_reports)
    sortie = (
        Path(args.sortie_dir)
        if args.sortie_dir
        else racine / "etudes" / f"inversion_armure_{args.date}"
    )
    sortie.mkdir(parents=True, exist_ok=True)

    dispositions_chargees: list[tuple[str, str, str, str, dict[str, list[int]]]] = []
    ctx_commun = d.ContexteMain(
        modele,
        ergonomie,
        colonnes,
        args.repetition_penalite,
        args.tempo_bpm,
        inversion_armure=False,
    )
    for nom, _fichier, libelle, role in DISPOSITIONS:
        chemin = d.trouver_disposition(nom, racine)
        mappings = d.charger_mapping_disposition(chemin, ctx_commun)
        dispositions_chargees.append((nom, str(chemin), libelle, role, mappings))

    lobes: dict[str, Any] = {}
    lignes_globales: list[dict[str, Any]] = []
    lignes_ecole: list[dict[str, Any]] = []
    lignes_compositeur: list[dict[str, Any]] = []
    comparaison: list[dict[str, Any]] = []

    poids_conflits = (
        ctx_commun.poids_conflit_accord,
        ctx_commun.poids_conflit_tenue,
    )

    for regle, inversion, regle_libelle in REGLES:
        ctx = d.ContexteMain(
            modele,
            ergonomie,
            colonnes,
            args.repetition_penalite,
            args.tempo_bpm,
            inversion_armure=inversion,
        )
        pieces, stats = d.charger_corpus(args.corpus, args.catalogue, ctx)
        ponderer_par_recueil(pieces, args.catalogue)
        effectifs = effectifs_par_groupe(pieces)
        nb_pieces = len(pieces)
        nb_notes = sum(p["notes"] for p in pieces)
        print(
            f"{regle} : {nb_pieces} pièces, {nb_notes} notes, "
            f"{stats['notes_deplacees_par_inversion']} notes déplacées",
            file=sys.stderr,
        )
        resultats_regle: dict[str, Any] = {
            "libelle": regle_libelle,
            "inversion_armure": inversion,
            "corpus": stats,
            "dispositions": {},
        }
        for nom, fichier, libelle, role, mappings in dispositions_chargees:
            bilans = {
                "main_fixe": opt.bilan(pieces, mappings, ctx, flexible=False),
                "redistribution": opt.bilan(pieces, mappings, ctx, flexible=True),
            }
            resultats_regle["dispositions"][nom] = {
                "fichier": fichier,
                "libelle": libelle,
                "role": role,
                **bilans,
            }
            for mode, _mode_libelle in MODES:
                lignes_globales.append(
                    _ligne_resultat(
                        regle, mode, nom, libelle, role,
                        bilans[mode], nb_pieces, nb_notes, poids_conflits,
                    )
                )
            # Détail par école et par compositeur, avec les mêmes poids.
            for cle_bilan, lignes, cle_libelle in (
                ("par_ecole", lignes_ecole, "ecole"),
                ("par_compositeur", lignes_compositeur, "compositeur"),
            ):
                for groupe, effectif in sorted(effectifs[cle_bilan].items()):
                    for mode, _mode_libelle in MODES:
                        valeurs = bilans[mode].get(groupe, {})
                        if not valeurs:
                            continue
                        lignes.append(
                            {
                                "regle": regle,
                                "mode": mode,
                                "disposition": nom,
                                "libelle": libelle,
                                "role": role,
                                cle_libelle: groupe,
                                "pieces": effectif["pieces"],
                                "notes": effectif["notes"],
                                "conflits_pour_1000": _arrondi(
                                    float(valeurs.get("conflits", 0.0))
                                ),
                                "cout_ergo_par_note": _arrondi(
                                    float(valeurs.get("cout", 0.0))
                                ),
                            }
                        )
        lobes[regle] = resultats_regle

    # Classements triés : conflits croissants puis coût croissant.
    def enrichir_rang(lignes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        classement: list[dict[str, Any]] = []
        for regle, _inv, _lib in REGLES:
            for mode, _ml in MODES:
                sous = [
                    l for l in lignes
                    if l["regle"] == regle and l["mode"] == mode
                ]
                sous.sort(key=lambda l: (l["conflits_pour_1000"], l["cout_ergo_par_note"], l["disposition"]))
                for rang, ligne in enumerate(sous, 1):
                    copie = dict(ligne)
                    copie["rang"] = rang
                    classement.append(copie)
        return classement

    globales = enrichir_rang(lignes_globales)
    colonnes_globales = [
        "regle", "mode", "rang", "disposition", "libelle", "role",
        "conflits_pour_1000", "conflits_accord_pour_1000",
        "conflits_tenue_pour_1000", "cout_ergo_par_note",
        "cout_effort_par_note", "cout_distance_par_note",
        "cout_enchainement_par_note", "cout_paires_doigts_par_note",
        "score_combine_par_note", "demi_ton_moyen_pas", "ton_moyen_pas",
        "part_demi_tons_voisins", "part_tons_voisins",
        "part_vecteur_dominant_demi_ton",
        "cv_doigts", "part_max_doigt", "changements_pour_1000",
        "pieces", "notes",
    ]
    _ecrire_csv(sortie / "resultats_globaux.csv", colonnes_globales, globales)

    # Comparaison sans/avec inversion, par mode.
    index_global = {
        (l["regle"], l["mode"], l["disposition"]): l for l in globales
    }
    for mode, mode_libelle in MODES:
        for nom, _fichier, libelle, role in DISPOSITIONS:
            sans = index_global[("sans_inversion", mode, nom)]
            avec = index_global[("avec_inversion", mode, nom)]
            ds = sans["conflits_pour_1000"]
            da = avec["conflits_pour_1000"]
            cs = sans["cout_ergo_par_note"]
            ca = avec["cout_ergo_par_note"]
            comparaison.append(
                {
                    "mode": mode,
                    "disposition": nom,
                    "libelle": libelle,
                    "role": role,
                    "conflits_sans": ds,
                    "conflits_avec": da,
                    "delta_conflits": _arrondi(float(da - ds)),
                    "delta_conflits_pct": _arrondi(
                        (float(da - ds) / float(ds) * 100.0) if ds else 0.0, 2
                    ),
                    "cout_sans": cs,
                    "cout_avec": ca,
                    "delta_cout": _arrondi(float(ca - cs)),
                    "delta_cout_pct": _arrondi(
                        (float(ca - cs) / float(cs) * 100.0) if cs else 0.0, 2
                    ),
                    "score_sans": sans["score_combine_par_note"],
                    "score_avec": avec["score_combine_par_note"],
                    "rang_sans": sans["rang"],
                    "rang_avec": avec["rang"],
                    "delta_rang": avec["rang"] - sans["rang"],
                }
            )
    # Tri explicite : main fixe puis redistribution, par rang avec inversion.
    comparaison.sort(
        key=lambda l: (0 if l["mode"] == "main_fixe" else 1, l["rang_avec"], l["disposition"])
    )
    _ecrire_csv(
        sortie / "comparaison_inversion.csv",
        [
            "mode", "disposition", "libelle", "role",
            "conflits_sans", "conflits_avec", "delta_conflits", "delta_conflits_pct",
            "cout_sans", "cout_avec", "delta_cout", "delta_cout_pct",
            "score_sans", "score_avec", "rang_sans", "rang_avec", "delta_rang",
        ],
        comparaison,
    )

    for lignes, cle_libelle, nom_fichier in (
        (lignes_ecole, "ecole", "par_ecole.csv"),
        (lignes_compositeur, "compositeur", "par_compositeur.csv"),
    ):
        lignes.sort(
            key=lambda l: (
                0 if l["regle"] == "sans_inversion" else 1,
                0 if l["mode"] == "main_fixe" else 1,
                l[cle_libelle],
                l["disposition"],
            )
        )
        _ecrire_csv(
            sortie / nom_fichier,
            [
                "regle", "mode", "disposition", "libelle", "role", cle_libelle,
                "pieces", "notes", "conflits_pour_1000", "cout_ergo_par_note",
            ],
            lignes,
        )

    donnees = {
        "meta": {
            "date": args.date,
            "description": (
                "Recalcul de toutes les dispositions sur tout le corpus converti, "
                "sans puis avec inversion à l'armure écrite."
            ),
            "regle": (
                "Pour chaque lettre altérée par l'armure écrite, la note altérée "
                "prend la position de sa naturelle et la naturelle prend "
                "l'emplacement de l'altérée ; l'orthographe est conservée."
            ),
            "geometry": args.geometry,
            "ergonomie": args.ergonomie,
            "corpus": args.corpus,
            "catalogue": args.catalogue,
            "colonnes_accessibles": args.colonnes_accessibles,
            "tempo_bpm": args.tempo_bpm,
            "repetition_penalite": args.repetition_penalite,
            "ponderation": "école, puis compositeur, puis recueil, puis notes",
            "regles": [r[0] for r in REGLES],
            "modes": [m[0] for m in MODES],
            "dispositions": [
                {"nom": n, "fichier": f, "libelle": l, "role": r}
                for n, f, l, r in DISPOSITIONS
            ],
            "classement": "CSV triés par conflits croissants puis coût croissant",
        },
        "resultats": lobes,
    }
    d._sortie_json(sortie / "resultats_inversion_armure.json", donnees)
    print(f"écrit {sortie / 'resultats_inversion_armure.json'}")
    print(f"écrit {sortie / 'resultats_globaux.csv'}")
    print(f"écrit {sortie / 'comparaison_inversion.csv'}")
    print(f"écrit {sortie / 'par_ecole.csv'}")
    print(f"écrit {sortie / 'par_compositeur.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
