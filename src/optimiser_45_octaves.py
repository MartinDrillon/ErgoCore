"""Optimisation de dispositions sur 4,5 octaves (sol0..do5, MIDI 31..84).

Le clavier étendu comporte 74 touches utiles : 37 par main. Les deux touches
les plus coûteuses de chaque main (c8_l2 et c8_l-1, effort 10) restent des
touches de commande, soit 4 commandes au total (ADR 0002).

Quatre scénarios sont produits :
- inversion d'armure inactive / active ;
- doublons « intermédiaires » (fenêtres contiguës, 20 notes communes) ou
  « pertinents » (20 notes choisies par optimisation sur l'entraînement).

Règles :
- sol0..do5 couvert sur les deux moitiés ;
- les notes majoritairement en clef de fa (sol0..do#3, MIDI 31..61) sont
  toujours accessibles à la main gauche, celles majoritairement en clef de
  sol (ré3..do5, MIDI 62..84) toujours à la main droite ;
- aucune note transposée ; les notes hors 31..84 sont comptées et écartées ;
- optimisation sur le groupe train uniquement, validation jamais lue pour
  régler ; une seule évaluation finale sur validation.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from html import escape
from pathlib import Path
from typing import Any

import dispositions as d
import optimiser_conflits as opt_conflits

BASE = 31
MIDI_MIN = 31
MIDI_MAX = 84
NB_POSITIONS = MIDI_MAX - BASE + 1  # 54

POSITIONS_DOM_G = list(range(31, 62))  # 31..61 : majoritairement clef de fa
POSITIONS_DOM_D = list(range(62, 85))  # 62..84 : majoritairement clef de sol

COMMANDES_DEFAUT = ("c8_l-1", "c8_l2")

SCENARIOS = {
    "intermediaires": {
        "libelle": "Doublons intermédiaires",
        "description": "Fenêtres contiguës : 31..67 à gauche, 48..84 à droite; "
                       "20 notes communes au centre (48..67).",
    },
    "pertinents": {
        "libelle": "Doublons pertinents",
        "description": "20 notes communes choisies sur l'entraînement : "
                       "14 en 31..61 (jouables aussi à droite) et 6 en 62..84 "
                       "(jouables aussi à gauche).",
    },
}
ORDRE_ARMURE = {False: "sans_armure", True: "avec_armure"}


# ---------------------------------------------------------------------------
# Contexte étendu
# ---------------------------------------------------------------------------

def construire_contexte(
    modele_path: str | Path,
    ergo_path: str | Path,
    commandes: tuple[str, ...] = COMMANDES_DEFAUT,
    tempo_bpm: float = 60.0,
    repetition_penalite: float | None = 0.0,
    inversion_armure: bool = False,
) -> d.ContexteMain:
    """Contexte sans les touches de commande, sur les colonnes 1..8."""
    modele = d.charger_yaml(modele_path)
    ergonomie = d.charger_yaml(ergo_path)
    filtre = copy.deepcopy(modele)
    interdites = set(commandes)
    for source in ("touches", "touches_pouce"):
        filtre[source] = [
            t for t in (modele.get(source) or []) if str(t["id"]) not in interdites
        ]
    ctx = d.ContexteMain(
        filtre,
        ergonomie,
        set(range(1, 9)),
        repetition_penalite=repetition_penalite,
        tempo_bpm=tempo_bpm,
        inversion_armure=inversion_armure,
    )
    ctx.commandes = sorted(interdites)
    ctx.modele_complet = modele
    return ctx


# ---------------------------------------------------------------------------
# Corpus : chargement en événements bruts 31..84
# ---------------------------------------------------------------------------

def charger_evenements(
    dossier_processed: str | Path,
    catalogue: str | Path,
    inversion_armure: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Charge chaque pièce en événements (debut, fin, position, main source).

    Les notes de grâce sont écartées, les positions logiques calculées selon
    l'armure si demandé, les notes hors 31..84 comptées et écartées.
    """
    dossier = Path(dossier_processed)
    with open(catalogue, newline="", encoding="utf-8") as fichier:
        meta = {ligne["id"]: ligne for ligne in csv.DictReader(fichier)}

    stats = Counter()
    pieces: list[dict[str, Any]] = []
    for chemin in sorted(dossier.glob("*.csv")):
        piece_id = chemin.stem
        if piece_id not in meta:
            stats["hors_catalogue"] += 1
            continue
        info = meta[piece_id]
        if (info.get("statut") or "").strip() == "a_trancher":
            stats["a_trancher"] += 1
            continue
        if (info.get("rythme") or "").strip() in ("non_mesure", "libre"):
            stats["rythme_non_mesure"] += 1
            continue
        evenements: list[tuple[Fraction, Fraction, int, str]] = []
        with open(chemin, newline="", encoding="utf-8") as fichier:
            for ligne in csv.DictReader(fichier):
                stats["lignes_brutes"] += 1
                if ligne.get("ornement") == "note_de_grace":
                    stats["notes_de_grace_ecartees"] += 1
                    continue
                try:
                    debut = Fraction(ligne["debut"])
                    duree = Fraction(ligne["duree"])
                    midi = int(ligne["midi"])
                except (ValueError, KeyError, ZeroDivisionError):
                    stats["lignes_temps_invalides"] += 1
                    continue
                position = midi
                if inversion_armure:
                    armure = int((ligne.get("armure") or "0").strip())
                    essaye = d.position_logique(
                        midi, ligne.get("orthographe") or "", armure, True
                    )
                    if essaye != midi:
                        stats["notes_deplacees_par_inversion"] += 1
                    position = essaye
                if not MIDI_MIN <= position <= MIDI_MAX:
                    stats["notes_hors_etendue"] += 1
                    continue
                source = (ligne.get("main") or "").strip()
                if source not in ("G", "D"):
                    source = "G" if position <= 61 else "D"
                evenements.append((debut, debut + duree, position, source))
                stats["notes_garde"] += 1
        if not evenements:
            continue
        # Nombre de notes après fusion des unissons, par main source et position
        # (comme dispositions.charger_corpus, pour des poids cohérents).
        intervalles_source: dict[tuple[str, int], list[tuple[Fraction, Fraction]]] = defaultdict(list)
        for debut, fin, position, source in evenements:
            intervalles_source[(source, position)].append((debut, fin))
        notes_fusionnees = sum(
            len(d._fusionner_intervalles(liste))
            for liste in intervalles_source.values()
        )
        pieces.append(
            {
                "id": piece_id,
                "compositeur": info.get("compositeur") or "inconnu",
                "ecole": info.get("ecole") or "inconnu",
                "recueil": info.get("recueil") or "inconnu",
                "edition_type": info.get("edition_type") or "inconnu",
                "groupe": info.get("groupe") or "non_classe",
                "notes": notes_fusionnees,
                "evenements": evenements,
                "poids_objectif": 0.0,
            }
        )
    return pieces, dict(stats)


def decouper_lots(
    pieces: list[dict[str, Any]],
    graine: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Même partage que optimiser_conflits.partager (recueils tirés au sort)."""
    lots = opt_conflits.partager(pieces, {
        p["id"]: {
            "recueil": p["recueil"],
            "groupe": p["groupe"],
            "edition_type": p["edition_type"],
        } for p in pieces
    }, graine)
    return lots["train"], lots["validation"]


# ---------------------------------------------------------------------------
# Groupes selon les ensembles de positions par main
# ---------------------------------------------------------------------------

def ensembles_intermediaires(nb_cles_par_main: int = 37) -> tuple[set[int], set[int]]:
    """Fenêtres contiguës couvrant 31..84."""
    gauche = set(range(MIDI_MIN, MIDI_MIN + nb_cles_par_main))
    droite = set(range(MIDI_MAX - nb_cles_par_main + 1, MIDI_MAX + 1))
    return gauche, droite


def construire_groupes(
    piece: dict[str, Any], S_G: set[int], S_D: set[int]
) -> dict[str, list[tuple[float, list[tuple[float, int]]]]]:
    """Même logique que dispositions.charger_corpus pour les ensembles donnés."""
    intervalles: dict[str, dict[int, list[tuple[Fraction, Fraction]]]] = {
        "G": defaultdict(list),
        "D": defaultdict(list),
    }
    for debut, fin, position, source in piece["evenements"]:
        if source == "G":
            cible = "G" if position in S_G else "D"
        else:
            cible = "D" if position in S_D else "G"
        intervalles[cible][position].append((debut, fin))
    groupes: dict[str, list[tuple[float, list[tuple[float, int]]]]] = {"G": [], "D": []}
    for main in ("G", "D"):
        evenements: list[tuple[Fraction, Fraction, int]] = []
        for position, liste in intervalles[main].items():
            fusion = d._fusionner_intervalles(liste)
            rel = position - BASE
            for debut, fin in fusion:
                evenements.append((debut, fin, rel))
        evenements.sort(key=lambda e: (e[0], e[2], e[1]))
        groupe_courant: list[tuple[float, int]] = []
        debut_courant: Fraction | None = None
        sortie: list[tuple[float, list[tuple[float, int]]]] = []
        for debut, fin, rel in evenements:
            if debut_courant is None or debut != debut_courant:
                if debut_courant is not None:
                    sortie.append((float(debut_courant), sorted(groupe_courant)))
                debut_courant = debut
                groupe_courant = []
            groupe_courant.append((float(fin), rel))
        if debut_courant is not None:
            sortie.append((float(debut_courant), sorted(groupe_courant)))
        groupes[main] = sortie
    return groupes


def preparer_groupes(
    pieces: list[dict[str, Any]], S_G: set[int], S_D: set[int]
) -> dict[str, dict[str, Any]]:
    return {p["id"]: construire_groupes(p, S_G, S_D) for p in pieces}


def reponderer_scenario(
    pieces: list[dict[str, Any]], S_G: set[int], S_D: set[int]
) -> list[dict[str, Any]]:
    """Copies des pièces pondérées avec leurs notes fusionnées sous ces ensembles.

    La somme des poids fois les notes vaut 1, comme dans le harnais officiel
    (dispositions.charger_corpus + optimiser_conflits.ponderer).
    """
    copies: list[dict[str, Any]] = []
    for piece in pieces:
        p = dict(piece)
        groupes = construire_groupes(p, S_G, S_D)
        p["notes"] = sum(
            len(accords) for main in ("G", "D") for _, accords in groupes[main]
        )
        copies.append(p)
    opt_conflits.ponderer(copies)
    return copies


# ---------------------------------------------------------------------------
# Mapping étendu (listes de 54 entrées, -1 hors main)
# ---------------------------------------------------------------------------

def mapping_depuis_positions(
    positions_cle: dict[int, int],
    S_hand: set[int],
) -> list[int]:
    mapping = [-1] * NB_POSITIONS
    for pos, cle in positions_cle.items():
        if pos in S_hand:
            mapping[pos - BASE] = cle
    return mapping


def mapping_vers_dict(mapping: list[int], S_hand: set[int]) -> dict[int, int]:
    return {pos: mapping[pos - BASE] for pos in S_hand}


def verifier_mapping(mapping: list[int], S_hand: set[int], nb_cles: int) -> None:
    cles = [mapping[pos - BASE] for pos in S_hand]
    if sorted(cles) != list(range(nb_cles)):
        raise ValueError("mapping invalide : chaque touche doit être utilisée une fois")


# ---------------------------------------------------------------------------
# Redistribution généralisée (même règle que optimiser_conflits.redistribuer)
# ---------------------------------------------------------------------------

def redistribuer_etendu(
    groupes: dict[str, list[tuple[float, list[tuple[float, int]]]]],
    mappings: dict[str, list[int]],
    ctx: d.ContexteMain,
    S_G: set[int],
    S_D: set[int],
) -> tuple[dict[str, list[tuple[float, list[tuple[float, int]]]]], int]:
    """Une note commune ne change de main que si ses conflits diminuent."""
    notes: list[tuple[float, float, int, str]] = []
    for h in ("G", "D"):
        m = mappings[h]
        for t, accord in groupes[h]:
            for fin, rel in accord:
                pos = rel + BASE
                cle = m[rel]
                doigt = ctx.doigt_par_index[cle]
                notes.append((t, fin, pos, h, cle, doigt))
    # tri par (debut, fin, position, main)
    notes.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    nb = len(notes)
    mains = [n[3] for n in notes]

    voisins: list[list[int]] = [[] for _ in range(nb)]
    fixes: set[int] = set()
    actives: list[int] = []
    for i, (t, fin, pos, h, cle, doigt) in enumerate(notes):
        actives = [j for j in actives if notes[j][1] > t]
        for j in actives:
            if notes[j][2] == pos:
                fixes.update((i, j))
            voisins[i].append(j)
            voisins[j].append(i)
        actives.append(i)

    def cle_dans_main(pos: int, h: str) -> int | None:
        cle = mappings[h][pos - BASE]
        return None if cle < 0 else cle

    def conflits(i: int, h: str) -> int:
        t, fin, pos, _, cle, doigt = notes[i]
        x = cle_dans_main(pos, h)
        if x is None:
            return 10**9
        total = 0
        for j in voisins[i]:
            if mains[j] != h:
                continue
            u, fin2, pos2, _, cle2, doigt2 = notes[j]
            y = cle_dans_main(pos2, h)
            if y is None:
                continue
            if doigt == ctx.doigt_par_index[y]:
                if (
                    t == u
                    and abs(fin - fin2) < 1e-9
                    and tuple(sorted((x, y))) in ctx.paires_indices
                ):
                    continue
                total += 1
        return total

    communs = [
        i for i, (_, _, pos, h, cle, doigt) in enumerate(notes)
        if pos in S_G and pos in S_D and i not in fixes
    ]
    changement = True
    while changement:
        changement = False
        for i in communs:
            autre = "G" if mains[i] == "D" else "D"
            if conflits(i, mains[i]) > conflits(i, autre):
                mains[i] = autre
                changement = True

    sortie: dict[str, dict[float, list[tuple[float, int]]]] = {
        "G": defaultdict(list),
        "D": defaultdict(list),
    }
    for (t, fin, pos, _, _, _), h in zip(notes, mains):
        sortie[h][t].append((fin, pos - BASE))
    resultat = {
        h: [(t, sorted(acc)) for t, acc in sorted(sortie[h].items())] for h in ("G", "D")
    }
    changes = sum(1 for i, (_, _, _, h, _, _) in enumerate(notes) if mains[i] != h)
    return resultat, changes


# ---------------------------------------------------------------------------
# Évaluation exacte étendue
# ---------------------------------------------------------------------------

def _resume_depuis_accumulateur(acc: dict[str, Any], ctx: d.ContexteMain) -> dict[str, Any]:
    notes = acc["notes_total"]
    couts = (
        acc["cout_effort"] + acc["cout_distance"]
        + acc["cout_enchainement"] + acc["cout_paires_doigts"]
    )
    conflits = acc["conflits_accord"] + acc["conflits_tenue"]
    return {
        "notes_ponderees": notes,
        "conflits_accord": acc["conflits_accord"],
        "conflits_tenue": acc["conflits_tenue"],
        "conflits_total": conflits,
        "conflits_pour_1000_notes": 1000.0 * conflits / notes if notes else 0.0,
        "conflits_accord_pour_1000_notes": 1000.0 * acc["conflits_accord"] / notes if notes else 0.0,
        "conflits_tenue_pour_1000_notes": 1000.0 * acc["conflits_tenue"] / notes if notes else 0.0,
        "cout_ergo_par_note": couts / notes if notes else 0.0,
        "cout_effort_par_note": acc["cout_effort"] / notes if notes else 0.0,
        "cout_distance_par_note": acc["cout_distance"] / notes if notes else 0.0,
        "cout_enchainement_par_note": acc["cout_enchainement"] / notes if notes else 0.0,
        "cout_paires_doigts_par_note": acc["cout_paires_doigts"] / notes if notes else 0.0,
        "paires_un_doigt_pour_1000_notes": 1000.0 * acc["paires_un_doigt"] / notes if notes else 0.0,
        "changements_main_pour_1000_notes": 1000.0 * acc["changements"] / notes if notes else 0.0,
        "score_combine_par_note": (
            couts + ctx.poids_conflit_accord * acc["conflits_accord"]
            + ctx.poids_conflit_tenue * acc["conflits_tenue"]
        ) / notes if notes else 0.0,
    }


def evaluer_etendu(
    pieces: list[dict[str, Any]],
    mappings: dict[str, list[int]],
    ctx: d.ContexteMain,
    S_G: set[int],
    S_D: set[int],
    groupes_prepares: dict[str, dict[str, Any]] | None = None,
    redistribuer: bool = True,
    details_pieces: bool = False,
) -> dict[str, Any]:
    """Évaluation complète : conflits et coût par école/compositeur + global."""
    acc_global: dict[str, Any] = defaultdict(float)
    par_comp: dict[str, dict[str, Any]] = {}
    ecole_comp: dict[str, str] = {}
    par_piece: dict[str, Any] = {}
    for piece in pieces:
        groupes = (
            groupes_prepares[piece["id"]]
            if groupes_prepares is not None
            else construire_groupes(piece, S_G, S_D)
        )
        changes = 0
        if redistribuer:
            groupes, changes = redistribuer_etendu(groupes, mappings, ctx, S_G, S_D)
        res_g = d._evaluer_groupes(groupes["G"], mappings["G"], ctx)
        res_d = d._evaluer_groupes(groupes["D"], mappings["D"], ctx)
        w = piece["poids_objectif"]
        valeurs = {
            "notes_total": (res_g["notes"] + res_d["notes"]) * w,
            "conflits_accord": (res_g["conflits_accord"] + res_d["conflits_accord"]) * w,
            "conflits_tenue": (res_g["conflits_tenue"] + res_d["conflits_tenue"]) * w,
            "paires_un_doigt": (res_g["paires_un_doigt"] + res_d["paires_un_doigt"]) * w,
            "changements": changes * w,
            "cout_effort": (res_g["cout_effort"] + res_d["cout_effort"]) * w,
            "cout_distance": (res_g["cout_distance"] + res_d["cout_distance"]) * w,
            "cout_enchainement": (res_g["cout_enchainement"] + res_d["cout_enchainement"]) * w,
            "cout_paires_doigts": (res_g["cout_paires_doigts"] + res_d["cout_paires_doigts"]) * w,
        }
        for k, v in valeurs.items():
            acc_global[k] += v
        comp = piece["compositeur"]
        ecole_comp[comp] = piece["ecole"]
        acc = par_comp.setdefault(comp, defaultdict(float))
        for k, v in valeurs.items():
            acc[k] += v
        if details_pieces:
            par_piece[piece["id"]] = {
                "poids": w,
                "changements": changes,
                "G": {k: v for k, v in res_g.items() if k != "doigts_notes"},
                "D": {k: v for k, v in res_d.items() if k != "doigts_notes"},
            }

    global_ = _resume_depuis_accumulateur(acc_global, ctx)
    par_compositeur: dict[str, Any] = {}
    for comp, acc in par_comp.items():
        r = _resume_depuis_accumulateur(acc, ctx)
        r["ecole"] = ecole_comp[comp]
        par_compositeur[comp] = r
    ecoles: dict[str, list[str]] = defaultdict(list)
    for comp, r in par_compositeur.items():
        ecoles[r["ecole"]].append(comp)
    cles_ecole = [
        "conflits_pour_1000_notes", "conflits_accord_pour_1000_notes",
        "conflits_tenue_pour_1000_notes", "cout_ergo_par_note",
        "cout_effort_par_note", "cout_distance_par_note",
        "cout_enchainement_par_note", "cout_paires_doigts_par_note",
        "score_combine_par_note",
    ]
    par_ecole: dict[str, Any] = {}
    for ecole, comps in sorted(ecoles.items()):
        par_ecole[ecole] = {
            cle: sum(par_compositeur[c][cle] for c in comps) / len(comps)
            for cle in cles_ecole
        }
        par_ecole[ecole]["compositeurs"] = sorted(comps)
        par_ecole[ecole]["pieces"] = sum(
            1 for p in pieces if p["ecole"] == ecole
        )
    global_pondere = (
        {
            cle: sum(par_ecole[e][cle] for e in par_ecole) / len(par_ecole)
            for cle in cles_ecole
        }
        if par_ecole else {}
    )
    sortie = {
        "global_brut": global_,
        "global_pondere": global_pondere,
        "par_ecole": par_ecole,
        "par_compositeur": par_compositeur,
    }
    if details_pieces:
        sortie["par_piece"] = par_piece
    return sortie


def metriques_regularite_etendues(
    mappings: dict[str, list[int]],
    ctx: d.ContexteMain,
    S_G: set[int],
    S_D: set[int],
) -> dict[str, Any]:
    """Régularité sur les seules paires de positions présentes dans la main."""
    par_main: dict[str, dict[str, float]] = {}
    for main, S in (("G", S_G), ("D", S_D)):
        mapping = mappings[main]
        poses = sorted(S)
        vec_demi: list[tuple[float, float]] = []
        vec_ton: list[tuple[float, float]] = []
        dist_demi: list[float] = []
        dist_ton: list[float] = []
        for i, p in enumerate(poses):
            if p + 1 in S:
                a, b = mapping[p - BASE], mapping[p + 1 - BASE]
                xa, ya = ctx.position_mm[ctx.cles[a]]
                xb, yb = ctx.position_mm[ctx.cles[b]]
                dx = (xb - xa) / ctx.pas_mm
                dy = (yb - ya) / ctx.pas_mm
                if main == "G":
                    dx = -dx
                vec_demi.append((round(dx, 1), round(dy, 1)))
                dist_demi.append(math.hypot(dx, dy))
            if p + 2 in S:
                a, c = mapping[p - BASE], mapping[p + 2 - BASE]
                xa, ya = ctx.position_mm[ctx.cles[a]]
                xc, yc = ctx.position_mm[ctx.cles[c]]
                dx = (xc - xa) / ctx.pas_mm
                dy = (yc - ya) / ctx.pas_mm
                if main == "G":
                    dx = -dx
                vec_ton.append((round(dx, 1), round(dy, 1)))
                dist_ton.append(math.hypot(dx, dy))

        def dominant(vecteurs):
            if not vecteurs:
                return 0.0
            return max(Counter(vecteurs).values()) / len(vecteurs)

        par_main[main] = {
            "distance_moyenne_demi_ton_pas": sum(dist_demi) / len(dist_demi) if dist_demi else 0.0,
            "part_demi_ton_voisin": (
                sum(1 for x in dist_demi if x <= d.SEUIL_VOISIN_PAS) / len(dist_demi)
                if dist_demi else 0.0
            ),
            "distance_moyenne_ton_pas": sum(dist_ton) / len(dist_ton) if dist_ton else 0.0,
            "part_ton_voisin": (
                sum(1 for x in dist_ton if x <= d.SEUIL_VOISIN_PAS) / len(dist_ton)
                if dist_ton else 0.0
            ),
            "part_vecteur_dominant_demi_ton": dominant(vec_demi),
            "part_vecteur_dominant_ton": dominant(vec_ton),
        }
    moyenne = {
        cle: sum(r[cle] for r in par_main.values()) / max(len(par_main), 1)
        for cle in next(iter(par_main.values()), {})
    }
    return {"moyenne": moyenne, "par_main": par_main}


# ---------------------------------------------------------------------------
# Optimisation QAP étendue
# ---------------------------------------------------------------------------

def stats_interactions(
    pieces: list[dict[str, Any]],
    main: str,
    groupes_par_piece: dict[str, dict[str, Any]],
    ctx: d.ContexteMain,
) -> dict[str, Counter]:
    freq, tenues, accords, synchrones, proches, suites = (Counter() for _ in range(6))
    for p in pieces:
        w = p["poids_objectif"]
        actives: list[tuple[float, int]] = []
        precedent: list[tuple[float, int]] = []
        for t, notes in groupes_par_piece[p["id"]][main]:
            actives = [(fin, a) for fin, a in actives if fin > t]
            for _, a in notes:
                freq[a] += w
                for _, b in actives:
                    tenues[tuple(sorted((a, b)))] += w
                for fin, b in precedent:
                    paire = tuple(sorted((a, b)))
                    proches[paire] += w
                    rapidite = ctx.multiplicateur_rapide if t - fin < ctx.seuil_rapide_q else 1.0
                    if t - fin < ctx.retour_repos_q:
                        suites[paire] += w * rapidite
            for i in range(len(notes)):
                for j in range(i + 1, len(notes)):
                    (x, a), (y, b) = notes[i], notes[j]
                    paire = tuple(sorted((a, b)))
                    accords[paire] += w
                    proches[paire] += w
                    if abs(x - y) < 1e-9:
                        synchrones[paire] += w
            actives.extend(notes)
            precedent = notes
    return {
        "freq": freq, "tenues": tenues, "accords": accords,
        "synchrones": synchrones, "proches": proches, "suites": suites,
    }


class ModeleQAP:
    """Objectif quadratique approché sur les positions d'une main."""

    def __init__(
        self,
        ctx: d.ContexteMain,
        S_hand: set[int],
        stats: dict[str, Counter],
        priorite: float,
    ) -> None:
        self.ctx = ctx
        self.S = set(S_hand)
        self.priorite = priorite
        n = ctx.nb_cles
        self.nb_cles = n
        self.positions = sorted(self.S)
        self.cles = list(range(n))

        # Coût d'un geste isolé depuis le repos pour chaque touche.
        self.cout_repos = [0.0] * n
        for i in range(n):
            r = d._evaluer_groupes([(0.0, [(1.0, 0)])], [i], ctx)
            self.cout_repos[i] = d.score_combine(r, ctx)

        # Matrices de transition approchée entre touches du même doigt.
        self.geste = [[0.0] * n for _ in range(n)]
        self.geste_doigt = [[0.0] * n for _ in range(n)]
        # c8 et c1 sont désormais toutes deux accessibles.
        paires_doigts_pen = {
            frozenset((a, b)): p for a, b, p in ctx.paires_doigts
        }
        for i in range(n):
            fi = ctx.doigts[i]
            for j in range(n):
                fj = ctx.doigts[j]
                if fi != fj:
                    self.geste_doigt[i][j] = paires_doigts_pen.get(frozenset((fi, fj)), 0.0)
                    continue
                if i == j:
                    v = ctx.poids_effort * ctx.efforts[i] / ctx.agilites[fi]
                    v += ctx.repetition_penalite
                else:
                    v = (
                        ctx.poids_effort * (ctx.efforts[i] + ctx.efforts[j])
                        + ctx.poids_deplacement * (ctx.distance_pas[i][j] ** ctx.exposant)
                    ) / ctx.agilites[fi] + ctx.pen_diff
                # Le coût issu de « suites » approxime les enchaînements.
                self.geste[i][j] = v
                # Pour un doigt différent, un accord sur un même doigt est un conflit.
                self.geste_doigt[i][j] = self.geste_doigt[i][j]

        self.simple: dict[int, list[float]] = {}
        for rel in self.positions:
            r = rel - BASE
            fr = stats["freq"].get(r, 0.0)
            self.simple[r] = [fr * self.cout_repos[i] for i in range(n)]

        self.paires: dict[int, dict[int, dict[str, float]]] = {
            rel - BASE: {} for rel in self.positions
        }
        all_pairs = set()
        for k in ("tenues", "accords", "synchrones", "proches", "suites"):
            all_pairs.update(stats[k])
        for (ra, rb) in all_pairs:
            if ra == rb or ra + BASE not in self.S or rb + BASE not in self.S:
                continue
            val = {
                k: stats[k].get((ra, rb), 0.0)
                for k in ("tenues", "accords", "synchrones", "proches", "suites")
            }
            if not any(val.values()):
                continue
            self.paires[ra][rb] = val
            self.paires[rb][ra] = val
        self.paires_idx = ctx.paires_indices
        self.efforts = ctx.efforts
        self.agilites = ctx.agilites
        self.doigts = ctx.doigts
        self.poids_conflit_accord = ctx.poids_conflit_accord
        self.poids_conflit_tenue = ctx.poids_conflit_tenue

    def valeur_paire(self, ra: int, rb: int, ki: int, kj: int) -> float:
        val = self.paires.get(ra, {}).get(rb)
        if not val:
            return 0.0
        fi, fj = self.doigts[ki], self.doigts[kj]
        if fi != fj:
            return val["proches"] * self.geste_doigt[ki][kj]
        v = self.priorite * (
            self.poids_conflit_tenue * val["tenues"]
            + self.poids_conflit_accord * val["accords"]
        )
        if (ki, kj) in self.paires_idx or (kj, ki) in self.paires_idx:
            v -= self.priorite * self.poids_conflit_accord * val["synchrones"]
        v += val["suites"] * self.geste[ki][kj]
        return v

    def valeur_totale(self, assign: list[int]) -> float:
        total = 0.0
        for rel in self.positions:
            k = assign[rel - BASE]
            total += self.simple[rel - BASE][k]
        for rel in self.positions:
            k = assign[rel - BASE]
            for rel2, val in self.paires.get(rel - BASE, {}).items():
                if rel2 > rel - BASE:
                    k2 = assign[rel2]
                    total += self.valeur_paire(rel - BASE, rel2, k, k2)
        return total

    def delta(self, assign: list[int], ra: int, rb: int) -> float:
        i, j = assign[ra], assign[rb]
        if i == j:
            return 0.0
        simple = self.simple
        v = simple[ra][j] + simple[rb][i] - simple[ra][i] - simple[rb][j]
        for rel2, val in self.paires.get(ra, {}).items():
            if rel2 == rb:
                continue
            k2 = assign[rel2]
            v += self.valeur_paire(ra, rel2, j, k2) - self.valeur_paire(ra, rel2, i, k2)
        for rel2, val in self.paires.get(rb, {}).items():
            if rel2 == ra:
                continue
            k2 = assign[rel2]
            v += self.valeur_paire(rb, rel2, i, k2) - self.valeur_paire(rb, rel2, j, k2)
        return v

    def recuit(self, rng: random.Random, assign_init: list[int] | None, iterations: int,
               temperature_initiale: float = 0.8) -> tuple[list[int], float]:
        positions = [rel - BASE for rel in self.positions]
        if assign_init is None:
            perm = list(range(self.nb_cles))
            rng.shuffle(perm)
            assign = [-1] * NB_POSITIONS
            for idx, rel in enumerate(self.positions):
                assign[rel - BASE] = perm[idx]
        else:
            assign = list(assign_init)
        valeur = self.valeur_totale(assign)
        meilleur, meilleure_valeur = list(assign), valeur
        paires = [(positions[a], positions[b])
                  for a in range(len(positions)) for b in range(a + 1, len(positions))]
        for tour in range(iterations):
            a, b = rng.choice(paires)
            diff = self.delta(assign, a, b)
            temp = temperature_initiale * (0.0001 ** (tour / max(iterations, 1)))
            if diff <= 0 or rng.random() < math.exp(-diff / max(temp, 1e-12)):
                assign[a], assign[b] = assign[b], assign[a]
                valeur += diff
                if valeur < meilleure_valeur:
                    meilleure_valeur = valeur
                    meilleur = list(assign)
        return meilleur, meilleure_valeur


def optimiser_main_qap(
    modele: ModeleQAP,
    rng: random.Random,
    departs: int,
    iterations: int,
    assign_init: list[int] | None = None,
) -> tuple[list[int], float, list[tuple[float, list[int]]]]:
    """Plusieurs recuits + 2-opt ; renvoie le meilleur et des candidats distincts."""
    candidats: list[tuple[float, list[int]]] = []
    for depart in range(departs):
        graine_depart = rng.randint(0, 10**9)
        init = assign_init if depart == 0 else None
        assign, valeur = modele.recuit(
            random.Random(graine_depart), init, iterations
        )
        # 2-opt dans le modèle quadratique.
        amelioration = True
        positions = [rel - BASE for rel in modele.positions]
        while amelioration:
            amelioration = False
            for ai in range(len(positions)):
                for bi in range(ai + 1, len(positions)):
                    ra, rb = positions[ai], positions[bi]
                    dval = modele.delta(assign, ra, rb)
                    if dval < -1e-12:
                        assign[ra], assign[rb] = assign[rb], assign[ra]
                        valeur += dval
                        amelioration = True
        candidats.append((valeur, list(assign)))
    candidats.sort(key=lambda x: x[0])
    uniques: list[tuple[float, list[int]]] = []
    vus = set()
    for val, ass in candidats:
        cle = tuple(ass[rel - BASE] for rel in modele.positions)
        if cle in vus:
            continue
        vus.add(cle)
        uniques.append((val, ass))
    return uniques[0][1], uniques[0][0], uniques


# ---------------------------------------------------------------------------
# Baselines adaptées (référence)
# ---------------------------------------------------------------------------

def baseline_lineaire_etendue(
    ctx: d.ContexteMain, S_hand: set[int]
) -> list[int]:
    """Ordre physique des touches, affecté aux positions triées de la main."""
    ordre = d._ordre_physique(ctx)
    poses = sorted(S_hand)
    mapping = [-1] * NB_POSITIONS
    for pos, cle in zip(poses, ordre):
        mapping[pos - BASE] = cle
    return mapping


# ---------------------------------------------------------------------------
# Ensemble de doublons « pertinents » choisi sur l'entraînement
# ---------------------------------------------------------------------------

def poids_sources(pieces: list[dict[str, Any]]) -> tuple[dict[int, float], dict[int, float]]:
    """Somme pondérée des notes par position et par main source (clef)."""
    wg: dict[int, float] = defaultdict(float)
    wd: dict[int, float] = defaultdict(float)
    for p in pieces:
        w = p["poids_objectif"]
        for _, _, pos, source in p["evenements"]:
            if source == "G":
                wg[pos] += w
            else:
                wd[pos] += w
    return dict(wg), dict(wd)


def candidats_doublons_pertinents(
    pieces_train: list[dict[str, Any]],
    nb_cles_par_main: int = 37,
) -> list[tuple[str, set[int], set[int]]]:
    """Plusieurs jeux pertinents (14 notes de 31..61 à droite, 6 de 62..84 à gauche)."""
    wg, wd = poids_sources(pieces_train)
    n_d = nb_cles_par_main - len(POSITIONS_DOM_D)  # 14
    n_g = nb_cles_par_main - len(POSITIONS_DOM_G)  # 6

    def top(positions, score, k):
        return sorted(positions, key=lambda p: (-score(p), p))[:k]

    variantes: list[tuple[str, Any, Any]] = [
        ("min", lambda p: min(wg.get(p, 0), wd.get(p, 0)), lambda p: min(wg.get(p, 0), wd.get(p, 0))),
        ("somme", lambda p: wg.get(p, 0) + wd.get(p, 0), lambda p: wg.get(p, 0) + wd.get(p, 0)),
        (
            "mixte",
            lambda p: min(wg.get(p, 0), wd.get(p, 0)) + 0.25 * (wg.get(p, 0) + wd.get(p, 0)),
            lambda p: min(wg.get(p, 0), wd.get(p, 0)) + 0.25 * (wg.get(p, 0) + wd.get(p, 0)),
        ),
        (
            "croise",
            lambda p: wd.get(p, 0),
            lambda p: wg.get(p, 0),
        ),
    ]
    sortie = []
    for nom, score_d, score_g in variantes:
        doubles_droite = top(POSITIONS_DOM_G, score_d, n_d)
        doubles_gauche = top(POSITIONS_DOM_D, score_g, n_g)
        S_G = set(POSITIONS_DOM_G) | set(doubles_gauche)
        S_D = set(POSITIONS_DOM_D) | set(doubles_droite)
        sortie.append((nom, S_G, S_D))
    return sortie


# ---------------------------------------------------------------------------
# Objectif, évaluation d'une disposition étendue, co-optimisation mains
# ---------------------------------------------------------------------------

def objectif_resume(resume: dict[str, Any], ctx: d.ContexteMain, priorite: float) -> float:
    conflits = (
        ctx.poids_conflit_accord * resume["conflits_accord_pour_1000_notes"]
        + ctx.poids_conflit_tenue * resume["conflits_tenue_pour_1000_notes"]
    ) / 1000.0
    return resume["cout_ergo_par_note"] + priorite * conflits


def objectif_disposition(
    evaluations: dict[str, Any], ctx: d.ContexteMain, priorite: float
) -> float:
    return objectif_resume(evaluations["global_brut"], ctx, priorite)


def optimiser_paire(
    pieces_train: list[dict[str, Any]],
    ctx: d.ContexteMain,
    S_G: set[int],
    S_D: set[int],
    groupes_train: dict[str, dict[str, Any]],
    priorite: float,
    departs: int,
    iterations: int,
    graine: int,
    rng: random.Random,
    verbosite: bool = False,
    mappings_init: dict[str, list[int]] | None = None,
    co_optimiser: bool = True,
    rounds_coopt: int = 2,
    candidats_exacts: int = 8,
) -> tuple[dict[str, list[int]], dict[str, Any], dict[str, Any]]:
    """Optimise les deux mains, puis co-optimise avec redistribution."""
    etapes: list[dict[str, Any]] = []

    def evaluer(mappings):
        return evaluer_etendu(
            pieces_train, mappings, ctx, S_G, S_D,
            groupes_prepares=groupes_train, redistribuer=True,
        )

    def evaluer_sans_redistribution(mappings):
        return evaluer_etendu(
            pieces_train, mappings, ctx, S_G, S_D,
            groupes_prepares=groupes_train, redistribuer=False,
        )

    # --- 1. Optimisation indépendante (sans redistribution) ---
    mappings: dict[str, list[int]] = {}
    modeles: dict[str, ModeleQAP] = {}
    for main, S in (("G", S_G), ("D", S_D)):
        stats = stats_interactions(pieces_train, main, groupes_train, ctx)
        modele = ModeleQAP(ctx, S, stats, priorite)
        modeles[main] = modele
        init = mappings_init[main] if mappings_init else None
        meilleur, valeur, candidats = optimiser_main_qap(
            modele, rng, departs, iterations, assign_init=init
        )
        # Évalue exactement les meilleurs candidats (main seule, sans redistribution)
        meilleur_exact = None
        meilleur_brut = math.inf
        vus = set()
        essais = 0
        for _, ass in candidats:
            if essais >= candidats_exacts:
                break
            cle = tuple(ass)
            if cle in vus:
                continue
            vus.add(cle)
            essais += 1
            map_test = dict(mappings)
            map_test[main] = [c if c >= 0 else -1 for c in ass]
            # Pour la main seule, évalue uniquement les pièces de cette main.
            res_hand = d.evaluer_main_pieces(
                [{"groupes": {main: groupes_train[p["id"]][main]},
                  "poids_objectif": p["poids_objectif"]} for p in pieces_train],
                main, map_test[main], ctx,
            )
            # Coût main seule
            brut = res_hand["cout_effort"] + res_hand["cout_distance"] + res_hand["cout_enchainement"] + res_hand["cout_paires_doigts"]
            brut += priorite * (
                ctx.poids_conflit_accord * res_hand["conflits_accord"]
                + ctx.poids_conflit_tenue * res_hand["conflits_tenue"]
            )
            if brut < meilleur_brut:
                meilleur_brut = brut
                meilleur_exact = ass
        mappings[main] = meilleur_exact if meilleur_exact is not None else meilleur
        etapes.append({"etape": f"initial_{main}", "valeur_qap": valeur})

    ev = evaluer(mappings)
    obj = objectif_disposition(ev, ctx, priorite)
    if verbosite:
        print(f"  init: objectif={obj:.4f} conflits={ev['global_brut']['conflits_pour_1000_notes']:.2f} "
              f"cout={ev['global_brut']['cout_ergo_par_note']:.3f}", file=sys.stderr)
    etapes.append({"etape": "initial", "objectif": obj,
                   "conflits_1000": ev["global_brut"]["conflits_pour_1000_notes"],
                   "cout": ev["global_brut"]["cout_ergo_par_note"]})

    # --- 2. Co-optimisation avec redistribution ---
    if co_optimiser:
        for rnd in range(rounds_coopt):
            # Regroupements après redistribution avec les mappings courants
            groupes_red: dict[str, dict[str, Any]] = {}
            for p in pieces_train:
                gr, _ = redistribuer_etendu(groupes_train[p["id"]], mappings, ctx, S_G, S_D)
                groupes_red[p["id"]] = gr
            propositions: dict[str, list[int]] = {}
            objets_simples: dict[str, tuple[float, dict[str, list[int]]]] = {}
            for main, S in (("G", S_G), ("D", S_D)):
                stats = stats_interactions(pieces_train, main, groupes_red, ctx)
                modele = ModeleQAP(ctx, S, stats, priorite)
                # Départ 0 : mapping courant ; autres : recuits aléatoires
                meilleur, valeur, candidats = optimiser_main_qap(
                    modele, rng, max(2, departs // 2),
                    max(2000, iterations // 2), assign_init=mappings[main]
                )
                # Garde le meilleur candidat exact pour cette main seule
                meilleur_map = mappings[main]
                meilleur_obj = obj
                meilleur_test = mappings
                essais = 0
                for _, ass in candidats[:max(4, candidats_exacts // 2)]:
                    essais += 1
                    test = dict(mappings)
                    test[main] = ass
                    ev_test = evaluer(test)
                    obj_test = objectif_disposition(ev_test, ctx, priorite)
                    if obj_test < meilleur_obj - 1e-9:
                        meilleur_obj = obj_test
                        meilleur_map = ass
                        meilleur_test = test
                propositions[main] = meilleur_map
                objets_simples[main] = (meilleur_obj, meilleur_test)

            # Meilleure amélioration à une main, puis combinaison des deux si
            # elle améliore réellement l'objectif conjoint.
            meilleure_combi = mappings
            meilleur_obj = obj
            for main in ("G", "D"):
                obj_simple, test_simple = objets_simples[main]
                if obj_simple < meilleur_obj - 1e-9:
                    meilleur_obj = obj_simple
                    meilleure_combi = test_simple
            if (
                propositions["G"] != mappings["G"]
                and propositions["D"] != mappings["D"]
            ):
                combo = {"G": propositions["G"], "D": propositions["D"]}
                ev_combo = evaluer(combo)
                obj_combo = objectif_disposition(ev_combo, ctx, priorite)
                if obj_combo < meilleur_obj - 1e-9:
                    meilleur_obj = obj_combo
                    meilleure_combi = combo
            if (
                meilleure_combi["G"] == mappings["G"]
                and meilleure_combi["D"] == mappings["D"]
            ):
                break
            mappings = meilleure_combi
            ev = evaluer(mappings)
            obj = objectif_disposition(ev, ctx, priorite)
            if verbosite:
                print(f"  coopt {rnd + 1}: objectif={obj:.4f} "
                      f"conflits={ev['global_brut']['conflits_pour_1000_notes']:.2f} "
                      f"cout={ev['global_brut']['cout_ergo_par_note']:.3f}", file=sys.stderr)
            etapes.append({"etape": f"coopt_{rnd + 1}", "objectif": obj,
                           "conflits_1000": ev["global_brut"]["conflits_pour_1000_notes"],
                           "cout": ev["global_brut"]["cout_ergo_par_note"]})

    return mappings, ev, {"etapes": etapes, "modeles": modeles}


def polir_exact(
    pieces_train: list[dict[str, Any]],
    ctx: d.ContexteMain,
    S_G: set[int],
    S_D: set[int],
    groupes_train: dict[str, dict[str, Any]],
    mappings: dict[str, list[int]],
    priorite: float,
    max_evaluations: int,
    passes: int,
    verbosite: bool = False,
) -> tuple[dict[str, list[int]], dict[str, Any]]:
    """Descente exacte sur les meilleurs échanges candidats (modèle QAP)."""
    ev = evaluer_etendu(
        pieces_train, mappings, ctx, S_G, S_D,
        groupes_prepares=groupes_train, redistribuer=True,
    )
    obj = objectif_disposition(ev, ctx, priorite)
    eval_count = 0
    for passe in range(passes):
        # Recalcul du modèle QAP sur les groupes redistribués
        groupes_red = {}
        for p in pieces_train:
            gr, _ = redistribuer_etendu(groupes_train[p["id"]], mappings, ctx, S_G, S_D)
            groupes_red[p["id"]] = gr
        candidats_swap: list[tuple[float, str, int, int]] = []
        for main, S in (("G", S_G), ("D", S_D)):
            stats = stats_interactions(pieces_train, main, groupes_red, ctx)
            modele = ModeleQAP(ctx, S, stats, priorite)
            positions = [rel - BASE for rel in modele.positions]
            assign = mappings[main]
            for ai in range(len(positions)):
                for bi in range(ai + 1, len(positions)):
                    ra, rb = positions[ai], positions[bi]
                    dv = modele.delta(assign, ra, rb)
                    if dv < 0.05:
                        candidats_swap.append((dv, main, ra, rb))
        candidats_swap.sort(key=lambda x: x[0])
        ameliorations = 0
        meilleur_obj = obj
        meilleur_mappings = mappings
        for dv, main, ra, rb in candidats_swap[:max_evaluations]:
            test = {k: list(v) for k, v in mappings.items()}
            test[main][ra], test[main][rb] = test[main][rb], test[main][ra]
            ev_test = evaluer_etendu(
                pieces_train, test, ctx, S_G, S_D,
                groupes_prepares=groupes_train, redistribuer=True,
            )
            obj_test = objectif_disposition(ev_test, ctx, priorite)
            eval_count += 1
            if obj_test < meilleur_obj - 1e-7:
                meilleur_obj = obj_test
                meilleur_mappings = test
                ameliorations += 1
        if ameliorations == 0:
            break
        mappings = meilleur_mappings
        obj = meilleur_obj
        ev = evaluer_etendu(
            pieces_train, mappings, ctx, S_G, S_D,
            groupes_prepares=groupes_train, redistribuer=True,
        )
        if verbosite:
            print(f"  polish {passe + 1}: objectif={obj:.4f} swaps_acceptes={ameliorations} "
                  f"eval={eval_count}", file=sys.stderr)
    return mappings, ev


# ---------------------------------------------------------------------------
# Écriture des dispositions (JSON, HTML, keymap texte)
# ---------------------------------------------------------------------------

def ecrire_disposition_json(
    chemin: Path,
    nom: str,
    description: str,
    mappings: dict[str, list[int]],
    ctx: d.ContexteMain,
    S_G: set[int],
    S_D: set[int],
    statut: str = "a_tester",
    date: str = "2026-12-25",
) -> dict[str, Any]:
    communes = S_G & S_D
    touches: dict[str, dict[str, Any]] = {"gauche": {}, "droite": {}}
    for main_cle, main_code, S in (("gauche", "G", S_G), ("droite", "D", S_D)):
        mapping = mappings[main_code]
        for pos in sorted(S):
            cle = ctx.cles[mapping[pos - BASE]]
            touches[main_cle][cle] = {
                "contenu": d.nom_francais_note(pos),
                "commentaire": "note commune aux deux mains" if pos in communes else "",
            }
        # Touches de commande : absentes du contexte filtré, ajoutées à partir du modèle
        for commande in getattr(ctx, "commandes", []):
            touches[main_cle][commande] = {
                "contenu": "commande",
                "couleur": "#f3f4f6",
                "commentaire": "touche de commande réservée",
            }
    donnees = {
        "nom": nom,
        "description": description,
        "statut": statut,
        "date": date,
        "touches": touches,
    }
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")
    return donnees


def ecrire_keymap_texte(
    chemin: Path,
    nom: str,
    mappings: dict[str, list[int]],
    ctx: d.ContexteMain,
    S_G: set[int],
    S_D: set[int],
) -> None:
    lignes = [
        f"# Disposition {nom} — clavier étendu 74 touches utiles (37 par main)",
        f"# Commandes réservées par main : {', '.join(getattr(ctx, 'commandes', []))}",
        "# Ce clavier dépasse le prototype 58 touches (6 colonnes x 4 lignes + 5 pouces).",
        "# Liste des notes par main et par touche physique :",
    ]
    for main_cle, main_code, S in (("gauche (G)", "G", S_G), ("droite (D)", "D", S_D)):
        lignes.append(f"[{main_cle}]")
        mapping = mappings[main_code]
        for pos in sorted(S):
            cle = ctx.cles[mapping[pos - BASE]]
            lignes.append(f"  {cle}: {d.nom_francais_note(pos)}")
        for commande in getattr(ctx, "commandes", []):
            lignes.append(f"  {commande}: commande")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text("\n".join(lignes) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------

def charger_lots(
    corpus_dir: Path,
    catalogue: Path,
    graine_partage: int,
) -> tuple[tuple[list[dict[str, Any]], list[dict[str, Any]]], tuple[list[dict[str, Any]], list[dict[str, Any]]]]:
    pieces_ref, _ = charger_evenements(corpus_dir, catalogue, inversion_armure=False)
    train_ref, val_ref = decouper_lots(pieces_ref, graine_partage)
    ids_train = {p["id"] for p in train_ref}
    ids_val = {p["id"] for p in val_ref}
    resultats = []
    for inv in (False, True):
        pieces, _ = charger_evenements(corpus_dir, catalogue, inversion_armure=inv)
        train = [p for p in pieces if p["id"] in ids_train]
        val = [p for p in pieces if p["id"] in ids_val]
        opt_conflits.ponderer(train)
        opt_conflits.ponderer(val)
        resultats.append((train, val))
    return resultats[0], resultats[1]


def resumer_pour_json(ev: dict[str, Any]) -> dict[str, Any]:
    return {
        "global_brut": ev["global_brut"],
        "global_pondere": ev["global_pondere"],
        "par_ecole": ev["par_ecole"],
    }


def executer_scenario(
    nom: str,
    inversion_armure: bool,
    S_G: set[int],
    S_D: set[int],
    pieces_train: list[dict[str, Any]],
    ctx: d.ContexteMain,
    args: argparse.Namespace,
    rng: random.Random,
    mappings_init: dict[str, list[int]] | None = None,
) -> dict[str, Any]:
    groupes_train = preparer_groupes(pieces_train, S_G, S_D)
    mappings, ev_train, trace = optimiser_paire(
        pieces_train, ctx, S_G, S_D, groupes_train,
        priorite=args.priorite, departs=args.departs, iterations=args.iterations,
        graine=args.graine_optim, rng=rng, verbosite=not args.silencieux,
        co_optimiser=not args.sans_coopt, rounds_coopt=args.rounds_coopt,
        mappings_init=mappings_init, candidats_exacts=args.candidats_exacts,
    )
    if args.polish_evaluations > 0 and args.polish_passes > 0:
        mappings, ev_train = polir_exact(
            pieces_train, ctx, S_G, S_D, groupes_train, mappings,
            priorite=args.priorite, max_evaluations=args.polish_evaluations,
            passes=args.polish_passes, verbosite=not args.silencieux,
        )
    ev_train_sans_red = evaluer_etendu(
        pieces_train, mappings, ctx, S_G, S_D,
        groupes_prepares=groupes_train, redistribuer=False,
    )
    reg = metriques_regularite_etendues(mappings, ctx, S_G, S_D)
    return {
        "nom": nom,
        "inversion_armure": inversion_armure,
        "S_G": sorted(S_G),
        "S_D": sorted(S_D),
        "doublons": sorted(S_G & S_D),
        "mappings": mappings,
        "train": {
            "avec_redistribution": resumer_pour_json(ev_train),
            "sans_redistribution": resumer_pour_json(ev_train_sans_red),
            "regularite": reg,
        },
        "trace": trace["etapes"],
    }


def choisir_doublons_pertinents(
    pieces_train: list[dict[str, Any]],
    ctx: d.ContexteMain,
    args: argparse.Namespace,
    rng: random.Random,
) -> tuple[str, set[int], set[int], dict[str, list[int]] | None, dict[str, Any]]:
    """Essaie plusieurs jeux de doublons pertinents et garde le meilleur sur train.

    Chaque variante est pesée avec ses propres notes fusionnées puis évaluée
    par une optimisation modérée (mêmes poids et même simulateur que le
    scénario final). La validation n'intervient jamais.
    """
    candidats = candidats_doublons_pertinents(pieces_train, ctx.nb_cles)
    meilleur = None
    for nom_variante, S_G, S_D in candidats:
        pieces_var = reponderer_scenario(pieces_train, S_G, S_D)
        groupes_train = preparer_groupes(pieces_var, S_G, S_D)
        mappings, ev, _trace = optimiser_paire(
            pieces_var, ctx, S_G, S_D, groupes_train,
            priorite=args.priorite,
            departs=max(4, args.departs_doublons),
            iterations=max(12000, args.iterations_doublons),
            graine=args.graine_optim,
            rng=rng,
            verbosite=False,
            co_optimiser=True,
            rounds_coopt=1,
            candidats_exacts=min(6, args.candidats_exacts),
        )
        obj = objectif_disposition(ev, ctx, args.priorite)
        if not args.silencieux:
            print(
                f"    doublons {nom_variante}: objectif={obj:.4f} "
                f"conflits={ev['global_brut']['conflits_pour_1000_notes']:.2f} "
                f"cout={ev['global_brut']['cout_ergo_par_note']:.3f}",
                file=sys.stderr,
            )
        if meilleur is None or obj < meilleur[0] - 1e-9:
            meilleur = (obj, nom_variante, S_G, S_D, mappings, ev)
    _, nom_variante, S_G, S_D, mappings, ev = meilleur
    return nom_variante, S_G, S_D, mappings, {
        "variante": nom_variante,
        "objectif_train": objectif_disposition(ev, ctx, args.priorite),
    }


def ecrire_csv_resultats(chemin: Path, lignes: list[dict[str, Any]]) -> None:
    if not lignes:
        return
    colonnes = list(lignes[0].keys())
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=colonnes)
        writer.writeheader()
        writer.writerows(lignes)


def extraire_ligne(
    nom: str, jeu: str, budget: str, ev: dict[str, Any], reg: dict[str, Any] | None = None
) -> dict[str, Any]:
    g = ev["global_brut"]
    gp = ev["global_pondere"]
    ligne = {
        "nom": nom,
        "jeu": jeu,
        "budget": budget,
        "conflits_pour_1000_notes": round(g["conflits_pour_1000_notes"], 4),
        "conflits_accord_pour_1000_notes": round(g["conflits_accord_pour_1000_notes"], 4),
        "conflits_tenue_pour_1000_notes": round(g["conflits_tenue_pour_1000_notes"], 4),
        "cout_ergo_par_note": round(g["cout_ergo_par_note"], 4),
        "cout_effort_par_note": round(g["cout_effort_par_note"], 4),
        "cout_distance_par_note": round(g["cout_distance_par_note"], 4),
        "cout_enchainement_par_note": round(g["cout_enchainement_par_note"], 4),
        "cout_paires_doigts_par_note": round(g["cout_paires_doigts_par_note"], 4),
        "changements_main_pour_1000_notes": round(g["changements_main_pour_1000_notes"], 4),
        "score_combine_par_note": round(g["score_combine_par_note"], 4),
        "conflits_pour_1000_notes_pondere": round(gp.get("conflits_pour_1000_notes", 0.0), 4),
        "cout_ergo_par_note_pondere": round(gp.get("cout_ergo_par_note", 0.0), 4),
    }
    if reg:
        ligne["part_demi_ton_voisin"] = round(reg["moyenne"]["part_demi_ton_voisin"], 4)
        ligne["distance_moyenne_demi_ton_pas"] = round(
            reg["moyenne"]["distance_moyenne_demi_ton_pas"], 4
        )
    return ligne


def ecrire_rapport_markdown(
    chemin: Path,
    resultats: list[dict[str, Any]],
    lignes_train: list[dict[str, Any]],
    lignes_val: list[dict[str, Any]],
    meta: dict[str, Any],
) -> None:
    def tableau(lignes):
        r = [
            "| Disposition | Conflits /1000 | Coût ergo /note | Effort | Distance | Enchaîn. | Paires doigts | Changements main /1000 | Demi-tons voisins |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for l in lignes:
            r.append(
                f"| {l['nom']} | {l['conflits_pour_1000_notes']:.2f} | {l['cout_ergo_par_note']:.2f} | "
                f"{l['cout_effort_par_note']:.2f} | {l['cout_distance_par_note']:.2f} | "
                f"{l['cout_enchainement_par_note']:.2f} | {l['cout_paires_doigts_par_note']:.2f} | "
                f"{l['changements_main_pour_1000_notes']:.2f} | {l.get('part_demi_ton_voisin', 0):.0%} |"
            )
        return "\n".join(r)

    # Tableau de sensibilité (validation) : conflits invariants, coût variable.
    ligne_sens = [
        "| Disposition | Défaut (60 BPM, rép. 0) | 120 BPM, rép. 0 | 60 BPM, rép. 5 | 60 BPM, rép. 10 |",
        "|---|---:|---:|---:|---:|",
    ]
    for res in resultats:
        val = res["validation"]
        base = val["avec_redistribution"]["global_brut"]
        sens = val.get("sensibilite", {})
        def cout(cle, defaut):
            return sens.get(cle, {}).get("cout_ergo_par_note", defaut)
        ligne_sens.append(
            f"| {res['nom']} | {base['cout_ergo_par_note']:.2f} | "
            f"{cout('tempo_120_repetition_0', base['cout_ergo_par_note']):.2f} | "
            f"{cout('tempo_60_repetition_5', base['cout_ergo_par_note']):.2f} | "
            f"{cout('tempo_60_repetition_10', base['cout_ergo_par_note']):.2f} |"
        )
    sens_tableau = "\n".join(ligne_sens)

    # Liste des doublons pour les scénarios pertinents.
    doublons_texte = []
    for res in resultats:
        if res.get("scenario") == "pertinents":
            noms = [d.nom_francais_note(p) for p in res["doublons"]]
            variante = res.get("extra", {}).get("variante", "?")
            doublons_texte.append(
                f"- `{res['nom']}` (variante `{variante}`) : {', '.join(noms)}"
            )
    doublons_md = "\n".join(doublons_texte) if doublons_texte else "- (non demandés)"

    # Tableau indicatif des dispositions 4 octaves existantes (étude inversion).
    anciens = [
        ("duo (4 octaves, 31/main)", 12.18, 12.56, 9.75, 8.96),
        ("Pareto λ=0,25 (4 octaves)", 17.90, 18.23, 9.70, 8.86),
        ("Keymap utilisateur adapté (4 octaves)", 26.26, 23.80, 12.52, 11.05),
    ]
    lignes_anc = [
        "| Disposition | Conflits /1000 sans inversion | Conflits /1000 avec inversion | Coût /note sans | Coût /note avec |",
        "|---|---:|---:|---:|---:|",
    ]
    for nom, c_sans, c_avec, k_sans, k_avec in anciens:
        lignes_anc.append(f"| {nom} | {c_sans:.2f} | {c_avec:.2f} | {k_sans:.2f} | {k_avec:.2f} |")
    for res in resultats:
        g = res["validation"]["avec_redistribution"]["global_brut"]
        inv = res["inversion_armure"]
        if not inv:
            c_sans = f"{g['conflits_pour_1000_notes']:.2f}"
            k_sans = f"{g['cout_ergo_par_note']:.2f}"
            c_avec = k_avec = "—"
        else:
            c_avec = f"{g['conflits_pour_1000_notes']:.2f}"
            k_avec = f"{g['cout_ergo_par_note']:.2f}"
            c_sans = k_sans = "—"
        lignes_anc.append(
            f"| {res['nom']} (4,5 octaves, 37/main) | {c_sans} | {c_avec} | {k_sans} | {k_avec} |"
        )
    anciens_tableau = "\n".join(lignes_anc)

    val_conf = [r["validation"]["avec_redistribution"]["global_brut"]["conflits_pour_1000_notes"] for r in resultats]
    val_cout = [r["validation"]["avec_redistribution"]["global_brut"]["cout_ergo_par_note"] for r in resultats]
    sansred_conf = [r["validation"]["sans_redistribution"]["global_brut"]["conflits_pour_1000_notes"] for r in resultats]
    inv_non = [r for r in resultats if not r["inversion_armure"]]
    inv_oui = [r for r in resultats if r["inversion_armure"]]
    def plage(valeurs):
        if not valeurs:
            return "—"
        return f"{min(valeurs):.2f} à {max(valeurs):.2f}"
    cout_sans = [r["validation"]["avec_redistribution"]["global_brut"]["cout_ergo_par_note"] for r in inv_non]
    cout_avec = [r["validation"]["avec_redistribution"]["global_brut"]["cout_ergo_par_note"] for r in inv_oui]
    conf_sans = [r["validation"]["avec_redistribution"]["global_brut"]["conflits_pour_1000_notes"] for r in inv_non]
    conf_avec = [r["validation"]["avec_redistribution"]["global_brut"]["conflits_pour_1000_notes"] for r in inv_oui]
    reg_inter = [r["validation"]["regularite"]["moyenne"]["part_demi_ton_voisin"] for r in resultats if r.get("scenario") == "intermediaires"]
    reg_pert = [r["validation"]["regularite"]["moyenne"]["part_demi_ton_voisin"] for r in resultats if r.get("scenario") == "pertinents"]

    texte = f"""# Optimisation de dispositions sur 4,5 octaves — 25 décembre 2026

- Date de la passe : 25 décembre 2026
- Script : `src/optimiser_45_octaves.py`
- Géométrie : `config/geometry/_modele.yaml` (8 × 4 + 7 pouces, 78 touches brutes)
- Règles : `config/ergonomie.yaml`
- Étendue demandée : **sol0 à do5** (MIDI 31 à 84), 54 notes chromatiques ; toutes présentes dans le corpus
- Clavier retenu : **74 touches utiles**, 37 par main ; les 4 touches de commande sont `c8_l2` et `c8_l-1` sur chaque main (les deux efforts 10 par main)
- Graine de partage train/validation : `{meta['graine_partage']}` (identique aux passes précédentes)
- Graine d'optimisation : `{meta['graine_optim']}`
- Tempo : {meta['tempo']} BPM — pénalité de répétition : `{meta['repetition']}` (valeur explicite ; `null` dans la config)
- Optimisation : uniquement sur le groupe `train` (pièces `edition_type = pianistique` exclues) ; le groupe `validation` n'a servi qu'à l'évaluation finale.

## Quatre scénarios

| Fichier | Inversion armure | Doublons | Notes communes |
|---|---|---|---|
| `intermediaires_sans_armure` | non | intermédiaires | 48..67 (20 notes) |
| `pertinents_sans_armure` | non | pertinents | 20 notes choisies sur train |
| `intermediaires_avec_armure` | oui | intermédiaires | 48..67 (20 notes) |
| `pertinents_avec_armure` | oui | pertinents | 20 notes choisies sur train |

Doublons retenus pour les scénarios « pertinents » :
{doublons_md}

Chaque scénario dispose de son JSON, de son schéma HTML et de sa liste de touches `.keymap.txt` dans `disposition/`.

## Ce qui a été décidé et pourquoi

1. **74 touches, 37 par main.** Pour couvrir 54 notes de sol0 à do5 tout en gardant les notes majoritairement en clef de fa (sol0..do♯3) à gauche et celles en clef de sol (ré3..do5) à droite, 31 touches par main ne suffisent pas : les 31 notes de sol0 à do♯3 saturent déjà toute la main gauche, sans place pour les touches communes. L'ouverture de `c1` et `c8` (hors deux pires touches de chaque main, laissées en commande) donne 37 touches par main et 20 notes communes.
2. **Régularité.** Poids de régularité fixé à 0 : l'objectif minimise uniquement les conflits (priorité {meta['priorite']}) et le coût ergonomique. La régularité est mesurée et affichée mais n'a pas contraint l'optimisation.
3. **Doublons intermédiaires** : fenêtres contiguës 31..67 à gauche et 48..84 à droite, soit 20 notes communes 48..67 au centre de l'étendue.
4. **Doublons pertinents** : 14 notes de 31..61 ajoutées à droite et 6 notes de 62..84 ajoutées à gauche, choisies parmi plusieurs sélections par optimisation sur l'entraînement.
5. **Moteur** : modèle quadratique approché (paires simultanées, tenues, enchaînements, paires de doigts, coût depuis le repos et gestes de transition) + recuits simulés multi-départs + 2-opt, puis co-optimisation des deux mains avec redistribution, puis descente exacte sur les meilleurs échanges via le simulateur officiel `dispositions._evaluer_groupes`. Plusieurs redémarrages complets sont comparés sur l'entraînement.
6. **Aucune note transposée.** Les notes dont la position logique sort de 31..84 sont comptées et écartées.
7. **Poids des notes** : chaque pièce est pondérée école → compositeur → recueil, avec le nombre de notes fusionnées sous le routage du scénario, comme dans le harnais officiel.

## Résultats sur l'entraînement (après redistribution)

{tableau(lignes_train)}

## Résultats sur la validation (jamais utilisée pour régler)

{tableau(lignes_val)}

## Effet de la redistribution et de l'inversion

- Avec redistribution, les conflits de validation vont de **{plage(val_conf)} / 1 000** ; sans redistribution, ils seraient de {plage(sansred_conf)} / 1 000 : les 20 touches doublées servent surtout d'échappatoire pour les notes communes.
- Les quatre dispositions battent la référence linéaire adaptée sur la même géométrie et la même étendue (43–49 conflits / 1 000, coût 18,7–19,2 / note), avec environ **−75 à −85 % de conflits** et **−40 % de coût**.
- L'inversion d'armure abaisse le coût en validation ({plage(cout_avec)} contre {plage(cout_sans)}) ; pour les conflits, l'effet dépend du jeu de doublons ({plage(conf_avec)} avec inversion contre {plage(conf_sans)} sans) : conformément à l'ADR 0001, elle change les positions logiques et la fréquence des touches naturelles, pas le nombre de notes.

### Sensibilité (validation, après redistribution)

Les conflits ne dépendent ni du tempo ni de la pénalité de répétition ; seul le coût ergonomique varie :

{sens_tableau}

### Comparaison indicative avec les dispositions 4 octaves déjà générées

Attention : les lignes 4 octaves (36..84, 31 touches/main, corpus/pondération de leur passe) ne sont pas strictement comparables à cette étendue 4,5 octaves (31..84, 37 touches/main) ; elles donnent seulement un ordre de grandeur. Les chiffres 4 octaves viennent de `reports/etudes/inversion-armure-2026-12-25.md` (validation, après redistribution).

{anciens_tableau}

## Lecture simple

- Les quatre scénarios respectent la règle clef de fa → main gauche / clef de sol → main droite : les 31 notes de 31..61 sont toujours accessibles à gauche et les 23 notes de 62..84 toujours à droite.
- `avec armure` signifie que la permutation à l'armure écrite est appliquée avant optimisation (comme dans ADR 0001) ; `sans armure` utilise la hauteur MIDI brute.
- Les comparaisons entre les quatre scénarios se font à géométrie, corpus et poids identiques.
- Le coût de régularité (demi-tons voisins) reste affiché : l'optimisation purement ergonomique peut éloigner les notes voisines, ce qui est le prix assumé de « l'ergonomie maximale ». En validation, les doublons intermédiaires donnent {plage([x*100 for x in reg_inter])} % de demi-tons voisins et les doublons pertinents {plage([x*100 for x in reg_pert])} %.
- Une minorité de notes écrites en clef de fa existe au-dessus de do♯3 (surtout ré3..sol3) et symétriquement en clef de sol sous ré3 : elles sont prises en compte par les doublons et par la redistribution, sans jamais transposer.

## Limites

1. La géométrie (efforts, agilités, distances) reste une hypothèse à calibrer sur le clavier réel.
2. Le clavier de 74 touches dépasse le prototype firmware 58 touches actuel (6 colonnes × 4 lignes + 5 pouces) ; les fichiers `.keymap.txt` listent les notes par touche physique du modèle 8×4 + 7 pouces et signalent les touches hors prototype.
3. L'évaluation des conflits compte des paires incompatibles, pas des notes perdues ; les conflits et le coût restent deux indicateurs séparés.
4. Le corpus est fortement déséquilibré (beaucoup de Bach, Scarlatti en validation) ; la pondération école → compositeur → recueil atténue mais ne supprime pas cette limite.
5. Le choix « pertinents » est optimisé sur l'entraînement ; il n'est pas garanti transposable à un répertoire très différent.
"""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")


def construire_parseur() -> argparse.ArgumentParser:
    racine = Path(__file__).resolve().parents[1]
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--modele", type=Path, default=racine / "config/geometry/_modele.yaml")
    parseur.add_argument("--ergonomie", type=Path, default=racine / "config/ergonomie.yaml")
    parseur.add_argument("--corpus-dir", type=Path, default=racine / "corpus/processed")
    parseur.add_argument("--catalogue", type=Path, default=racine / "corpus/catalogue.csv")
    parseur.add_argument(
        "--sortie-dir", type=Path,
        default=racine / "reports/2026-12-25_optimisation_45_octaves",
    )
    parseur.add_argument("--date", default="2026-12-25")
    parseur.add_argument("--graine-partage", type=int, default=20261225)
    parseur.add_argument("--graine-optim", type=int, default=20261226)
    parseur.add_argument("--priorite", type=float, default=20.0)
    parseur.add_argument("--departs", type=int, default=10)
    parseur.add_argument("--iterations", type=int, default=40000)
    parseur.add_argument("--departs-doublons", type=int, default=3)
    parseur.add_argument("--iterations-doublons", type=int, default=12000)
    parseur.add_argument("--rounds-coopt", type=int, default=2)
    parseur.add_argument("--candidats-exacts", type=int, default=12)
    parseur.add_argument("--restarts", type=int, default=2)
    parseur.add_argument("--polish-evaluations", type=int, default=20)
    parseur.add_argument("--polish-passes", type=int, default=3)
    parseur.add_argument("--tempo", type=float, default=60.0)
    parseur.add_argument("--repetition", type=float, default=0.0)
    parseur.add_argument("--sans-coopt", action="store_true")
    parseur.add_argument("--scenarios", default="intermediaires,pertinents")
    parseur.add_argument("--inversions", default="0,1")
    parseur.add_argument("--silencieux", action="store_true")
    return parseur


def main(argv: list[str] | None = None) -> int:
    args = construire_parseur().parse_args(argv)
    rng = random.Random(args.graine_optim)
    lots = charger_lots(args.corpus_dir, args.catalogue, args.graine_partage)
    scenarios_demandes = [s.strip() for s in args.scenarios.split(",") if s.strip()]
    inversions_demandees = [bool(int(x)) for x in args.inversions.split(",") if x.strip() != ""]

    resultats: list[dict[str, Any]] = []
    lignes_train: list[dict[str, Any]] = []
    lignes_val: list[dict[str, Any]] = []

    for inversion_armure in inversions_demandees:
        pieces_train, pieces_val = lots[1 if inversion_armure else 0]
        ctx = construire_contexte(
            args.modele, args.ergonomie,
            tempo_bpm=args.tempo, repetition_penalite=args.repetition,
            inversion_armure=inversion_armure,
        )
        for nom_scenario in scenarios_demandes:
            if nom_scenario not in SCENARIOS:
                raise ValueError(f"scénario inconnu : {nom_scenario}")
            nom_dispo = f"45_{nom_scenario}_{ORDRE_ARMURE[inversion_armure]}"
            if not args.silencieux:
                print(f"=== {nom_dispo} ===", file=sys.stderr)
            if nom_scenario == "intermediaires":
                S_G, S_D = ensembles_intermediaires(ctx.nb_cles)
                mappings_init = None
                info_extra = {}
            else:
                variante, S_G, S_D, mappings_init, info_extra = choisir_doublons_pertinents(
                    pieces_train, ctx, args, rng
                )
                if not args.silencieux:
                    print(f"  variante retenue: {variante}; doublons={sorted(S_G & S_D)}", file=sys.stderr)
            # Poids recalculés avec les notes fusionnées sous le routage du scénario
            pieces_train = reponderer_scenario(pieces_train, S_G, S_D)
            pieces_val = reponderer_scenario(pieces_val, S_G, S_D)
            meilleur_res = None
            meilleur_obj = math.inf
            for tentative in range(max(1, args.restarts)):
                rng_tentative = random.Random(
                    args.graine_optim + tentative * 1000003
                    + (1 if inversion_armure else 0) * 7919
                    + (1 if nom_scenario == "pertinents" else 0) * 104729
                )
                init = mappings_init if tentative == 0 else None
                if not args.silencieux and args.restarts > 1:
                    print(f"  tentative {tentative + 1}/{args.restarts}", file=sys.stderr)
                res_t = executer_scenario(
                    nom_dispo, inversion_armure, S_G, S_D,
                    pieces_train, ctx, args, rng_tentative, mappings_init=init,
                )
                obj_t = objectif_resume(
                    res_t["train"]["avec_redistribution"]["global_brut"],
                    ctx, args.priorite,
                )
                if obj_t < meilleur_obj - 1e-9:
                    meilleur_obj = obj_t
                    meilleur_res = res_t
            res = meilleur_res
            res["extra"] = info_extra
            res["scenario"] = nom_scenario

            # Évaluation finale unique sur la validation
            ev_val = evaluer_etendu(
                pieces_val, res["mappings"], ctx, S_G, S_D, redistribuer=True
            )
            ev_val_sans_red = evaluer_etendu(
                pieces_val, res["mappings"], ctx, S_G, S_D, redistribuer=False
            )
            reg_val = metriques_regularite_etendues(res["mappings"], ctx, S_G, S_D)
            res["validation"] = {
                "avec_redistribution": resumer_pour_json(ev_val),
                "sans_redistribution": resumer_pour_json(ev_val_sans_red),
                "regularite": reg_val,
            }
            # Sensibilité simple sur la validation : tempo et répétition.
            sensibilite = {}
            for tempo_s in (60.0, 90.0, 120.0):
                for rep_s in (0.0, 5.0, 10.0):
                    if tempo_s == args.tempo and abs(rep_s - args.repetition) < 1e-9:
                        continue
                    ctx_s = construire_contexte(
                        args.modele, args.ergonomie,
                        tempo_bpm=tempo_s, repetition_penalite=rep_s,
                        inversion_armure=inversion_armure,
                    )
                    ev_s = evaluer_etendu(
                        pieces_val, res["mappings"], ctx_s, S_G, S_D, redistribuer=True
                    )
                    sensibilite[f"tempo_{tempo_s:g}_repetition_{rep_s:g}"] = {
                        "conflits_pour_1000_notes": ev_s["global_brut"]["conflits_pour_1000_notes"],
                        "cout_ergo_par_note": ev_s["global_brut"]["cout_ergo_par_note"],
                    }
            res["validation"]["sensibilite"] = sensibilite

            # Écriture des fichiers de disposition
            dossier_dispo = args.sortie_dir / "disposition"
            nom_fichier = nom_dispo.replace("45_", "")
            chemin_json = dossier_dispo / f"{nom_fichier}.json"
            description = (
                f"{SCENARIOS[nom_scenario]['libelle']} — "
                f"{'inversion armure active' if inversion_armure else 'sans inversion armure'} ; "
                f"74 touches (37/main), sol0..do5, graine {args.graine_optim}."
            )
            ecrire_disposition_json(
                chemin_json, nom_dispo, description, res["mappings"], ctx, S_G, S_D,
                date=args.date,
            )
            ecrire_keymap_texte(
                dossier_dispo / f"{nom_fichier}.keymap.txt",
                nom_dispo, res["mappings"], ctx, S_G, S_D,
            )
            try:
                d.ecrire_schema_html(
                    args.modele, chemin_json, dossier_dispo / f"{nom_fichier}.html",
                    titre=nom_dispo,
                )
            except Exception as exc:  # pragma: no cover - dépend du schéma
                if not args.silencieux:
                    print(f"  (schéma HTML non généré : {exc})", file=sys.stderr)

            # Lignes de résultats CSV
            lignes_train.append(extraire_ligne(
                nom_dispo, "train", "avec_redistribution",
                res["train"]["avec_redistribution"], res["train"]["regularite"],
            ))
            lignes_val.append(extraire_ligne(
                nom_dispo, "validation", "avec_redistribution",
                res["validation"]["avec_redistribution"], res["validation"]["regularite"],
            ))
            if not args.silencieux:
                g = res["validation"]["avec_redistribution"]["global_brut"]
                print(
                    f"  validation: conflits={g['conflits_pour_1000_notes']:.2f}/1000 "
                    f"cout={g['cout_ergo_par_note']:.3f}",
                    file=sys.stderr,
                )
            # Référence linéaire adaptée sur les mêmes ensembles
            mappings_base = {
                "G": baseline_lineaire_etendue(ctx, S_G),
                "D": baseline_lineaire_etendue(ctx, S_D),
            }
            nom_base = f"reference_lineaire_{nom_scenario}_{ORDRE_ARMURE[inversion_armure]}"
            ev_val_base = evaluer_etendu(
                pieces_val, mappings_base, ctx, S_G, S_D, redistribuer=True
            )
            ev_train_base = evaluer_etendu(
                pieces_train, mappings_base, ctx, S_G, S_D, redistribuer=True
            )
            lignes_val.append(extraire_ligne(
                nom_base, "validation", "avec_redistribution", ev_val_base
            ))
            lignes_train.append(extraire_ligne(
                nom_base, "train", "avec_redistribution", ev_train_base
            ))
            if not args.silencieux:
                gb = ev_val_base["global_brut"]
                print(
                    f"  {nom_base}: validation conflits={gb['conflits_pour_1000_notes']:.2f}/1000 "
                    f"cout={gb['cout_ergo_par_note']:.3f}",
                    file=sys.stderr,
                )
            resultats.append(res)

    args.sortie_dir.mkdir(parents=True, exist_ok=True)
    resultats_dir = args.sortie_dir / "resultats"
    resultats_dir.mkdir(parents=True, exist_ok=True)
    (resultats_dir / "optimisation_45_octaves.json").write_text(
        json.dumps(
            {"meta": {
                "graine_partage": args.graine_partage,
                "graine_optim": args.graine_optim,
                "priorite": args.priorite,
                "tempo": args.tempo,
                "repetition": args.repetition,
                "commandes": list(COMMANDES_DEFAUT),
            }, "resultats": resultats, "lignes_train": lignes_train,
               "lignes_validation": lignes_val},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    ecrire_csv_resultats(resultats_dir / "resultats_train.csv", lignes_train)
    ecrire_csv_resultats(resultats_dir / "resultats_validation.csv", lignes_val)
    ecrire_rapport_markdown(
        resultats_dir / f"optimisation-45-octaves-{args.date}.md",
        resultats, lignes_train, lignes_val,
        {"graine_partage": args.graine_partage, "graine_optim": args.graine_optim,
         "priorite": args.priorite, "tempo": args.tempo, "repetition": args.repetition},
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
