#!/usr/bin/env python3
"""Analyse du corpus et évaluation / optimisation de dispositions de notes.

Le script lit la géométrie (`config/geometry/*.yaml`), les règles
(`config/ergonomie.yaml`) et les partitions converties (`corpus/processed/`).
Il ne modifie ni les originaux ni les fichiers de configuration.

Voir les exemples dans les sous-commandes (`baselines`, `optimiser`, `evaluer`,
`poc`).
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import random
import re
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError as exc:  # pragma: no cover - dépend de l'environnement
    raise SystemExit("PyYAML est nécessaire pour lire config/ (voir requirements.txt).") from exc

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geometrie import (  # noqa: E402
    agilite_doigt,
    charger_yaml,
    doigt_touche,
    effort_touche,
    paires_un_doigt,
    positions,
    touche_repos_doigt,
)
from regles_lilycore import (  # noqa: E402
    charger_geometrie_pont,
    generer_regles_lilycore,
)

MIDI_MIN = 36
MIDI_MAX = 84
NB_NOTES_4_OCTAVES = MIDI_MAX - MIDI_MIN + 1
SEUIL_VOISIN_PAS = 1.50  # deux touches sont « voisines » à au plus 1,5 pas

NOTES_FR = ["do", "do♯", "ré", "ré♯", "mi", "fa", "fa♯", "sol", "sol♯", "la", "la♯", "si"]

# Ordre conventionnel des altérations à l'armure (cercles des quintes).
ORDRE_DIESES_ARMURE = "FCGDAEB"
ORDRE_BEMOLS_ARMURE = "BEADGCF"
_ORTHOGRAPHIE_SCIENTIFIQUE = re.compile(r"^([A-G])([#b]*)(-?\d+)$")


def nom_francais_note(midi: int) -> str:
    """Nom français : do central = do3 = MIDI 60."""
    return f"{NOTES_FR[midi % 12]}{midi // 12 - 2}"


def analyser_orthographe(orthographe: str) -> tuple[str, str, int, int]:
    """Décompose une orthographe scientifique (ex. Bb4, F#3, Bbb4).

    Renvoie (lettre, altération, octave, midi). Vérifie que l'orthographe et le
    MIDI sont cohérents ; le MIDI n'est pas réutilisé pour distinguer ré♯ de mi♭.
    """
    texte = str(orthographe).strip()
    m = _ORTHOGRAPHIE_SCIENTIFIQUE.fullmatch(texte)
    if not m:
        raise ValueError(f"orthographe de note non reconnue : {orthographe!r}")
    lettre, alteration, octave_s = m.groups()
    octave = int(octave_s)
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[lettre]
    midi = 12 * (octave + 1) + base + alteration.count("#") - alteration.count("b")
    return lettre, alteration, octave, midi


def alterations_armure(armure: int) -> dict[str, str]:
    """Lettres altérées par l'armure écrite et leur altération ('#' ou 'b').

    L'armure est le nombre d'altérations à la clef : positif pour les dièses,
    négatif pour les bémols. Au-delà de 7, la règle n'est pas définie et une
    erreur explicite est levée plutôt que d'inventer un comportement.
    """
    if armure > 7 or armure < -7:
        raise ValueError(f"armure hors de la plage -7..7 : {armure}")
    if armure > 0:
        return {lettre: "#" for lettre in ORDRE_DIESES_ARMURE[:armure]}
    if armure < 0:
        return {lettre: "b" for lettre in ORDRE_BEMOLS_ARMURE[:-armure]}
    return {}


def position_logique(
    midi: int,
    orthographe: str,
    armure: int,
    inversion_armure: bool = True,
) -> int:
    """Position (emplacement de touche) occupée par une note après inversion.

    Règle d'inversion à l'armure écrite : pour chaque lettre altérée par
    l'armure, la note altérée (ex. si♭ en ré mineur) prend la position de sa
    naturelle (si♮), et la naturelle prend l'emplacement de l'altérée. Les
    autres altérations (accidents locaux, doubles altérations) gardent leur
    emplacement chromatique. Sans inversion, la position est le MIDI de la note.

    La position est exprimée dans la même échelle MIDI que le mapping des
    dispositions (une valeur par demi-ton / emplacement physique).
    """
    if not inversion_armure:
        return midi
    lettre, alteration, _octave, midi_ortho = analyser_orthographe(orthographe)
    if midi_ortho != midi:
        raise ValueError(
            f"orthographe {orthographe!r} (MIDI {midi_ortho}) incohérente avec "
            f"le MIDI {midi}"
        )
    alteration_attendue = alterations_armure(armure).get(lettre)
    if alteration_attendue is None:
        return midi
    if alteration == alteration_attendue:
        # La note altérée occupe la position diatonique de sa naturelle.
        return midi + (1 if alteration_attendue == "b" else -1)
    if alteration == "":
        # La naturelle bascule sur l'emplacement de l'altérée.
        return midi + (-1 if alteration_attendue == "b" else 1)
    # Autre altération de la même lettre : emplacement chromatique inchangé.
    return midi


def _valeur_obligatoire(valeur: Any, chemin: str) -> float:
    if valeur is None:
        raise ValueError(f"{chemin} est null dans la configuration : valeur inconnue")
    return float(valeur)


def lire_colonnes_accessibles(specification: str) -> set[int]:
    """Lit '2-7' ou '2,3,4,5,6,7' et renvoie les numéros de colonnes."""
    colonnes: set[int] = set()
    for morceau in specification.split(","):
        morceau = morceau.strip()
        if not morceau:
            continue
        if "-" in morceau:
            debut_s, fin_s = morceau.split("-", 1)
            debut, fin = int(debut_s), int(fin_s)
            if debut > fin:
                raise ValueError(f"plage de colonnes invalide : {morceau}")
            colonnes.update(range(debut, fin + 1))
        else:
            colonnes.add(int(morceau))
    if not colonnes:
        raise ValueError("aucune colonne accessible précisée")
    return colonnes


class ContexteMain:
    """Paramètres pré-calculés pour évaluer une main sur une géométrie."""

    def __init__(
        self,
        modele: dict[str, Any],
        ergonomie: dict[str, Any],
        colonnes_accessibles: set[int],
        repetition_penalite: float | None = None,
        tempo_bpm: float = 60.0,
        inversion_armure: bool = False,
    ) -> None:
        self.modele = modele
        self.ergonomie = ergonomie
        self.tempo_bpm = float(tempo_bpm)
        if self.tempo_bpm <= 0:
            raise ValueError("tempo_bpm doit être strictement positif")
        self.inversion_armure = bool(inversion_armure)

        touches: dict[str, dict[str, Any]] = {}
        for source in ("touches", "touches_pouce"):
            for touche in modele.get(source) or []:
                touches[str(touche["id"])] = touche

        self.position_mm = positions(modele)
        self.paires_autorisees = {
            tuple(sorted((a, b))) for a, b in paires_un_doigt(modele)
        }

        accessibles: list[str] = []
        reservees: list[str] = []
        for ident in sorted(touches):
            touche = touches[ident]
            if "colonne" in touche and "ligne" in touche:
                if int(touche["colonne"]) in colonnes_accessibles:
                    accessibles.append(ident)
                else:
                    reservees.append(ident)
            else:
                # Les touches de pouce n'ont pas de colonne : elles sont accessibles.
                accessibles.append(ident)

        self.cles = accessibles
        self.cles_reservees = reservees
        self.colonnes_accessibles = set(colonnes_accessibles)
        self.index_cle = {ident: i for i, ident in enumerate(self.cles)}
        self.doigts = [doigt_touche(modele, ident) for ident in self.cles]
        self.efforts = [effort_touche(modele, ident) for ident in self.cles]
        self.agilites = {
            doigt: agilite_doigt(modele, doigt)
            for doigt in sorted(set(self.doigts))
        }
        self.repos = {
            doigt: self.index_cle[touche_repos_doigt(modele, doigt)]
            for doigt in self.agilites
        }
        self.doigt_par_index = dict(enumerate(self.doigts))

        pas = _valeur_obligatoire(modele.get("pas_mm"), "geometrie.pas_mm")
        if pas <= 0:
            raise ValueError("geometrie.pas_mm doit être strictement positif")
        self.pas_mm = pas
        n = len(self.cles)
        self.distance_pas: list[list[float]] = [[0.0] * n for _ in range(n)]
        for i, a in enumerate(self.cles):
            xa, ya = self.position_mm[a]
            for j, b in enumerate(self.cles):
                xb, yb = self.position_mm[b]
                self.distance_pas[i][j] = math.hypot(xb - xa, yb - ya) / pas

        self.paires_indices: set[tuple[int, int]] = set()
        for a, b in self.paires_autorisees:
            if a in self.index_cle and b in self.index_cle:
                self.paires_indices.add(tuple(sorted((self.index_cle[a], self.index_cle[b]))))

        deplacement = ergonomie.get("deplacement")
        if not isinstance(deplacement, dict):
            raise ValueError("ergonomie.deplacement est absent")
        self.poids_effort = _valeur_obligatoire(
            deplacement.get("poids_effort"), "ergonomie.deplacement.poids_effort"
        )
        self.poids_deplacement = _valeur_obligatoire(
            deplacement.get("poids_deplacement"), "ergonomie.deplacement.poids_deplacement"
        )
        self.exposant = _valeur_obligatoire(
            deplacement.get("exposant"), "ergonomie.deplacement.exposant"
        )
        self.retour_repos_s = _valeur_obligatoire(
            deplacement.get("retour_repos_s"), "ergonomie.deplacement.retour_repos_s"
        )

        enchainements = ergonomie.get("enchainements") or {}
        self.pen_diff = _valeur_obligatoire(
            enchainements.get("meme_doigt_touches_differentes"),
            "ergonomie.enchainements.meme_doigt_touches_differentes",
        )
        self.seuil_rapide_s = _valeur_obligatoire(
            enchainements.get("seuil_rapide_s"), "ergonomie.enchainements.seuil_rapide_s"
        )
        self.multiplicateur_rapide = _valeur_obligatoire(
            enchainements.get("multiplicateur_rapide"),
            "ergonomie.enchainements.multiplicateur_rapide",
        )

        valeur_config = enchainements.get("meme_touche_repetee")
        if repetition_penalite is None:
            if valeur_config is None:
                raise ValueError(
                    "ergonomie.enchainements.meme_touche_repetee est null : "
                    "valeur inconnue. Passer --repetition-penalite explicitement "
                    "pour une analyse de sensibilité annoncée."
                )
            self.repetition_penalite = float(valeur_config)
        else:
            self.repetition_penalite = float(repetition_penalite)

        self.paires_doigts: list[tuple[str, str, float]] = []
        for entree in enchainements.get("paires_doigts") or []:
            doigts = entree.get("doigts") or []
            if len(doigts) != 2:
                raise ValueError("ergonomie.enchainements.paires_doigts : deux doigts attendus")
            penalite = _valeur_obligatoire(
                entree.get("penalite"), "ergonomie.enchainements.paires_doigts[].penalite"
            )
            self.paires_doigts.append((str(doigts[0]), str(doigts[1]), penalite))

        conflits = ergonomie.get("conflits") or {}
        self.poids_conflit_accord = _valeur_obligatoire(
            conflits.get("accord_meme_doigt"), "ergonomie.conflits.accord_meme_doigt"
        )
        self.poids_conflit_tenue = _valeur_obligatoire(
            conflits.get("note_pendant_tenue_meme_doigt"),
            "ergonomie.conflits.note_pendant_tenue_meme_doigt",
        )

        self.seuil_rapide_q = self.seuil_rapide_s * self.tempo_bpm / 60.0
        self.retour_repos_q = self.retour_repos_s * self.tempo_bpm / 60.0

    @property
    def nb_cles(self) -> int:
        return len(self.cles)


def fenetres_etendue(nb_cles_par_main: int) -> tuple[list[int], list[int]]:
    """Fenêtres contiguës gauche/droite couvrant 36..84 avec chevauchement."""
    if 2 * nb_cles_par_main < NB_NOTES_4_OCTAVES:
        raise ValueError(
            f"{nb_cles_par_main} touches accessibles par main ne suffisent pas pour "
            f"{NB_NOTES_4_OCTAVES} notes (il en faut au moins "
            f"{math.ceil(NB_NOTES_4_OCTAVES / 2)})"
        )
    gauche = list(range(MIDI_MIN, MIDI_MIN + nb_cles_par_main))
    droite = list(range(MIDI_MAX - nb_cles_par_main + 1, MIDI_MAX + 1))
    return gauche, droite


def _fusionner_intervalles(
    intervalles: list[tuple[Fraction, Fraction]],
) -> list[tuple[Fraction, Fraction]]:
    """Fusionne les unissons qui se chevauchent pour une même hauteur."""
    if not intervalles:
        return []
    intervalles = sorted(intervalles)
    fusionnes: list[tuple[Fraction, Fraction]] = []
    debut, fin = intervalles[0]
    for d, f in intervalles[1:]:
        if d < fin:  # chevauchement strict ; deux notes accolées restent distinctes
            if f > fin:
                fin = f
        else:
            fusionnes.append((debut, fin))
            debut, fin = d, f
    fusionnes.append((debut, fin))
    return fusionnes


def charger_corpus(
    dossier_processed: str | Path,
    catalogue: str | Path,
    ctx: ContexteMain,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Charge les notes converties et les répartit entre les deux mains.

    Les notes de grâce sont écartées des statistiques de durée et de vitesse.
    Si `ctx.inversion_armure` est vrai, chaque note est placée sur l'emplacement
    logique de sa naturelle ou de son altérée selon l'armure écrite (ADR 0001).
    Les notes dont l'emplacement logique sort de 36..84 sont comptées et
    écartées (jamais transposées).
    """
    dossier = Path(dossier_processed)
    with open(catalogue, newline="", encoding="utf-8") as fichier:
        meta = {ligne["id"]: ligne for ligne in csv.DictReader(fichier)}

    gauche_midis, droite_midis = fenetres_etendue(ctx.nb_cles)
    base_gauche = gauche_midis[0]
    base_droite = droite_midis[0]
    set_gauche, set_droite = set(gauche_midis), set(droite_midis)

    stats = {
        "fichiers": 0,
        "lignes_brutes": 0,
        "notes_de_grace_ecartees": 0,
        "lignes_temps_invalides": 0,
        "notes_hors_4_octaves": 0,
        "notes_deplacees_par_inversion": 0,
        "notes_garde": 0,
        "notes_analysees_apres_fusion": 0,
        "unissons_fusionnes": 0,
        "redistribues_G_vers_D": 0,
        "redistribues_D_vers_G": 0,
        "fichiers_ecartes_rythme_non_mesure": 0,
        "fichiers_ecartes_a_trancher": 0,
        "fichiers_hors_catalogue": 0,
    }
    pieces: list[dict[str, Any]] = []
    for chemin in sorted(dossier.glob("*.csv")):
        piece_id = chemin.stem
        if piece_id not in meta:
            # Fichier converti pas encore inscrit au catalogue : on ne
            # l'analyse pas tant que l'agent corpus ne l'a pas attribué.
            stats["fichiers_hors_catalogue"] += 1
            continue
        info = meta[piece_id]
        if (info.get("statut") or "").strip() == "a_trancher":
            # Pièce non tranchée (identification, OMR, source incomplète) :
            # exclue des statistiques et de la mini-chaîne.
            stats["fichiers_ecartes_a_trancher"] += 1
            continue
        if (info.get("rythme") or "").strip() in ("non_mesure", "libre"):
            # Le rythme écrit est trompeur : exclusion des statistiques de vitesse
            # et de durée (ROADMAP, risque identifié).
            stats["fichiers_ecartes_rythme_non_mesure"] += 1
            continue
        stats["fichiers"] += 1
        intervalles: dict[str, dict[int, list[tuple[Fraction, Fraction]]]] = {
            "G": defaultdict(list),
            "D": defaultdict(list),
        }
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
                if ctx.inversion_armure:
                    try:
                        armure = int((ligne.get("armure") or "0").strip())
                        position = position_logique(
                            midi, ligne.get("orthographe") or "", armure, True
                        )
                    except ValueError as exc:
                        raise ValueError(
                            f"{chemin.name}, mesure {ligne.get('mesure', '?')}: {exc}"
                        ) from exc
                    if position != midi:
                        stats["notes_deplacees_par_inversion"] += 1
                if not MIDI_MIN <= position <= MIDI_MAX:
                    stats["notes_hors_4_octaves"] += 1
                    continue
                source = (ligne.get("main") or "").strip()
                if source == "G":
                    if position in set_gauche:
                        cible = "G"
                    else:
                        cible = "D"
                        stats["redistribues_G_vers_D"] += 1
                elif source == "D":
                    if position in set_droite:
                        cible = "D"
                    else:
                        cible = "G"
                        stats["redistribues_D_vers_G"] += 1
                else:
                    cible = "G" if position in set_gauche else "D"
                stats["notes_garde"] += 1
                intervalles[cible][position].append((debut, debut + duree))

        groupes: dict[str, list[tuple[float, list[tuple[float, int]]]]] = {"G": [], "D": []}
        notes_par_main = {"G": 0, "D": 0}
        for main, base in (("G", base_gauche), ("D", base_droite)):
            evenements: list[tuple[Fraction, Fraction, int]] = []
            for position, liste in intervalles[main].items():
                avant = len(liste)
                fusion = _fusionner_intervalles(liste)
                stats["unissons_fusionnes"] += avant - len(fusion)
                rel = position - base
                for debut, fin in fusion:
                    evenements.append((debut, fin, rel))
            evenements.sort(key=lambda e: (e[0], e[2], e[1]))
            notes_par_main[main] = len(evenements)
            stats["notes_analysees_apres_fusion"] += len(evenements)
            groupe_courant: list[tuple[float, int]] = []
            debut_courant: Fraction | None = None
            for debut, fin, rel in evenements:
                if debut_courant is None or debut != debut_courant:
                    if debut_courant is not None:
                        groupes[main].append((float(debut_courant), sorted(groupe_courant)))
                    debut_courant = debut
                    groupe_courant = []
                groupe_courant.append((float(fin), rel))
            if debut_courant is not None:
                groupes[main].append((float(debut_courant), sorted(groupe_courant)))

        if notes_par_main["G"] + notes_par_main["D"] == 0:
            continue
        pieces.append(
            {
                "id": piece_id,
                "compositeur": info.get("compositeur") or "inconnu",
                "ecole": info.get("ecole") or "inconnu",
                "format": info.get("format") or "inconnu",
                "rythme": info.get("rythme") or "inconnu",
                "groupes": groupes,
                "notes_par_main": notes_par_main,
                "notes": notes_par_main["G"] + notes_par_main["D"],
                "poids_objectif": 0.0,
            }
        )

    attribuer_poids(pieces)
    return pieces, stats


def attribuer_poids(pieces: list[dict[str, Any]]) -> None:
    """Pondération : chaque école pèse pareil, chaque compositeur pareil dans l'école.

    À l'intérieur d'un compositeur, les notes sont regroupées (les grosses pièces
    pèsent donc proportionnellement à leur nombre de notes, sans qu'un compositeur
    ou une école domine).
    """
    ecoles: dict[str, set[str]] = defaultdict(set)
    notes_par_compositeur: dict[str, int] = defaultdict(int)
    for p in pieces:
        ecoles[p["ecole"]].add(p["compositeur"])
        notes_par_compositeur[p["compositeur"]] += p["notes"]
    nb_ecoles = max(len(ecoles), 1)
    for p in pieces:
        ecole = p["ecole"]
        comp = p["compositeur"]
        nb_comp_ecole = max(len(ecoles[ecole]), 1)
        total_comp = max(notes_par_compositeur[comp], 1)
        p["poids_objectif"] = 1.0 / (nb_ecoles * nb_comp_ecole * total_comp)


def _evaluer_groupes(
    groupes: list[tuple[float, list[tuple[float, int]]]],
    mapping: list[int],
    ctx: ContexteMain,
) -> dict[str, Any]:
    """Simule une main : conflits et coût ergonomique détaillé."""
    active: dict[str, list[tuple[float, int]]] = {f: [] for f in ctx.agilites}
    precedents: dict[str, tuple[float, int] | None] = {f: None for f in ctx.agilites}
    resultat = {
        "conflits_accord": 0,
        "conflits_tenue": 0,
        "cout_effort": 0.0,
        "cout_distance": 0.0,
        "cout_enchainement": 0.0,
        "cout_paires_doigts": 0.0,
        "paires_un_doigt": 0,
        "notes": 0,
        "doigts_notes": defaultdict(float),
    }
    doigts_par_index = ctx.doigt_par_index
    effort = ctx.efforts
    agilite = ctx.agilites
    dist = ctx.distance_pas
    paires_idx = ctx.paires_indices
    paires_doigts = ctx.paires_doigts
    poids_eff = ctx.poids_effort
    poids_dep = ctx.poids_deplacement
    exposant = ctx.exposant
    pen_diff = ctx.pen_diff
    rep_pen = ctx.repetition_penalite
    mult_rapide = ctx.multiplicateur_rapide
    seuil_rapide = ctx.seuil_rapide_q
    retour_repos = ctx.retour_repos_q
    repos = ctx.repos

    doigts_precedents: set[str] | None = None
    for debut, notes in groupes:
        mappees = [
            (fin, rel, mapping[rel], doigts_par_index[mapping[rel]])
            for fin, rel in notes
        ]
        resultat["notes"] += len(mappees)
        par_doigt: dict[str, list[tuple[float, int, int]]] = defaultdict(list)
        for fin, _rel, cle, doigt in mappees:
            par_doigt[doigt].append((fin, cle, _rel))

        # Conflits simultanés et tenues en cours.
        for doigt, liste in par_doigt.items():
            if len(liste) > 1:
                for i in range(len(liste)):
                    for j in range(i + 1, len(liste)):
                        fin_i, cle_i, _ = liste[i]
                        fin_j, cle_j, _ = liste[j]
                        autorisee = tuple(sorted((cle_i, cle_j))) in paires_idx
                        if not (autorisee and abs(fin_i - fin_j) < 1e-9):
                            resultat["conflits_accord"] += 1
            actives = [intervalle for intervalle in active[doigt] if intervalle[0] > debut]
            active[doigt] = actives
            resultat["conflits_tenue"] += len(liste) * len(actives)

        # Coût des actions de chaque doigt.
        for doigt, liste in par_doigt.items():
            resultat["doigts_notes"][doigt] += len(liste)
            actions: list[tuple[str, list[int], float]] = []
            if (
                len(liste) == 2
                and abs(liste[0][0] - liste[1][0]) < 1e-9
                and tuple(sorted((liste[0][1], liste[1][1]))) in paires_idx
            ):
                actions.append(("paire", [liste[0][1], liste[1][1]], liste[0][0]))
                resultat["paires_un_doigt"] += 1
            else:
                for fin, cle, _rel in liste:
                    actions.append(("simple", [cle], fin))

            for type_action, cles, fin_action in actions:
                precedent = precedents[doigt]
                if precedent is None:
                    cle_a = repos[doigt]
                    depuis_repos = True
                    ecart = None
                else:
                    fin_prec, cle_prec = precedent
                    ecart = debut - fin_prec
                    if ecart >= retour_repos:
                        cle_a = repos[doigt]
                        depuis_repos = True
                    else:
                        cle_a = cle_prec
                        depuis_repos = False
                rapide = (not depuis_repos) and ecart is not None and ecart < seuil_rapide
                agilite_doigt_valeur = agilite[doigt]

                if type_action == "paire":
                    a, b = cles
                    cout_effort = poids_eff * (effort[a] + effort[b]) / agilite_doigt_valeur
                    resultat["cout_effort"] += cout_effort
                    ancre = min(a, b)
                else:
                    cle_b = cles[0]
                    if cle_a == cle_b:
                        cout_effort = poids_eff * effort[cle_b] / agilite_doigt_valeur
                        resultat["cout_effort"] += cout_effort
                        if not depuis_repos:
                            penalite = rep_pen * (mult_rapide if rapide else 1.0)
                            resultat["cout_enchainement"] += penalite
                    else:
                        cout_effort = (
                            poids_eff * (effort[cle_a] + effort[cle_b]) / agilite_doigt_valeur
                        )
                        cout_distance = (
                            poids_dep * (dist[cle_a][cle_b] ** exposant)
                        ) / agilite_doigt_valeur
                        resultat["cout_effort"] += cout_effort
                        resultat["cout_distance"] += cout_distance
                        penalite = pen_diff * (mult_rapide if rapide else 1.0)
                        resultat["cout_enchainement"] += penalite
                    ancre = cle_b
                precedents[doigt] = (fin_action, ancre)

        # Paires de doigts peu indépendantes : ensemble ou groupes voisins.
        doigts_maintenant = set(par_doigt)
        for a, b, penalite in paires_doigts:
            if a in doigts_maintenant and b in doigts_maintenant:
                resultat["cout_paires_doigts"] += penalite
            if doigts_precedents is not None:
                if (a in doigts_precedents and b in doigts_maintenant) or (
                    b in doigts_precedents and a in doigts_maintenant
                ):
                    resultat["cout_paires_doigts"] += penalite
        doigts_precedents = doigts_maintenant

        for doigt, liste in par_doigt.items():
            for fin, cle, _rel in liste:
                active[doigt].append((fin, cle))

    return resultat


def _ajouter_resultat(accumulateur: dict[str, Any], resultat: dict[str, Any], poids: float) -> None:
    for cle in ("conflits_accord", "conflits_tenue", "paires_un_doigt", "notes"):
        accumulateur[cle] = accumulateur.get(cle, 0) + poids * resultat[cle]
    for cle in (
        "cout_effort",
        "cout_distance",
        "cout_enchainement",
        "cout_paires_doigts",
    ):
        accumulateur[cle] = accumulateur.get(cle, 0.0) + poids * resultat[cle]
    doigts = accumulateur.setdefault("doigts_notes", defaultdict(float))
    for doigt, valeur in resultat["doigts_notes"].items():
        doigts[doigt] += poids * valeur


def evaluer_main_pieces(
    pieces: list[dict[str, Any]],
    main: str,
    mapping: list[int],
    ctx: ContexteMain,
    details: bool = False,
) -> dict[str, Any]:
    """Évalue une main sur une liste de pièces, avec les poids de corpus."""
    accumulateur: dict[str, Any] = {
        "conflits_accord": 0.0,
        "conflits_tenue": 0.0,
        "paires_un_doigt": 0,
        "notes": 0.0,
        "cout_effort": 0.0,
        "cout_distance": 0.0,
        "cout_enchainement": 0.0,
        "cout_paires_doigts": 0.0,
        "doigts_notes": defaultdict(float),
    }
    par_piece = {}
    for piece in pieces:
        groupes = piece["groupes"][main]
        if not groupes:
            continue
        res = _evaluer_groupes(groupes, mapping, ctx)
        _ajouter_resultat(accumulateur, res, piece["poids_objectif"])
        if details:
            par_piece[piece["id"]] = res
    if details:
        accumulateur["par_piece"] = par_piece
    return accumulateur


def score_combine(resultat: dict[str, Any], ctx: ContexteMain) -> float:
    """Objectif d'optimisation : conflits pondérés + coût ergonomique."""
    couts = (
        resultat["cout_effort"]
        + resultat["cout_distance"]
        + resultat["cout_enchainement"]
        + resultat["cout_paires_doigts"]
    )
    conflits = (
        ctx.poids_conflit_accord * resultat["conflits_accord"]
        + ctx.poids_conflit_tenue * resultat["conflits_tenue"]
    )
    return couts + conflits


def evaluer_disposition(
    pieces: list[dict[str, Any]],
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
) -> dict[str, Any]:
    """Évalue une disposition complète et agrège par compositeur et école."""
    par_piece: list[dict[str, Any]] = []
    for piece in pieces:
        res_g = _evaluer_groupes(piece["groupes"]["G"], mappings["G"], ctx)
        res_d = _evaluer_groupes(piece["groupes"]["D"], mappings["D"], ctx)
        combine = {
            "conflits_accord": res_g["conflits_accord"] + res_d["conflits_accord"],
            "conflits_tenue": res_g["conflits_tenue"] + res_d["conflits_tenue"],
            "paires_un_doigt": res_g["paires_un_doigt"] + res_d["paires_un_doigt"],
            "notes": res_g["notes"] + res_d["notes"],
            "cout_effort": res_g["cout_effort"] + res_d["cout_effort"],
            "cout_distance": res_g["cout_distance"] + res_d["cout_distance"],
            "cout_enchainement": res_g["cout_enchainement"] + res_d["cout_enchainement"],
            "cout_paires_doigts": res_g["cout_paires_doigts"] + res_d["cout_paires_doigts"],
            "doigts_notes": defaultdict(float),
        }
        for source in (res_g, res_d):
            for doigt, valeur in source["doigts_notes"].items():
                combine["doigts_notes"][doigt] += valeur
        par_piece.append({"piece": piece, "resultat": combine})

    def resume(resultat: dict[str, Any]) -> dict[str, Any]:
        notes = resultat["notes"]
        couts = (
            resultat["cout_effort"]
            + resultat["cout_distance"]
            + resultat["cout_enchainement"]
            + resultat["cout_paires_doigts"]
        )
        return {
            "notes": notes,
            "conflits_accord": resultat["conflits_accord"],
            "conflits_tenue": resultat["conflits_tenue"],
            "conflits_total": resultat["conflits_accord"] + resultat["conflits_tenue"],
            "conflits_pour_1000_notes": (
                1000.0 * (resultat["conflits_accord"] + resultat["conflits_tenue"]) / notes
                if notes
                else 0.0
            ),
            "conflits_accord_pour_1000_notes": (
                1000.0 * resultat["conflits_accord"] / notes if notes else 0.0
            ),
            "conflits_tenue_pour_1000_notes": (
                1000.0 * resultat["conflits_tenue"] / notes if notes else 0.0
            ),
            "cout_ergo_total": couts,
            "cout_ergo_par_note": couts / notes if notes else 0.0,
            "cout_effort_par_note": resultat["cout_effort"] / notes if notes else 0.0,
            "cout_distance_par_note": resultat["cout_distance"] / notes if notes else 0.0,
            "cout_enchainement_par_note": (
                resultat["cout_enchainement"] / notes if notes else 0.0
            ),
            "cout_paires_doigts_par_note": (
                resultat["cout_paires_doigts"] / notes if notes else 0.0
            ),
            "paires_un_doigt": resultat["paires_un_doigt"],
            "score_combine_par_note": (
                score_combine(resultat, ctx) / notes if notes else 0.0
            ),
            "doigts_notes": dict(resultat["doigts_notes"]),
        }

    brut: dict[str, Any] = {
        "conflits_accord": 0.0,
        "conflits_tenue": 0.0,
        "paires_un_doigt": 0,
        "notes": 0.0,
        "cout_effort": 0.0,
        "cout_distance": 0.0,
        "cout_enchainement": 0.0,
        "cout_paires_doigts": 0.0,
        "doigts_notes": defaultdict(float),
    }
    par_compositeur_brut: dict[str, dict[str, Any]] = {}
    ecole_compositeur: dict[str, str] = {}
    for entree in par_piece:
        piece = entree["piece"]
        res = entree["resultat"]
        _ajouter_resultat(brut, res, 1.0)
        acc = par_compositeur_brut.setdefault(
            piece["compositeur"],
            {
                "conflits_accord": 0.0,
                "conflits_tenue": 0.0,
                "paires_un_doigt": 0,
                "notes": 0.0,
                "cout_effort": 0.0,
                "cout_distance": 0.0,
                "cout_enchainement": 0.0,
                "cout_paires_doigts": 0.0,
                "doigts_notes": defaultdict(float),
                "pieces": 0,
            },
        )
        _ajouter_resultat(acc, res, 1.0)
        acc["pieces"] += 1
        ecole_compositeur[piece["compositeur"]] = piece["ecole"]

    par_compositeur = {
        comp: {
            **resume(res),
            "ecole": ecole_compositeur[comp],
            "pieces": res["pieces"],
        }
        for comp, res in par_compositeur_brut.items()
    }

    par_ecole: dict[str, dict[str, Any]] = {}
    ecoles_compositeurs: dict[str, list[str]] = defaultdict(list)
    for comp, res in par_compositeur.items():
        ecoles_compositeurs[res["ecole"]].append(comp)
    cles_resume = (
        "conflits_pour_1000_notes",
        "conflits_accord_pour_1000_notes",
        "conflits_tenue_pour_1000_notes",
        "cout_ergo_par_note",
        "cout_effort_par_note",
        "cout_distance_par_note",
        "cout_enchainement_par_note",
        "cout_paires_doigts_par_note",
        "score_combine_par_note",
    )
    for ecole, comps in sorted(ecoles_compositeurs.items()):
        comps = sorted(comps)
        agregats = {
            cle: sum(par_compositeur[c][cle] for c in comps) / len(comps)
            for cle in cles_resume
        }
        agregats["compositeurs"] = comps
        agregats["pieces"] = sum(par_compositeur[c]["pieces"] for c in comps)
        agregats["notes"] = sum(par_compositeur[c]["notes"] for c in comps)
        par_ecole[ecole] = agregats

    ecoles = sorted(par_ecole)
    global_pondere = {}
    if ecoles:
        for cle in cles_resume:
            global_pondere[cle] = sum(par_ecole[e][cle] for e in ecoles) / len(ecoles)

    return {
        "brut": resume(brut),
        "global_pondere": global_pondere,
        "par_compositeur": par_compositeur,
        "par_ecole": par_ecole,
    }


def metriques_regularite(
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
    usage_doigts: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Régularité spatiale et équilibre d'utilisation des doigts.

    Deux touches sont dites voisines si leur distance est au plus
    `SEUIL_VOISIN_PAS` (1,5 pas). `part_demi_ton_voisin` mesure la part des
    intervalles d'un demi-ton (p → p+1) dont les deux touches sont voisines ;
    `part_ton_voisin` fait de même pour les intervalles d'un ton entier (p → p+2).
    """
    resultats_par_main: dict[str, dict[str, float]] = {}
    for main, mapping in mappings.items():
        cle_par_pitch = list(mapping)
        vecteurs_demi: list[tuple[float, float]] = []
        vecteurs_ton: list[tuple[float, float]] = []
        distances_demi: list[float] = []
        distances_ton: list[float] = []
        for p in range(len(mapping) - 1):
            a, b = cle_par_pitch[p], cle_par_pitch[p + 1]
            dx = (ctx.position_mm[ctx.cles[b]][0] - ctx.position_mm[ctx.cles[a]][0]) / ctx.pas_mm
            dy = (ctx.position_mm[ctx.cles[b]][1] - ctx.position_mm[ctx.cles[a]][1]) / ctx.pas_mm
            if main == "G":
                dx = -dx
            vecteurs_demi.append((round(dx, 1), round(dy, 1)))
            distances_demi.append(math.hypot(dx, dy))
            if p + 2 < len(mapping):
                c = cle_par_pitch[p + 2]
                dx2 = (
                    ctx.position_mm[ctx.cles[c]][0] - ctx.position_mm[ctx.cles[a]][0]
                ) / ctx.pas_mm
                dy2 = (
                    ctx.position_mm[ctx.cles[c]][1] - ctx.position_mm[ctx.cles[a]][1]
                ) / ctx.pas_mm
                if main == "G":
                    dx2 = -dx2
                vecteurs_ton.append((round(dx2, 1), round(dy2, 1)))
                distances_ton.append(math.hypot(dx2, dy2))

        def part_dominant(vecteurs: list[tuple[float, float]]) -> float:
            if not vecteurs:
                return 0.0
            compte = defaultdict(int)
            for v in vecteurs:
                compte[v] += 1
            return max(compte.values()) / len(vecteurs)

        resultats_par_main[main] = {
            "part_vecteur_dominant_demi_ton": part_dominant(vecteurs_demi),
            "part_vecteur_dominant_ton": part_dominant(vecteurs_ton),
            "distance_moyenne_demi_ton_pas": (
                sum(distances_demi) / len(distances_demi) if distances_demi else 0.0
            ),
            "distance_moyenne_ton_pas": (
                sum(distances_ton) / len(distances_ton) if distances_ton else 0.0
            ),
            "part_demi_ton_voisin": (
                sum(1 for d in distances_demi if d <= SEUIL_VOISIN_PAS)
                / len(distances_demi)
                if distances_demi
                else 0.0
            ),
            "part_ton_voisin": (
                sum(1 for d in distances_ton if d <= SEUIL_VOISIN_PAS)
                / len(distances_ton)
                if distances_ton
                else 0.0
            ),
        }
    moyenne = {
        cle: sum(r[cle] for r in resultats_par_main.values()) / max(len(resultats_par_main), 1)
        for cle in next(iter(resultats_par_main.values()), {})
    }
    equilibre: dict[str, Any] = {}
    if usage_doigts:
        total = sum(usage_doigts.values())
        if total > 0:
            parts = {d: v / total for d, v in usage_doigts.items()}
            moyenne_part = 1.0 / len(parts)
            ecart_type = math.sqrt(
                sum((v - moyenne_part) ** 2 for v in parts.values()) / len(parts)
            )
            equilibre = {
                "parts_par_doigt": parts,
                "part_max": max(parts.values()),
                "coefficient_variation": ecart_type / moyenne_part,
            }
    return {"par_main": resultats_par_main, "moyenne": moyenne, "equilibre_doigts": equilibre}


# ---------------------------------------------------------------------------
# Baselines et dispositions
# ---------------------------------------------------------------------------


def _ordre_physique(ctx: ContexteMain) -> list[int]:
    """Touches lues par rangée logique : pouces, puis lignes -1, 0, 1, 2.

    À l'intérieur d'une rangée, les touches sont lues de gauche à droite (x
    croissant). Les pouces sont regroupés en une seule rangée, même si leurs
    ordonnées diffèrent légèrement dans le modèle.
    """
    grille, pouces = _grille_et_pouces(ctx)
    ordre = list(pouces)
    lignes = sorted({l for _, l in grille})
    colonnes = sorted({c for c, _ in grille})
    for ligne in lignes:
        for colonne in colonnes:
            cle = grille.get((colonne, ligne))
            if cle is not None:
                ordre.append(cle)
    return ordre


def _grille_et_pouces(
    ctx: ContexteMain,
) -> tuple[dict[tuple[int, int], int], list[int]]:
    grid: dict[tuple[int, int], int] = {}
    pouces: list[int] = []
    touches_par_id = {
        str(t["id"]): t for t in (ctx.modele.get("touches") or [])
    }
    for i, ident in enumerate(ctx.cles):
        touche = touches_par_id.get(ident)
        if touche is not None and "colonne" in touche and "ligne" in touche:
            grid[(int(touche["colonne"]), int(touche["ligne"]))] = i
        else:
            pouces.append(i)
    pouces.sort(key=lambda i: (ctx.position_mm[ctx.cles[i]][0], ctx.position_mm[ctx.cles[i]][1]))
    return grid, pouces


def baseline_lineaire(ctx: ContexteMain) -> dict[str, list[int]]:
    """Adaptation du clavier standard : ordre chromatique sur les touches.

    Les touches sont lues par rangées physiques, du pouce vers le haut, et de
    gauche à droite à l'intérieur de chaque rangée. C'est une adaptation
    linéaire du clavier standard à la grille, pas une copie du piano.
    """
    mapping = _ordre_physique(ctx)
    return {"G": list(mapping), "D": list(mapping)}


def _mapping_janko(ctx: ContexteMain) -> list[int]:
    """Janko adapté : rangées de tons entiers alternées, octave par 2 rangées.

    Grille accessible : 6 colonnes x 4 rangées = 24 touches, puis les 7 pouces
    reçoivent les 7 demi-tons restants.
    """
    grille, pouces = _grille_et_pouces(ctx)
    colonnes = sorted({c for c, _ in grille})
    lignes = sorted({l for _, l in grille})
    if len(colonnes) != 6 or len(lignes) != 4 or len(pouces) != 7:
        return list(_ordre_physique(ctx))
    col_min = min(colonnes)
    mapping = [-1] * ctx.nb_cles
    for r_index, ligne in enumerate(lignes):
        for colonne in colonnes:
            cle = grille[(colonne, ligne)]
            if r_index < 2:
                pitch = 2 * (colonne - col_min) + r_index
            else:
                pitch = 12 + 2 * (colonne - col_min) + (r_index - 2)
            mapping[pitch] = cle
    for j, cle in enumerate(pouces):
        mapping[24 + j] = cle
    if any(v < 0 for v in mapping):
        raise ValueError("Janko adapté : mapping incomplet")
    return mapping


def _mapping_wicki_hayden(ctx: ContexteMain) -> list[int]:
    """Wicki-Hayden adapté : +2 demi-tons horizontalement, +7 à la rangée.

    Les pouces (et une touche de grille hors fenêtre) complètent les hauteurs
    manquantes. C'est une adaptation à la grille rectangulaire, pas le clavier
    hexagonal d'origine.
    """
    grille, pouces = _grille_et_pouces(ctx)
    colonnes = sorted({c for c, _ in grille})
    lignes = sorted({l for _, l in grille})
    if len(colonnes) != 6 or len(lignes) != 4 or len(pouces) != 7:
        return list(_ordre_physique(ctx))
    col_min = min(colonnes)
    mapping = [-1] * ctx.nb_cles
    utilises: set[int] = set()
    cle_hors = None
    for r_index, ligne in enumerate(lignes):
        for colonne in colonnes:
            cle = grille[(colonne, ligne)]
            cible = 2 * (colonne - col_min) + 7 * r_index
            if 0 <= cible < ctx.nb_cles:
                mapping[cible] = cle
                utilises.add(cible)
            else:
                cle_hors = cle
    manquants = [p for p in range(ctx.nb_cles) if p not in utilises]
    if cle_hors is not None and manquants:
        mapping[manquants[-1]] = cle_hors
        manquants = manquants[:-1]
    for cle, pitch in zip(pouces, manquants):
        mapping[pitch] = cle
    if any(v < 0 for v in mapping):
        raise ValueError("Wicki-Hayden adapté : mapping incomplet")
    return mapping


def generer_baselines(ctx: ContexteMain) -> dict[str, dict[str, list[int]]]:
    lin = baseline_lineaire(ctx)
    janko = _mapping_janko(ctx)
    wicki = _mapping_wicki_hayden(ctx)
    return {
        "standard_lineaire": lin,
        "janko_adapte": {"G": list(janko), "D": list(janko)},
        "wicki_hayden_adapte": {"G": list(wicki), "D": list(wicki)},
    }


# ---------------------------------------------------------------------------
# Keymap utilisateur (clavier réel de l'utilisateur, 6 colonnes x 4 lignes + 5 pouces)
# ---------------------------------------------------------------------------

# Le keymap fourni nomme do4 le do central (MIDI 60), alors que le projet nomme
# cette note do3. On convertit donc vers MIDI avec do4 = 60, puis on réutilise
# partout la convention interne du projet (do3 = MIDI 60).
NOTES_KEYMAP_UTILISATEUR = {
    "do": 0,
    "dod": 1,
    "re": 2,
    "red": 3,
    "mi": 4,
    "fa": 5,
    "fad": 6,
    "sol": 7,
    "sold": 8,
    "la": 9,
    "lad": 10,
    "si": 11,
}

# Disposition physique du keymap fourni : pour chaque main et chaque ligne,
# touches lues de l'intérieur de la main vers l'extérieur.
KEYMAP_PHYSIQUE = {
    "G": {
        "lignes": {
            -1: [54, 53, 52, 51, 50, 49],
            0: [42, 41, 40, 39, 38, 37],
            1: [30, 29, 28, 27, 26, 25],
            2: [18, 17, 16, 15, 14, 13],
        },
        "pouces": [66, 65, 64, 63, 62],  # intérieur -> extérieur
        "pouces_physiques": "extérieur -> intérieur",
    },
    "D": {
        "lignes": {
            -1: [55, 56, 57, 58, 59, 60],
            0: [43, 44, 45, 46, 47, 48],
            1: [31, 32, 33, 34, 35, 36],
            2: [19, 20, 21, 22, 23, 24],
        },
        "pouces": [67, 68, 69, 70, 71],  # intérieur -> extérieur
        "pouces_physiques": "intérieur -> extérieur",
    },
}
KEYMAP_IGNOREES = {78, 79, 80}


def note_keymap_utilisateur_vers_midi(nom: str) -> int:
    """Convertit un nom du keymap (ex. n_red5) en MIDI, avec do4 = 60.

    Le keymap de l'utilisateur utilise la numérotation scientifique : do4 = C4 =
    MIDI 60. Le projet nomme cette même note do3 ; la valeur MIDI est identique.
    """
    texte = str(nom).strip()
    if texte.startswith("n_"):
        texte = texte[2:]
    m = re.fullmatch(r"(dod|red|fad|sold|lad|do|re|mi|fa|sol|la|si)(\d+)", texte)
    if not m:
        raise ValueError(f"nom de note du keymap utilisateur inconnu : {nom!r}")
    base, octave = m.group(1), int(m.group(2))
    return 12 * (octave + 1) + NOTES_KEYMAP_UTILISATEUR[base]


def lire_keymap_utilisateur(chemin: str | Path) -> dict[int, int]:
    """Lit un keymap `[N] = n_xxx,` et renvoie {numéro de touche: MIDI}."""
    texte = Path(chemin).read_text(encoding="utf-8")
    resultat: dict[int, int] = {}
    for ligne in texte.splitlines():
        if ligne.lstrip().startswith("#"):
            continue
        for m in re.finditer(r"\[\s*(\d+)\s*\]\s*=\s*(n_[A-Za-z0-9]+)", ligne):
            touche = int(m.group(1))
            if touche in KEYMAP_IGNOREES:
                continue
            if touche in resultat:
                raise ValueError(f"{chemin}: touche {touche} définie plusieurs fois")
            resultat[touche] = note_keymap_utilisateur_vers_midi(m.group(2))
    if not resultat:
        raise ValueError(f"{chemin}: aucune note reconnue dans le keymap")
    return resultat


NOMS_NOTES_KEYMAP_UTILISATEUR = [
    "do",
    "dod",
    "re",
    "red",
    "mi",
    "fa",
    "fad",
    "sol",
    "sold",
    "la",
    "lad",
    "si",
]


def midi_vers_note_keymap_utilisateur(midi: int) -> str:
    """Convertit un MIDI en nom de keycode firmware, avec do4 = MIDI 60.

    Exemples : 36 -> n_do2, 60 -> n_do4, 75 -> n_red5.
    """
    if not isinstance(midi, int) or not 0 <= midi <= 127:
        raise ValueError(f"note MIDI invalide : {midi!r}")
    if midi < 12 or midi > 119:
        raise ValueError(
            f"MIDI {midi} hors de la plage des keycodes n_* du firmware (12..119)"
        )
    nom = NOMS_NOTES_KEYMAP_UTILISATEUR[midi % 12]
    octave = midi // 12 - 1
    return f"n_{nom}{octave}"


# Mise en forme du bloc [13]..[71] du keymap firmware. Les colonnes de départ
# reproduisent la mise en forme du fichier keymap.c de MetaClavicore
# (clavicore/firmware/clavier/src/keymap.c, commit cf5960f) ; le contenu des
# notes est le seul élément variable. Les positions 77 à 80 et les contrôles ne
# font pas partie de ce bloc.
KEYMAP_FIRMWARE_LIGNES = [
    [(13, 2), (14, 22), (15, 38), (16, 54), (17, 69), (18, 85),
     (19, 129), (20, 148), (21, 165), (22, 181), (23, 197), (24, 214)],
    [(25, 2), (26, 22), (27, 38), (28, 54), (29, 69), (30, 85),
     (31, 133), (32, 152), (33, 169), (34, 185), (35, 201), (36, 218)],
    [(37, 2), (38, 22), (39, 38), (40, 54), (41, 69), (42, 85),
     (43, 133), (44, 152), (45, 169), (46, 185), (47, 201), (48, 218)],
    [(49, 2), (50, 22), (51, 38), (52, 54), (53, 69), (54, 85),
     (55, 133), (56, 152), (57, 169), (58, 185), (59, 201), (60, 218)],
    [(62, 38), (63, 54), (64, 69), (65, 85), (66, 99),
     (67, 117), (68, 133), (69, 152), (70, 169), (71, 184)],
]
KEYMAP_FIRMWARE_POSITIONS = sorted(
    position for ligne in KEYMAP_FIRMWARE_LIGNES for position, _ in ligne
)


def _hand_physique_keymap(position: int) -> str:
    """Renvoie 'G' ou 'D' pour une position du keymap physique fourni."""
    for main in ("G", "D"):
        physique = KEYMAP_PHYSIQUE[main]
        for physiques_ligne in physique["lignes"].values():
            if position in physiques_ligne:
                return main
        if position in physique["pouces"]:
            return main
    raise ValueError(f"position {position} absente du keymap physique")


def formater_bloc_keymap_firmware(notes_par_position: dict[int, str]) -> str:
    """Assemble les cinq lignes du bloc firmware avec la mise en forme source."""
    lignes: list[str] = []
    for ligne in KEYMAP_FIRMWARE_LIGNES:
        contenu: list[str] = []
        for position, colonne in ligne:
            if position not in notes_par_position:
                raise ValueError(f"note manquante pour la position firmware {position}")
            jeton = f"[{position}] = {notes_par_position[position]},"
            cible = max(colonne, len(contenu) + 1 if contenu else colonne)
            if len(contenu) < cible:
                contenu.extend(" " * (cible - len(contenu)))
            contenu.extend(jeton)
        lignes.append("".join(contenu))
    return "\n".join(lignes) + "\n"


def generer_bloc_keymap_firmware(
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
) -> tuple[str, dict[str, Any]]:
    """Génère le bloc keymap firmware [13]..[71] d'une disposition complète.

    Les touches du modèle absentes du clavier réel (pouces extrêmes p-3 et p+3)
    sont ignorées et signalées dans le diagnostic ; les autres positions du
    firmware (contrôles, 77..80) ne sont pas incluses dans le bloc.
    """
    gauche_midis, droite_midis = fenetres_etendue(ctx.nb_cles)
    bases = {"G": gauche_midis[0], "D": droite_midis[0]}
    notes_par_main: dict[str, dict[str, int]] = {"G": {}, "D": {}}
    for main in ("G", "D"):
        mapping = mappings[main]
        if sorted(mapping) != list(range(ctx.nb_cles)):
            raise ValueError(
                f"mapping {main} incomplet ou avec doublons : export keymap impossible"
            )
        base = bases[main]
        for rel, cle_idx in enumerate(mapping):
            notes_par_main[main][ctx.cles[cle_idx]] = base + rel

    correspondance = _position_physique_vers_modele(ctx, ctx.colonnes_accessibles)
    notes_par_position: dict[int, str] = {}
    midis_par_position: dict[int, int] = {}
    for position in KEYMAP_FIRMWARE_POSITIONS:
        main = _hand_physique_keymap(position)
        cle = correspondance[position]
        midi = notes_par_main[main][cle]
        notes_par_position[position] = midi_vers_note_keymap_utilisateur(midi)
        midis_par_position[position] = midi

    # Touches du modèle non représentées sur le clavier réel (p-3 et p+3).
    utilisees = {
        main: {
            correspondance[position]
            for position in KEYMAP_FIRMWARE_POSITIONS
            if _hand_physique_keymap(position) == main
        }
        for main in ("G", "D")
    }
    ignorees: dict[str, list[dict[str, Any]]] = {}
    for main in ("G", "D"):
        ignorees[main] = [
            {
                "touche": cle,
                "midi": notes_par_main[main][cle],
                "nom_projet": nom_francais_note(notes_par_main[main][cle]),
                "note_firmware": midi_vers_note_keymap_utilisateur(
                    notes_par_main[main][cle]
                ),
            }
            for cle in sorted(set(ctx.cles) - utilisees[main])
        ]

    bloc = formater_bloc_keymap_firmware(notes_par_position)
    diagnostic = {
        "positions_incluses": KEYMAP_FIRMWARE_POSITIONS,
        "positions_hors_bloc_non_modifiees": [
            p for p in range(1, 85) if p not in set(KEYMAP_FIRMWARE_POSITIONS)
        ],
        "touches_modele_ignorees": ignorees,
        "notes_firmware_par_position": notes_par_position,
        "midi_par_position": midis_par_position,
        "octave_reference": "do4 firmware = do3 projet = MIDI 60",
    }
    return bloc, diagnostic


def ecrire_keymap_firmware(
    chemin: str | Path,
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
) -> dict[str, Any]:
    """Écrit un fichier texte contenant uniquement le bloc keymap firmware."""
    bloc, diagnostic = generer_bloc_keymap_firmware(mappings, ctx)
    sortie = Path(chemin)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(bloc, encoding="utf-8")
    diagnostic["fichier_keymap"] = str(sortie)
    return diagnostic


def ecrire_regles_lilycore(
    chemin: str | Path,
    diagnostic_keymap: dict[str, Any],
    bridge_geometry: str | Path,
    modele_regles: str | Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Écrit le fichier ``regles.txt`` LilyCore d'une disposition.

    ``diagnostic_keymap`` est celui de ``generer_bloc_keymap_firmware`` (ou de
    ``ecrire_keymap_firmware``) : il contient la note MIDI de chaque position
    physique du keymap firmware.
    """
    cles_pont = charger_geometrie_pont(bridge_geometry)
    texte, diagnostic = generer_regles_lilycore(
        diagnostic_keymap["midi_par_position"],
        cles_pont,
        modele_regles,
        source_geometrie=str(bridge_geometry),
    )
    sortie = Path(chemin)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(texte, encoding="utf-8")
    diagnostic["fichier_regles"] = str(sortie)
    return sortie, diagnostic


def _chemin_regles_voisin(chemin_keymap: str | Path) -> Path:
    """Déduit ``<nom>.regles.txt`` d'un fichier ``<nom>.keymap.txt``."""
    chemin = Path(chemin_keymap)
    nom = chemin.name
    if nom.endswith(".keymap.txt"):
        base = nom[: -len(".keymap.txt")]
    else:
        base = chemin.stem
    return chemin.with_name(f"{base}.regles.txt")


def description_keymap_utilisateur(mappings: dict[str, list[int]], ctx: ContexteMain,
                                   diagnostic: dict[str, Any]) -> str:
    """Description lisible et reproductible de l'adaptation du keymap."""
    repliements = diagnostic.get("notes_hors_fenetre_repliees", [])
    doublons = diagnostic.get("doublons", {})
    manquantes = diagnostic.get("notes_manquantes", {})
    return (
        "Baseline : keymap du clavier de l'utilisateur (6 colonnes x 4 lignes + 5 pouces "
        "par main ; do4 du keymap = do3 du projet = MIDI 60), adapté à la géométrie "
        f"{ctx.modele.get('nom', '')} sur les colonnes accessibles "
        f"{diagnostic.get('colonnes_accessibles', '')}. "
        "Les colonnes extérieures c1/c8 du modèle, absentes du clavier réel, restent "
        "réservées comme dans le POC (ADR 0002). "
        f"{len(repliements)} note(s) hors fenêtre repliée(s) à l'octave le plus proche, "
        f"{sum(len(v) for v in doublons.values())} doublon(s) et "
        f"{sum(len(v) for v in manquantes.values())} note(s) manquante(s) résolus par "
        "complétion déterministe (effort minimal puis régularité locale maximale)."
    )


def _position_physique_vers_modele(
    ctx: ContexteMain, colonnes_accessibles: set[int]
) -> dict[int, str]:
    """Associe les touches physiques du keymap aux identifiants de la géométrie."""
    colonnes = sorted(colonnes_accessibles)
    if len(colonnes) != 6:
        raise ValueError(
            "le keymap utilisateur comporte 6 colonnes par main ; "
            f"colonnes accessibles fournies : {colonnes}"
        )
    cles = set(ctx.cles)
    for ligne in (-1, 0, 1, 2):
        for col in colonnes:
            if f"c{col}_l{ligne}" not in cles:
                raise ValueError(
                    f"la géométrie ne contient pas la touche c{col}_l{ligne} "
                    "nécessaire au keymap utilisateur"
                )
    pouces = [cid for cid in ctx.cles if cid.startswith("p")]
    if len(pouces) < 5:
        raise ValueError(
            f"le modèle doit avoir au moins 5 touches de pouce, trouvé {len(pouces)}"
        )
    # Ordre extérieur -> intérieur d'après la position x du modèle.
    pouces_outer_to_inner = sorted(
        pouces, key=lambda cid: (ctx.position_mm[cid][0], cid), reverse=True
    )
    if len(pouces_outer_to_inner) > 5:
        marge = (len(pouces_outer_to_inner) - 5) // 2
        centre = pouces_outer_to_inner[marge : marge + 5]
    else:
        centre = pouces_outer_to_inner
    # centre est extérieur -> intérieur ; on le renverse pour avoir intérieur -> extérieur.
    pouces_inner_to_outer = list(reversed(centre))

    correspondance: dict[int, str] = {}
    for main in ("G", "D"):
        lignes = KEYMAP_PHYSIQUE[main]["lignes"]
        for ligne, physiques in lignes.items():
            # physiques est déjà ordonné intérieur -> extérieur.
            for col, cle in zip(colonnes, physiques):
                correspondance[cle] = f"c{col}_l{ligne}"
        for cle, physique in zip(pouces_inner_to_outer, KEYMAP_PHYSIQUE[main]["pouces"]):
            correspondance[physique] = cle
    return correspondance


def _replier_dans_fenetre(midi: int, fenetre: list[int]) -> int:
    """Ramène une note hors fenêtre à l'octave la plus proche (même classe hauteur)."""
    if midi in fenetre:
        return midi
    candidats = [p for p in fenetre if p % 12 == midi % 12]
    if not candidats:
        raise ValueError(
            f"aucune note de même classe de hauteur que {midi} dans la fenêtre "
            f"{fenetre[0]}..{fenetre[-1]}"
        )
    return min(candidats, key=lambda p: (abs(p - midi), p))


def adapter_keymap_utilisateur(
    keymap: dict[int, int], ctx: ContexteMain, colonnes_accessibles: set[int]
) -> tuple[dict[str, list[int]], dict[str, Any]]:
    """Adapte le keymap physique au modèle de disposition complet de nos outils.

    Les fenêtres de hauteur par main sont celles du modèle courant (31 notes par
    main pour la géométrie 8x4 accessible). Les notes hors fenêtre sont repliées
    à l'octave la plus proche ; les doublons et notes manquantes sont résolus par
    une recherche exhaustive déterministe : on garde une touche par note déjà
    présente, on attribue les notes manquantes aux touches libres en minimisant
    d'abord la somme des efforts, puis la distance moyenne entre demi-tons
    successifs, avec départage lexicographique.
    """
    fenetres = fenetres_etendue(ctx.nb_cles)
    bases = {"G": fenetres[0][0], "D": fenetres[1][0]}
    correspondance = _position_physique_vers_modele(ctx, colonnes_accessibles)
    ignorees = set(keymap) - set(correspondance) - KEYMAP_IGNOREES
    if ignorees:
        raise ValueError(
            "touches du keymap utilisateur sans position dans le modèle : "
            f"{sorted(ignorees)}"
        )

    mappings: dict[str, list[int]] = {}
    diagnostic: dict[str, Any] = {
        "colonnes_accessibles": ",".join(str(c) for c in sorted(colonnes_accessibles)),
        "octave_reference": "do4 du keymap = do3 du projet = MIDI 60",
        "notes_hors_fenetre_repliees": [],
        "doublons": {},
        "notes_manquantes": {},
        "affectations_completion": {},
        "effort_total_completion": {},
        "regularite_completion": {},
        "touches_source_absentes": {},
    }

    for main in ("G", "D"):
        base = bases[main]
        fenetre = fenetres[0] if main == "G" else fenetres[1]
        # On ne garde que les touches physiques de cette main : le modèle étant
        # symétrique, les deux mains partagent les mêmes identifiants de touches.
        physiques_main = {
            physique
            for physiques in KEYMAP_PHYSIQUE[main]["lignes"].values()
            for physique in physiques
        }
        physiques_main.update(KEYMAP_PHYSIQUE[main]["pouces"])
        source = {
            correspondance[physique]: midi
            for physique, midi in keymap.items()
            if physique in physiques_main and physique in correspondance
        }

        pliage: dict[str, int] = {}
        for cle, midi in sorted(source.items()):
            replie = _replier_dans_fenetre(midi, fenetre)
            pliage[cle] = replie
            if replie != midi:
                diagnostic["notes_hors_fenetre_repliees"].append(
                    {
                        "main": main,
                        "touche": cle,
                        "midi_source": midi,
                        "nom_source": nom_francais_note(midi),
                        "midi_replie": replie,
                        "nom_replie": nom_francais_note(replie),
                    }
                )

        par_hauteur: dict[int, list[str]] = defaultdict(list)
        for cle, midi in sorted(pliage.items()):
            par_hauteur[midi].append(cle)
        doublons = {p: cles for p, cles in sorted(par_hauteur.items()) if len(cles) > 1}
        diagnostic["doublons"][main] = {
            nom_francais_note(p): cles for p, cles in doublons.items()
        }
        manquantes = [p for p in fenetre if p not in par_hauteur]
        diagnostic["notes_manquantes"][main] = [
            {"midi": p, "nom": nom_francais_note(p)} for p in manquantes
        ]
        diagnostic["touches_source_absentes"][main] = sorted(
            set(ctx.cles) - set(pliage)
        )

        uniques = {p: cles[0] for p, cles in par_hauteur.items() if len(cles) == 1}
        groupes_doublons = [(p, cles) for p, cles in sorted(doublons.items())]

        meilleur: tuple[Any, dict[int, str], list[int]] | None = None
        for choix in itertools.product(*[cles for _, cles in groupes_doublons]):
            conserve = dict(uniques)
            for (pitch, _cles), cle in zip(groupes_doublons, choix):
                conserve[pitch] = cle
            libres = [cle for cle in ctx.cles if cle not in set(conserve.values())]
            if len(libres) != len(manquantes):
                raise ValueError(
                    f"adaptation {main} : {len(libres)} touches libres pour "
                    f"{len(manquantes)} notes manquantes"
                )
            for permutation in itertools.permutations(libres):
                affectation = dict(conserve)
                for pitch, cle in zip(manquantes, permutation):
                    affectation[pitch] = cle
                mapping = [ctx.index_cle[affectation[p]] for p in fenetre]
                effort = sum(ctx.efforts[idx] for idx in mapping)
                regularite = cout_regularite(mapping, ctx)
                departage = (
                    effort,
                    regularite,
                    tuple(ctx.index_cle[affectation[p]] for p in manquantes),
                    tuple(ctx.index_cle[affectation[p]] for p in fenetre),
                )
                if meilleur is None or departage < meilleur[0]:
                    meilleur = (departage, affectation, mapping)
        assert meilleur is not None
        departage, affectation, mapping = meilleur
        mappings[main] = mapping
        diagnostic["affectations_completion"][main] = {
            cle: {"midi": pitch, "nom": nom_francais_note(pitch)}
            for pitch, cle in sorted(affectation.items())
            if pitch in set(manquantes) or pitch in doublons
        }
        diagnostic["effort_total_completion"][main] = departage[0]
        diagnostic["regularite_completion"][main] = departage[1]

    return mappings, diagnostic


# ---------------------------------------------------------------------------
# Optimisation (recuit simulé déterministe)
# ---------------------------------------------------------------------------


def cout_regularite(mapping: list[int], ctx: ContexteMain) -> float:
    """Distance physique moyenne entre deux demi-tons successifs, en pas.

    C'est l'indicateur provisoire de « logique » de la disposition : plus il est
    petit, plus les notes voisines sont proches sur le clavier. Ce terme n'est pas
    dans config/ : son poids est fourni explicitement en ligne de commande pour
    l'exploration de sensibilité.
    """
    if len(mapping) < 2:
        return 0.0
    return sum(
        ctx.distance_pas[mapping[p]][mapping[p + 1]] for p in range(len(mapping) - 1)
    ) / (len(mapping) - 1)


def objectif_main(
    pieces: list[dict[str, Any]],
    main: str,
    permutation: list[int],
    ctx: ContexteMain,
    poids_regularite: float = 0.0,
) -> float:
    res = evaluer_main_pieces(pieces, main, permutation, ctx)
    return score_combine(res, ctx) + poids_regularite * cout_regularite(permutation, ctx)


def _refroidir(temperature: float, temperature_fin: float, iterations: int) -> float:
    return temperature * (temperature_fin / max(temperature, 1e-12)) ** (1.0 / max(iterations, 1))


def optimiser_main(
    pieces: list[dict[str, Any]],
    main: str,
    ctx: ContexteMain,
    graine: int,
    iterations: int,
    depart: list[int] | None = None,
    poids_regularite: float = 0.0,
    verbose: bool = False,
) -> tuple[list[int], list[dict[str, float]]]:
    """Recuit simulé sur une permutation de touches pour une main."""
    rng = random.Random(graine)
    courant = list(depart) if depart is not None else list(range(ctx.nb_cles))
    if sorted(courant) != list(range(ctx.nb_cles)):
        raise ValueError("la permutation de départ doit contenir chaque clé une fois")
    score_courant = objectif_main(pieces, main, courant, ctx, poids_regularite)
    meilleur = list(courant)
    score_meilleur = score_courant
    historique: list[dict[str, float]] = [
        {"iteration": 0, "score": score_courant, "meilleur": score_meilleur}
    ]
    temperature = max(1e-6, abs(score_courant) * 0.05)
    temperature_fin = max(1e-9, temperature * 0.001)
    for iteration in range(1, iterations + 1):
        i, j = rng.sample(range(ctx.nb_cles), 2)
        candidat = list(courant)
        candidat[i], candidat[j] = candidat[j], candidat[i]
        score_candidat = objectif_main(pieces, main, candidat, ctx, poids_regularite)
        delta = score_candidat - score_courant
        accepte = delta <= 0
        if not accepte:
            accepte = rng.random() < math.exp(-delta / max(temperature, 1e-12))
        if accepte:
            courant, score_courant = candidat, score_candidat
            if score_candidat < score_meilleur:
                meilleur, score_meilleur = list(candidat), score_candidat
        temperature = _refroidir(temperature, temperature_fin, iterations)
        if verbose and iteration % max(iterations // 10, 1) == 0:
            print(
                f"  {main} {iteration}/{iterations} score={score_courant:.4f} "
                f"meilleur={score_meilleur:.4f} T={temperature:.4f}",
                file=sys.stderr,
            )
        if iteration % max(iterations // 20, 1) == 0 or iteration == iterations:
            historique.append(
                {
                    "iteration": iteration,
                    "score": score_courant,
                    "meilleur": score_meilleur,
                    "temperature": temperature,
                }
            )
    return meilleur, historique


def polir_main(
    pieces: list[dict[str, Any]],
    main: str,
    ctx: ContexteMain,
    mapping: list[int],
    poids_regularite: float = 0.0,
    passes_max: int = 2,
    verbose: bool = False,
) -> list[int]:
    """Descente locale par échange de deux touches, jusqu'à optimum local."""
    courant = list(mapping)
    score_courant = objectif_main(pieces, main, courant, ctx, poids_regularite)
    for passe in range(1, passes_max + 1):
        meilleur_candidat = None
        meilleur_score = score_courant
        for i in range(ctx.nb_cles):
            for j in range(i + 1, ctx.nb_cles):
                candidat = list(courant)
                candidat[i], candidat[j] = candidat[j], candidat[i]
                score = objectif_main(pieces, main, candidat, ctx, poids_regularite)
                if score < meilleur_score - 1e-12:
                    meilleur_score = score
                    meilleur_candidat = candidat
        if meilleur_candidat is None:
            break
        courant, score_courant = meilleur_candidat, meilleur_score
        if verbose:
            print(f"  {main} polissage passe {passe}: score={score_courant:.4f}", file=sys.stderr)
    return courant


def optimiser_solidaire(
    pieces: list[dict[str, Any]],
    ctx: ContexteMain,
    graine: int,
    iterations: int,
    poids_regularite: float = 0.0,
    verbose: bool = False,
) -> tuple[dict[str, list[int]], list[dict[str, float]]]:
    """Même doigté relatif pour les deux mains (transposé de 18 demi-tons)."""
    rng = random.Random(graine)

    def score(permutation: list[int]) -> float:
        return objectif_main(pieces, "G", permutation, ctx, poids_regularite) + objectif_main(
            pieces, "D", permutation, ctx, poids_regularite
        )

    courant = list(range(ctx.nb_cles))
    score_courant = score(courant)
    meilleur = list(courant)
    score_meilleur = score_courant
    historique: list[dict[str, float]] = [
        {"iteration": 0, "score": score_courant, "meilleur": score_meilleur}
    ]
    temperature = max(1e-6, abs(score_courant) * 0.05)
    temperature_fin = max(1e-9, temperature * 0.001)
    for iteration in range(1, iterations + 1):
        i, j = rng.sample(range(ctx.nb_cles), 2)
        candidat = list(courant)
        candidat[i], candidat[j] = candidat[j], candidat[i]
        score_candidat = score(candidat)
        delta = score_candidat - score_courant
        accepte = delta <= 0
        if not accepte:
            accepte = rng.random() < math.exp(-delta / max(temperature, 1e-12))
        if accepte:
            courant, score_courant = candidat, score_candidat
            if score_candidat < score_meilleur:
                meilleur, score_meilleur = list(candidat), score_candidat
        temperature = _refroidir(temperature, temperature_fin, iterations)
        if verbose and iteration % max(iterations // 10, 1) == 0:
            print(
                f"  solidaire {iteration}/{iterations} score={score_courant:.4f} "
                f"meilleur={score_meilleur:.4f} T={temperature:.4f}",
                file=sys.stderr,
            )
        if iteration % max(iterations // 20, 1) == 0 or iteration == iterations:
            historique.append(
                {
                    "iteration": iteration,
                    "score": score_courant,
                    "meilleur": score_meilleur,
                    "temperature": temperature,
                }
            )
    # Polissage local sur la permutation commune.
    for passe in range(1, 3):
        meilleur_candidat = None
        meilleur_score = score_meilleur
        for i in range(ctx.nb_cles):
            for j in range(i + 1, ctx.nb_cles):
                candidat = list(meilleur)
                candidat[i], candidat[j] = candidat[j], candidat[i]
                s = score(candidat)
                if s < meilleur_score - 1e-12:
                    meilleur_score = s
                    meilleur_candidat = candidat
        if meilleur_candidat is None:
            break
        meilleur = meilleur_candidat
        if verbose:
            print(f"  solidaire polissage passe {passe}: score={meilleur_score:.4f}", file=sys.stderr)
    return {"G": list(meilleur), "D": list(meilleur)}, historique


# ---------------------------------------------------------------------------
# Disposition JSON pour le schéma HTML
# ---------------------------------------------------------------------------


def mapping_vers_disposition(
    nom: str,
    description: str,
    statut: str,
    date: str,
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
) -> dict[str, Any]:
    """Convertit pitch relatif -> clé en JSON lisible par schema_clavier.py."""
    gauche_midis, droite_midis = fenetres_etendue(ctx.nb_cles)
    bases = {"G": gauche_midis[0], "D": droite_midis[0]}
    communes = set(gauche_midis) & set(droite_midis)
    mains_json: dict[str, dict[str, Any]] = {"gauche": {}, "droite": {}}
    for main, main_json in (("G", "gauche"), ("D", "droite")):
        mapping = mappings[main]
        base = bases[main]
        for pitch_rel, cle_idx in enumerate(mapping):
            cle = ctx.cles[cle_idx]
            midi = base + pitch_rel
            mains_json[main_json][cle] = {
                "contenu": nom_francais_note(midi),
                "commentaire": "note commune aux deux mains" if midi in communes else "",
            }
        for cle in ctx.cles_reservees:
            mains_json[main_json][cle] = {
                "contenu": "libre",
                "couleur": "#f3f4f6",
                "commentaire": "colonne extérieure réservée (ADR 0002)",
            }
    return {
        "nom": nom,
        "description": description,
        "statut": statut,
        "date": date,
        "touches": mains_json,
    }


def ecrire_disposition(
    chemin: str | Path,
    nom: str,
    description: str,
    statut: str,
    date: str,
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
    ecrire_keymap: bool = True,
    bridge_geometry: str | Path | None = None,
    modele_regles: str | Path | None = None,
) -> Path | None:
    """Écrit une disposition JSON, son keymap et, si demandé, ses règles LilyCore."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    donnees = mapping_vers_disposition(nom, description, statut, date, mappings, ctx)
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, ensure_ascii=False, indent=2)
        fichier.write("\n")
    if not ecrire_keymap:
        return None
    chemin_keymap = chemin.with_suffix(".keymap.txt")
    diagnostic = ecrire_keymap_firmware(chemin_keymap, mappings, ctx)
    if bridge_geometry is not None:
        ecrire_regles_lilycore(
            chemin.with_suffix(".regles.txt"),
            diagnostic,
            bridge_geometry,
            modele_regles=modele_regles,
        )
    return chemin_keymap


def charger_mapping_disposition(
    chemin: str | Path,
    ctx: ContexteMain,
) -> dict[str, list[int]]:
    """Relit un JSON de disposition et reconstruit les mappings par hauteur."""
    with open(chemin, encoding="utf-8") as fichier:
        donnees = json.load(fichier)
    gauche_midis, droite_midis = fenetres_etendue(ctx.nb_cles)
    bases = {"gauche": gauche_midis[0], "droite": droite_midis[0]}
    midis_par_main = {"gauche": gauche_midis, "droite": droite_midis}
    nom_vers_midi = {
        nom_francais_note(midi): midi for midi in range(MIDI_MIN, MIDI_MAX + 1)
    }
    mappings: dict[str, list[int]] = {"G": [-1] * ctx.nb_cles, "D": [-1] * ctx.nb_cles}
    for main_json, main in (("gauche", "G"), ("droite", "D")):
        base = bases[main_json]
        for cle, entree in (donnees.get("touches", {}).get(main_json, {}) or {}).items():
            if cle not in ctx.index_cle:
                continue
            contenu = entree if isinstance(entree, str) else str(entree.get("contenu", ""))
            contenu = contenu.strip()
            if contenu in ("", "libre", "commande"):
                continue
            if contenu not in nom_vers_midi:
                raise ValueError(f"{chemin}: contenu de touche inconnu {contenu!r}")
            midi = nom_vers_midi[contenu]
            if midi not in midis_par_main[main_json]:
                raise ValueError(
                    f"{chemin}: la note {contenu} n'appartient pas à la fenêtre "
                    f"de la main {main_json}"
                )
            mappings[main][midi - base] = ctx.index_cle[cle]
    for main, mapping in mappings.items():
        if any(v < 0 for v in mapping):
            manquantes = [i for i, v in enumerate(mapping) if v < 0]
            raise ValueError(
                f"{chemin}: mapping incomplet pour {main} ({len(manquantes)} trous)"
            )
        if sorted(mapping) != list(range(ctx.nb_cles)):
            raise ValueError(
                f"{chemin}: toutes les touches accessibles ne sont pas utilisées une fois"
            )
    return mappings


def resume_mapping_lisible(
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
) -> dict[str, dict[str, str]]:
    """Renvoie {main: {clé: note}} pour le rapport."""
    gauche_midis, droite_midis = fenetres_etendue(ctx.nb_cles)
    bases = {"G": gauche_midis[0], "D": droite_midis[0]}
    sortie: dict[str, dict[str, str]] = {}
    for main in ("G", "D"):
        base = bases[main]
        sortie[main] = {
            ctx.cles[cle_idx]: nom_francais_note(base + pitch_rel)
            for pitch_rel, cle_idx in enumerate(mappings[main])
        }
    return sortie


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _arguments_communs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--geometry", default="config/geometry/_modele.yaml")
    parser.add_argument("--ergonomie", default="config/ergonomie.yaml")
    parser.add_argument("--corpus", default="corpus/processed")
    parser.add_argument("--catalogue", default="corpus/catalogue.csv")
    parser.add_argument("--colonnes-accessibles", default="2-7")
    parser.add_argument("--tempo-bpm", type=float, default=60.0)
    parser.add_argument(
        "--repetition-penalite",
        type=float,
        default=None,
        help="Valeur de enchainements.meme_touche_repetee (null dans config). "
        "À fournir explicitement pour une analyse de sensibilité.",
    )
    parser.add_argument(
        "--poids-regularite",
        type=float,
        default=0.0,
        help="Poids explicite de la distance moyenne entre demi-tons successifs "
        "(0 = optimisation purement ergonomique de config/ergonomie.yaml).",
    )
    parser.add_argument(
        "--inversion-armure",
        action="store_true",
        help="Appliquer la permutation position naturelle/altérée selon l'armure "
        "écrite (ex. en ré mineur, si♭ prend la place de si♮ et réciproquement).",
    )
    parser.add_argument(
        "--bridge-geometry",
        default=None,
        help="Table config/geometry.yaml du pont bridge- ; si fournie, un fichier "
        ".regles.txt LilyCore est écrit à côté du keymap.",
    )
    parser.add_argument(
        "--modele-regles",
        default=None,
        help="regles.txt LilyCore existant dont reprendre les lignes fixes "
        "(paramètres de présentation et ornements).",
    )


def _contexte_depuis_args(args: argparse.Namespace) -> ContexteMain:
    modele = charger_yaml(args.geometry)
    ergonomie = charger_yaml(args.ergonomie)
    return ContexteMain(
        modele,
        ergonomie,
        lire_colonnes_accessibles(args.colonnes_accessibles),
        args.repetition_penalite,
        args.tempo_bpm,
        inversion_armure=args.inversion_armure,
    )


def _json_sans_default(obj: Any) -> Any:
    if isinstance(obj, defaultdict):
        return dict(obj)
    raise TypeError(f"objet non sérialisable : {type(obj)}")


def _sortie_json(chemin: str | Path, donnees: Any) -> None:
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, ensure_ascii=False, indent=2, default=_json_sans_default)
        fichier.write("\n")


def ecrire_schema_html(
    geometry: str | Path,
    disposition_json: str | Path,
    sortie_html: str | Path,
    titre: str | None = None,
) -> None:
    """Produit la page HTML interactive avec le générateur de schema_clavier."""
    import schema_clavier  # import local pour ne pas ralentir les commandes sans HTML

    modele = charger_yaml(geometry)
    disposition = schema_clavier.charger_disposition(disposition_json, modele)
    donnees = schema_clavier.preparer_schema(modele, disposition)
    page = schema_clavier.generer_html(donnees, titre_page=titre)
    sortie = Path(sortie_html)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(page, encoding="utf-8")


def dossier_generation(date: str, nom: str, racine: str | Path = "reports") -> Path:
    """Dossier d'une génération : ``<racine>/<AAAA-MM-JJ>_<nom>``."""
    return Path(racine) / f"{date}_{nom}"


def preparer_dossier_generation(dossier: str | Path) -> tuple[Path, Path]:
    """Crée et renvoie les sous-dossiers ``disposition/`` et ``resultats/``."""
    dossier = Path(dossier)
    dossier_disposition = dossier / "disposition"
    dossier_resultats = dossier / "resultats"
    dossier_disposition.mkdir(parents=True, exist_ok=True)
    dossier_resultats.mkdir(parents=True, exist_ok=True)
    return dossier_disposition, dossier_resultats


def ecrire_disposition_generation(
    dossier: str | Path,
    nom_fichier: str,
    nom: str,
    description: str,
    statut: str,
    date: str,
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
    geometry: str | Path,
    titre: str | None = None,
    ecrire_keymap: bool = True,
    bridge_geometry: str | Path | None = None,
    modele_regles: str | Path | None = None,
) -> tuple[Path, Path]:
    """Écrit JSON, keymap, règles LilyCore et schéma HTML dans ``disposition/``.

    Renvoie le chemin du JSON et le dossier ``resultats/`` créé.
    """
    dossier_disposition, dossier_resultats = preparer_dossier_generation(dossier)
    chemin = dossier_disposition / f"{nom_fichier}.json"
    ecrire_disposition(
        chemin,
        nom=nom,
        description=description,
        statut=statut,
        date=date,
        mappings=mappings,
        ctx=ctx,
        ecrire_keymap=ecrire_keymap,
        bridge_geometry=bridge_geometry,
        modele_regles=modele_regles,
    )
    ecrire_schema_html(
        geometry,
        chemin,
        dossier_disposition / f"{nom_fichier}.html",
        titre=titre or f"ErgoCore — {nom}",
    )
    return chemin, dossier_resultats


def lister_dispositions(racine: str | Path = "reports") -> dict[str, Path]:
    """Indexe les dispositions des générations de ``racine`` par nom de fichier."""
    return {
        chemin.stem: chemin
        for chemin in sorted(Path(racine).glob("*/disposition/*.json"))
    }


def trouver_disposition(nom: str, racine: str | Path = "reports") -> Path:
    """Retrouve ``disposition/<nom>.json`` dans les générations de ``racine``.

    La génération la plus récente (ordre des dossiers datés) l'emporte si
    plusieurs générations portent le même nom de fichier.
    """
    candidats = sorted(Path(racine).glob(f"*/disposition/{nom}.json"))
    if not candidats:
        raise FileNotFoundError(
            f"disposition introuvable : {nom}.json sous {Path(racine)}/*/disposition/"
        )
    return candidats[-1]


def _evaluer_et_resumer(
    pieces: list[dict[str, Any]],
    mappings: dict[str, list[int]],
    ctx: ContexteMain,
) -> dict[str, Any]:
    evaluation = evaluer_disposition(pieces, mappings, ctx)
    regularite = metriques_regularite(
        mappings, ctx, evaluation["brut"]["doigts_notes"]
    )
    return {"evaluation": evaluation, "regularite": regularite}


def _options_regles(args: argparse.Namespace) -> dict[str, Any]:
    """Options de génération des règles LilyCore communes aux commandes."""
    return {
        "bridge_geometry": getattr(args, "bridge_geometry", None),
        "modele_regles": getattr(args, "modele_regles", None),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="commande", required=True)

    p = sub.add_parser("baselines", help="Écrire les baselines adaptées")
    _arguments_communs(p)
    p.add_argument(
        "--sortie-dir", default=None,
        help="Dossier de génération (défaut : reports/<date>_baselines)",
    )
    p.add_argument("--date", default="2026-12-24")

    p = sub.add_parser("optimiser", help="Optimiser une disposition")
    _arguments_communs(p)
    p.add_argument("--mode", choices=["libre", "solidaire"], default="libre")
    p.add_argument("--graine", type=int, default=20261224)
    p.add_argument("--iterations", type=int, default=1500)
    p.add_argument("--max-pieces", type=int, default=40,
                   help="Limiter le nombre de pièces d'entraînement (échantillon déterministe)")
    p.add_argument(
        "--sortie-dir", default=None,
        help="Dossier de génération (défaut : reports/<date>_<nom>)",
    )
    p.add_argument(
        "--nom", default=None,
        help="Nom de la disposition et de la génération (défaut : poc_<mode>)",
    )
    p.add_argument("--journal", default=None)
    p.add_argument("--date", default="2026-12-24")
    p.add_argument("--silencieux", action="store_true")

    p = sub.add_parser("evaluer", help="Évaluer une disposition JSON")
    _arguments_communs(p)
    p.add_argument("--disposition", required=True)
    p.add_argument("--sortie-json", default=None)

    p = sub.add_parser("poc", help="Enchaîner baselines, optimisation et évaluations")
    _arguments_communs(p)
    p.add_argument("--graine", type=int, default=20261224)
    p.add_argument("--iterations", type=int, default=1500)
    p.add_argument("--max-pieces", type=int, default=40)
    p.add_argument(
        "--sortie-dir", default=None,
        help="Dossier de génération (défaut : reports/<date>_poc)",
    )
    p.add_argument("--date", default="2026-12-24")
    p.add_argument("--silencieux", action="store_true")

    p = sub.add_parser(
        "sensibilite",
        help="Évaluer les dispositions sous plusieurs hypothèses de tempo et de répétition",
    )
    _arguments_communs(p)
    p.add_argument(
        "--sortie-dir", default=None,
        help="Dossier de génération ou d'étude recevant resultats/ "
        "(défaut : reports/etudes/<date>_sensibilite)",
    )
    p.add_argument("--sortie-json", default=None)
    p.add_argument("--racine-reports", default="reports",
                   help="Racine où chercher les générations (défaut : reports)")
    p.add_argument("--tempos", default="60,90,120")
    p.add_argument("--repetitions", default="0,5,10")
    p.add_argument("--date", default="2026-12-24")

    p = sub.add_parser(
        "baseline-utilisateur",
        help="Adapter le keymap d'un clavier utilisateur et l'écrire comme baseline",
    )
    _arguments_communs(p)
    p.add_argument("--keymap", required=True,
                   help="Fichier texte du keymap ([N] = n_xxx)")
    p.add_argument("--nom", default="utilisateur")
    p.add_argument(
        "--sortie-dir", default=None,
        help="Dossier de génération (défaut : reports/<date>_baseline_<nom>)",
    )
    p.add_argument("--sortie-evaluation", default=None)
    p.add_argument("--titre", default=None)
    p.add_argument("--date", default="2026-12-25")

    p = sub.add_parser(
        "keymap-firmware",
        help="Générer le bloc keymap firmware [13]..[71] d'une disposition JSON",
    )
    p.add_argument("--disposition", required=True)
    p.add_argument("--geometry", default="config/geometry/_modele.yaml")
    p.add_argument("--ergonomie", default="config/ergonomie.yaml")
    p.add_argument("--colonnes-accessibles", default="2-7")
    p.add_argument("--sortie", default=None,
                   help="Fichier texte de sortie ; sans cette option, affichage standard")
    p.add_argument("--sortie-diagnostic", default=None)
    p.add_argument("--bridge-geometry", default=None,
                   help="Table config/geometry.yaml du pont ; si fournie, écrire aussi regles.txt")
    p.add_argument("--modele-regles", default=None,
                   help="regles.txt LilyCore existant pour les lignes fixes")
    p.add_argument("--sortie-regles", default=None,
                   help="Fichier regles.txt LilyCore (défaut : voisin du keymap)")

    p = sub.add_parser(
        "regles-lilycore",
        help="Générer le fichier regles.txt LilyCore d'une disposition JSON",
    )
    p.add_argument("--disposition", required=True)
    p.add_argument("--geometry", default="config/geometry/_modele.yaml")
    p.add_argument("--ergonomie", default="config/ergonomie.yaml")
    p.add_argument("--colonnes-accessibles", default="2-7")
    p.add_argument("--bridge-geometry", required=True,
                   help="Table config/geometry.yaml du pont bridge-")
    p.add_argument("--modele-regles", default=None,
                   help="regles.txt LilyCore existant dont reprendre les lignes fixes")
    p.add_argument("--sortie", default=None,
                   help="Fichier texte de sortie ; sans cette option, affichage standard")
    p.add_argument("--sortie-diagnostic", default=None)

    return parser


def _echantillon_pieces(
    pieces: list[dict[str, Any]], max_pieces: int | None
) -> list[dict[str, Any]]:
    """Sous-ensemble déterministe équilibré par compositeur (pour la vitesse).

    Les pièces retenues sont réparties régulièrement dans la liste triée de chaque
    compositeur, et un jeu de poids propre au sous-ensemble est recalculé par
    `preparer_sous_ensemble`.
    """
    if max_pieces is None or max_pieces >= len(pieces):
        return list(pieces)
    par_compositeur: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for piece in pieces:
        par_compositeur[piece["compositeur"]].append(piece)
    compositeurs = sorted(par_compositeur)
    for comp in compositeurs:
        par_compositeur[comp].sort(key=lambda p: p["id"])
    base = max(1, max_pieces // max(len(compositeurs), 1))
    cible = {
        comp: min(len(par_compositeur[comp]), base)
        for comp in compositeurs
    }
    # Compléter en priorité les compositeurs ayant le plus de matière.
    ordre_complete = sorted(
        compositeurs,
        key=lambda c: (
            -sum(p["notes"] for p in par_compositeur[c]),
            c,
        ),
    )
    while sum(cible.values()) < max_pieces:
        progres = False
        for comp in ordre_complete:
            if sum(cible.values()) >= max_pieces:
                break
            if cible[comp] < len(par_compositeur[comp]):
                cible[comp] += 1
                progres = True
        if not progres:
            break
    selection: list[dict[str, Any]] = []
    for comp in compositeurs:
        liste = par_compositeur[comp]
        t = cible[comp]
        if t >= len(liste):
            indices = list(range(len(liste)))
        elif t == 1:
            indices = [len(liste) // 2]
        else:
            indices = sorted(
                {round(j * (len(liste) - 1) / (t - 1)) for j in range(t)}
            )
        selection.extend(liste[i] for i in indices)
    return selection


def preparer_sous_ensemble(
    pieces: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Copie légère avec des poids recalculés sur le seul sous-ensemble."""
    copie = [dict(p) for p in pieces]
    attribuer_poids(copie)
    return copie


def _commande_baselines(args: argparse.Namespace) -> int:
    ctx = _contexte_depuis_args(args)
    baselines = generer_baselines(ctx)
    descriptions = {
        "standard_lineaire": "Baseline : ordre chromatique linéaire adapté à la grille",
        "janko_adapte": "Baseline : Janko adapté (tons entiers par rangée, octave par 2 rangées)",
        "wicki_hayden_adapte": "Baseline : Wicki-Hayden adapté (+2 horizontal, +7 par rangée)",
    }
    dossier = (
        Path(args.sortie_dir)
        if args.sortie_dir
        else dossier_generation(args.date, "baselines")
    )
    for nom, mappings in baselines.items():
        chemin, _ = ecrire_disposition_generation(
            dossier,
            f"baseline_{nom}",
            nom=nom,
            description=descriptions[nom],
            statut="baseline",
            date=args.date,
            mappings=mappings,
            ctx=ctx,
            geometry=args.geometry,
            **_options_regles(args),
        )
        print(f"écrit {chemin}")
    return 0


def _commande_optimiser(args: argparse.Namespace) -> int:
    ctx = _contexte_depuis_args(args)
    pieces, stats = charger_corpus(args.corpus, args.catalogue, ctx)
    pieces_train = preparer_sous_ensemble(_echantillon_pieces(pieces, args.max_pieces))
    print(
        f"corpus : {len(pieces)} pièces, {stats['notes_analysees_apres_fusion']} notes ; "
        f"entraînement : {len(pieces_train)} pièces",
        file=sys.stderr,
    )
    if args.mode == "libre":
        gauche, hist_g = optimiser_main(
            pieces_train, "G", ctx, args.graine, args.iterations,
            poids_regularite=args.poids_regularite, verbose=not args.silencieux
        )
        droite, hist_d = optimiser_main(
            pieces_train, "D", ctx, args.graine + 1, args.iterations,
            poids_regularite=args.poids_regularite, verbose=not args.silencieux
        )
        gauche = polir_main(
            pieces_train, "G", ctx, gauche, args.poids_regularite,
            verbose=not args.silencieux
        )
        droite = polir_main(
            pieces_train, "D", ctx, droite, args.poids_regularite,
            verbose=not args.silencieux
        )
        mappings = {"G": gauche, "D": droite}
        historique = {"G": hist_g, "D": hist_d}
        description = (
            "Optimisation par main avec les règles de config/ergonomie.yaml "
            f"(graine {args.graine}, tempo {args.tempo_bpm} BPM, "
            f"poids de régularité {args.poids_regularite:g}, "
            f"pénalité de répétition {ctx.repetition_penalite:g} annoncée en sensibilité"
            + (", inversion à l'armure écrite activée" if ctx.inversion_armure else "")
            + ")"
        )
    else:
        mappings, historique = optimiser_solidaire(
            pieces_train, ctx, args.graine, args.iterations,
            poids_regularite=args.poids_regularite, verbose=not args.silencieux
        )
        description = (
            "Même doigté relatif transposé pour les deux mains avec les règles de "
            f"config/ergonomie.yaml (graine {args.graine}, tempo {args.tempo_bpm} BPM, "
            f"poids de régularité {args.poids_regularite:g}, "
            f"pénalité de répétition {ctx.repetition_penalite:g} annoncée en sensibilité"
            + (", inversion à l'armure écrite activée" if ctx.inversion_armure else "")
            + ")"
        )
    nom = args.nom or f"poc_{args.mode}"
    dossier = (
        Path(args.sortie_dir)
        if args.sortie_dir
        else dossier_generation(args.date, nom)
    )
    chemin, dossier_resultats = ecrire_disposition_generation(
        dossier,
        nom,
        nom=nom,
        description=description,
        statut="a_tester",
        date=args.date,
        mappings=mappings,
        ctx=ctx,
        geometry=args.geometry,
        **_options_regles(args),
    )
    print(f"écrit {chemin}")
    chemin_journal = (
        Path(args.journal)
        if args.journal
        else dossier_resultats / f"optimisation_{nom}.json"
    )
    _sortie_json(
        chemin_journal,
        {
            "graine": args.graine,
            "mode": args.mode,
            "iterations": args.iterations,
            "tempo_bpm": args.tempo_bpm,
            "poids_regularite": args.poids_regularite,
            "repetition_penalite": ctx.repetition_penalite,
            "pieces_entrainement": len(pieces_train),
            "historique": historique,
            "mapping_lisible": resume_mapping_lisible(mappings, ctx),
        },
    )
    print(f"écrit {chemin_journal}")
    return 0


def _commande_evaluer(args: argparse.Namespace) -> int:
    ctx = _contexte_depuis_args(args)
    pieces, stats = charger_corpus(args.corpus, args.catalogue, ctx)
    mappings = charger_mapping_disposition(args.disposition, ctx)
    resultat = _evaluer_et_resumer(pieces, mappings, ctx)
    resultat["corpus"] = stats
    resultat["parametres"] = {
        "geometry": args.geometry,
        "ergonomie": args.ergonomie,
        "tempo_bpm": args.tempo_bpm,
        "repetition_penalite": ctx.repetition_penalite,
        "colonnes_accessibles": args.colonnes_accessibles,
        "inversion_armure": ctx.inversion_armure,
        "pieces": len(pieces),
    }
    if args.sortie_json:
        _sortie_json(args.sortie_json, resultat)
        print(f"écrit {args.sortie_json}")
    else:
        print(json.dumps(resultat, ensure_ascii=False, indent=2, default=_json_sans_default))
    return 0


def _commande_poc(args: argparse.Namespace) -> int:
    ctx = _contexte_depuis_args(args)
    pieces, stats = charger_corpus(args.corpus, args.catalogue, ctx)
    pieces_train = preparer_sous_ensemble(_echantillon_pieces(pieces, args.max_pieces))
    print(
        f"corpus : {len(pieces)} pièces, {stats['notes_analysees_apres_fusion']} notes ; "
        f"entraînement : {len(pieces_train)} pièces",
        file=sys.stderr,
    )
    dossier = (
        Path(args.sortie_dir)
        if args.sortie_dir
        else dossier_generation(args.date, "poc")
    )
    dossier_disposition, dossier_resultats = preparer_dossier_generation(dossier)

    dispositions: dict[str, dict[str, list[int]]] = {}
    baselines = generer_baselines(ctx)
    for nom, mappings in baselines.items():
        dispositions[f"baseline_{nom}"] = mappings
        ecrire_disposition_generation(
            dossier,
            f"baseline_{nom}",
            nom=nom,
            description="Baseline adaptée à la géométrie du clavier",
            statut="baseline",
            date=args.date,
            mappings=mappings,
            ctx=ctx,
            geometry=args.geometry,
            **_options_regles(args),
        )

    # 1. Optimisation libre (poids de régularité nul : borne supérieure technique).
    gauche_libre, hist_g_libre = optimiser_main(
        pieces_train, "G", ctx, args.graine, args.iterations,
        poids_regularite=0.0, verbose=not args.silencieux
    )
    droite_libre, hist_d_libre = optimiser_main(
        pieces_train, "D", ctx, args.graine + 1, args.iterations,
        poids_regularite=0.0, verbose=not args.silencieux
    )
    gauche_libre = polir_main(
        pieces_train, "G", ctx, gauche_libre, 0.0, verbose=not args.silencieux
    )
    droite_libre = polir_main(
        pieces_train, "D", ctx, droite_libre, 0.0, verbose=not args.silencieux
    )
    mappings_libre = {"G": gauche_libre, "D": droite_libre}
    dispositions["poc_libre"] = mappings_libre
    ecrire_disposition_generation(
        dossier,
        "poc_libre",
        nom="poc_libre",
        description=(
            "Premier jet libre (mains indépendantes, sans terme de régularité), "
            f"objectif config/ergonomie.yaml ; graine {args.graine} ; "
            f"tempo {args.tempo_bpm} BPM ; "
            f"pénalité de répétition {ctx.repetition_penalite:g} (sensibilité)"
        ),
        statut="a_tester",
        date=args.date,
        mappings=mappings_libre,
        ctx=ctx,
        geometry=args.geometry,
        **_options_regles(args),
    )

    # 2. Optimisation avec terme de régularité explicite (disposition proposée).
    gauche_reg, hist_g_reg = optimiser_main(
        pieces_train, "G", ctx, args.graine + 10, args.iterations,
        poids_regularite=args.poids_regularite, verbose=not args.silencieux
    )
    droite_reg, hist_d_reg = optimiser_main(
        pieces_train, "D", ctx, args.graine + 11, args.iterations,
        poids_regularite=args.poids_regularite, verbose=not args.silencieux
    )
    gauche_reg = polir_main(
        pieces_train, "G", ctx, gauche_reg, args.poids_regularite,
        verbose=not args.silencieux
    )
    droite_reg = polir_main(
        pieces_train, "D", ctx, droite_reg, args.poids_regularite,
        verbose=not args.silencieux
    )
    mappings_regulier = {"G": gauche_reg, "D": droite_reg}
    dispositions["poc_regulier"] = mappings_regulier
    ecrire_disposition_generation(
        dossier,
        "poc_regulier",
        nom="poc_regulier",
        description=(
            "Premier jet régulier (mains indépendantes), compromis ergonomie + "
            f"régularité (poids {args.poids_regularite:g}) ; graine {args.graine + 10} ; "
            f"tempo {args.tempo_bpm} BPM ; "
            f"pénalité de répétition {ctx.repetition_penalite:g} (sensibilité)"
        ),
        statut="a_tester",
        date=args.date,
        mappings=mappings_regulier,
        ctx=ctx,
        geometry=args.geometry,
        **_options_regles(args),
    )

    # 3. Variante solidaire : même doigté relatif sur les deux mains.
    mappings_solidaire, hist_s = optimiser_solidaire(
        pieces_train, ctx, args.graine + 20, args.iterations,
        poids_regularite=args.poids_regularite, verbose=not args.silencieux
    )
    dispositions["poc_solidaire"] = mappings_solidaire
    ecrire_disposition_generation(
        dossier,
        "poc_solidaire",
        nom="poc_solidaire",
        description=(
            "Premier jet solidaire (même doigté relatif transposé), compromis ergonomie + "
            f"régularité (poids {args.poids_regularite:g}) ; graine {args.graine + 20} ; "
            f"tempo {args.tempo_bpm} BPM ; "
            f"pénalité de répétition {ctx.repetition_penalite:g} (sensibilité)"
        ),
        statut="a_tester",
        date=args.date,
        mappings=mappings_solidaire,
        ctx=ctx,
        geometry=args.geometry,
        **_options_regles(args),
    )

    resultats: dict[str, Any] = {
        "parametres": {
            "date": args.date,
            "graine": args.graine,
            "iterations": args.iterations,
            "tempo_bpm": args.tempo_bpm,
            "poids_regularite": args.poids_regularite,
            "repetition_penalite": ctx.repetition_penalite,
            "colonnes_accessibles": args.colonnes_accessibles,
            "inversion_armure": ctx.inversion_armure,
            "pieces_analysees": len(pieces),
            "pieces_entrainement": len(pieces_train),
        },
        "corpus": stats,
        "dispositions": {},
    }
    for nom, mappings in dispositions.items():
        print(f"évaluation de {nom}...", file=sys.stderr)
        resultats["dispositions"][nom] = _evaluer_et_resumer(pieces, mappings, ctx)
    resultats["historiques"] = {
        "poc_libre_G": hist_g_libre,
        "poc_libre_D": hist_d_libre,
        "poc_regulier_G": hist_g_reg,
        "poc_regulier_D": hist_d_reg,
        "poc_solidaire": hist_s,
    }
    resultats["mappings_lisibles"] = {
        nom: resume_mapping_lisible(mappings, ctx)
        for nom, mappings in dispositions.items()
    }
    chemin_resultats = dossier_resultats / f"resultats_poc_{args.date}.json"
    _sortie_json(chemin_resultats, resultats)
    print(f"écrit {chemin_resultats}")
    return 0


def _commande_baseline_utilisateur(args: argparse.Namespace) -> int:
    ctx = _contexte_depuis_args(args)
    colonnes = lire_colonnes_accessibles(args.colonnes_accessibles)
    keymap = lire_keymap_utilisateur(args.keymap)
    mappings, diagnostic = adapter_keymap_utilisateur(keymap, ctx, colonnes)
    description = description_keymap_utilisateur(mappings, ctx, diagnostic)
    nom_fichier = f"baseline_{args.nom}"
    dossier = (
        Path(args.sortie_dir)
        if args.sortie_dir
        else dossier_generation(args.date, nom_fichier)
    )
    chemin, dossier_resultats = ecrire_disposition_generation(
        dossier,
        nom_fichier,
        nom=args.nom,
        description=description,
        statut="baseline",
        date=args.date,
        mappings=mappings,
        ctx=ctx,
        geometry=args.geometry,
        titre=args.titre or f"ErgoCore — {args.nom}",
        **_options_regles(args),
    )
    print(f"écrit {chemin}")
    diagnostic["mapping_lisible"] = resume_mapping_lisible(mappings, ctx)
    diagnostic["parametres"] = {
        "keymap": str(args.keymap),
        "geometry": args.geometry,
        "ergonomie": args.ergonomie,
        "colonnes_accessibles": args.colonnes_accessibles,
    }
    chemin_adaptation = dossier_resultats / f"adaptation_{nom_fichier}_{args.date}.json"
    _sortie_json(chemin_adaptation, diagnostic)
    print(f"écrit {chemin_adaptation}")
    if args.sortie_evaluation:
        pieces, stats = charger_corpus(args.corpus, args.catalogue, ctx)
        resultat = _evaluer_et_resumer(pieces, mappings, ctx)
        resultat["corpus"] = stats
        resultat["parametres"] = {
            "geometry": args.geometry,
            "ergonomie": args.ergonomie,
            "tempo_bpm": args.tempo_bpm,
            "repetition_penalite": ctx.repetition_penalite,
            "colonnes_accessibles": args.colonnes_accessibles,
            "inversion_armure": ctx.inversion_armure,
            "pieces": len(pieces),
            "date": args.date,
        }
        resultat["adaptation_keymap_utilisateur"] = diagnostic
        _sortie_json(args.sortie_evaluation, resultat)
        print(f"écrit {args.sortie_evaluation}")
    return 0


def _contexte_pour_export_keymap(args: argparse.Namespace) -> ContexteMain:
    """Contexte minimal pour lire une disposition ; aucun coût n'est calculé."""
    modele = charger_yaml(args.geometry)
    ergonomie = charger_yaml(args.ergonomie)
    enchainements = ergonomie.get("enchainements")
    if isinstance(enchainements, dict) and enchainements.get("meme_touche_repetee") is None:
        # La valeur n'est pas utilisée par l'export ; on évite seulement que le
        # constructeur refuse le null de config/ergonomie.yaml.
        enchainements = dict(enchainements)
        enchainements["meme_touche_repetee"] = 0.0
        ergonomie = dict(ergonomie)
        ergonomie["enchainements"] = enchainements
    return ContexteMain(
        modele,
        ergonomie,
        lire_colonnes_accessibles(args.colonnes_accessibles),
        repetition_penalite=0.0,
        tempo_bpm=60.0,
    )


def _commande_keymap_firmware(args: argparse.Namespace) -> int:
    ctx = _contexte_pour_export_keymap(args)
    mappings = charger_mapping_disposition(args.disposition, ctx)
    bloc, diagnostic = generer_bloc_keymap_firmware(mappings, ctx)
    diagnostic["disposition"] = str(args.disposition)
    diagnostic["geometry"] = args.geometry
    diagnostic["colonnes_accessibles"] = args.colonnes_accessibles
    if args.sortie:
        sortie = Path(args.sortie)
        sortie.parent.mkdir(parents=True, exist_ok=True)
        sortie.write_text(bloc, encoding="utf-8")
        diagnostic["fichier_keymap"] = str(sortie)
        print(f"écrit {sortie}")
    else:
        sys.stdout.write(bloc)
    if args.sortie_regles and not args.bridge_geometry:
        raise SystemExit("--sortie-regles exige --bridge-geometry")
    if args.bridge_geometry:
        if args.sortie_regles:
            sortie_regles = Path(args.sortie_regles)
        elif args.sortie:
            sortie_regles = _chemin_regles_voisin(args.sortie)
        else:
            raise SystemExit(
                "--bridge-geometry exige --sortie ou --sortie-regles pour écrire les règles"
            )
        _, diagnostic_regles = ecrire_regles_lilycore(
            sortie_regles,
            diagnostic,
            args.bridge_geometry,
            modele_regles=args.modele_regles,
        )
        diagnostic["regles_lilycore"] = diagnostic_regles
        print(f"écrit {sortie_regles}")
    if args.sortie_diagnostic:
        _sortie_json(args.sortie_diagnostic, diagnostic)
        print(f"écrit {args.sortie_diagnostic}")
    return 0


def _commande_regles_lilycore(args: argparse.Namespace) -> int:
    ctx = _contexte_pour_export_keymap(args)
    mappings = charger_mapping_disposition(args.disposition, ctx)
    _, diagnostic_keymap = generer_bloc_keymap_firmware(mappings, ctx)
    texte, diagnostic = generer_regles_lilycore(
        diagnostic_keymap["midi_par_position"],
        charger_geometrie_pont(args.bridge_geometry),
        args.modele_regles,
        source_geometrie=str(args.bridge_geometry),
    )
    diagnostic["disposition"] = str(args.disposition)
    diagnostic["bridge_geometry"] = str(args.bridge_geometry)
    diagnostic["geometry"] = args.geometry
    diagnostic["colonnes_accessibles"] = args.colonnes_accessibles
    if args.sortie:
        sortie = Path(args.sortie)
        sortie.parent.mkdir(parents=True, exist_ok=True)
        sortie.write_text(texte, encoding="utf-8")
        diagnostic["fichier_regles"] = str(sortie)
        print(f"écrit {sortie}")
    else:
        sys.stdout.write(texte)
    if args.sortie_diagnostic:
        _sortie_json(args.sortie_diagnostic, diagnostic)
        print(f"écrit {args.sortie_diagnostic}")
    return 0


def _commande_sensibilite(args: argparse.Namespace) -> int:
    modele = charger_yaml(args.geometry)
    ergonomie = charger_yaml(args.ergonomie)
    colonnes = lire_colonnes_accessibles(args.colonnes_accessibles)
    ctx_reference = ContexteMain(
        modele,
        ergonomie,
        colonnes,
        args.repetition_penalite,
        args.tempo_bpm,
        inversion_armure=args.inversion_armure,
    )
    # Le chargement ne dépend ni du tempo ni de la pénalité de répétition ; on le
    # fait une seule fois, puis on change de contexte pour chaque scénario.
    pieces, stats = charger_corpus(args.corpus, args.catalogue, ctx_reference)
    if args.sortie_dir:
        dossier = Path(args.sortie_dir)
        dossier_resultats = dossier / "resultats"
        dossier_resultats.mkdir(parents=True, exist_ok=True)
    else:
        dossier = Path(args.racine_reports) / "etudes" / f"{args.date}_sensibilite"
        dossier_resultats = dossier
        dossier_resultats.mkdir(parents=True, exist_ok=True)
    toutes = lister_dispositions(args.racine_reports)
    chemins = {
        nom: chemin
        for nom, chemin in toutes.items()
        if nom.startswith("baseline_") or nom.startswith("poc_")
    }
    if not chemins:
        raise ValueError(
            f"aucune disposition baseline_*/poc_* trouvée sous "
            f"{Path(args.racine_reports)}/*/disposition/"
        )
    mappings = {
        nom: charger_mapping_disposition(chemin, ctx_reference)
        for nom, chemin in chemins.items()
    }
    regularites = {
        nom: metriques_regularite(mapping, ctx_reference)
        for nom, mapping in mappings.items()
    }
    tempos = [float(v) for v in args.tempos.split(",") if v.strip()]
    repetitions = [float(v) for v in args.repetitions.split(",") if v.strip()]

    scenarios: dict[str, Any] = {}

    def enregistrer(nom_scenario: str, ctx: ContexteMain) -> None:
        print(f"scénario {nom_scenario}...", file=sys.stderr)
        bloc = {"tempo_bpm": ctx.tempo_bpm, "repetition_penalite": ctx.repetition_penalite,
                "dispositions": {}}
        for nom, mapping in mappings.items():
            evaluation = evaluer_disposition(pieces, mapping, ctx)
            bloc["dispositions"][nom] = {
                "global_pondere": evaluation["global_pondere"],
                "brut": {
                    cle: valeur
                    for cle, valeur in evaluation["brut"].items()
                    if cle != "doigts_notes"
                },
            }
        scenarios[nom_scenario] = bloc

    # Scénario de référence et sensibilité à la répétition (au tempo de référence).
    for rep in repetitions:
        ctx = ContexteMain(
            modele,
            ergonomie,
            colonnes,
            rep,
            args.tempo_bpm,
            inversion_armure=args.inversion_armure,
        )
        enregistrer(f"tempo_{args.tempo_bpm:g}_repetition_{rep:g}", ctx)
    # Sensibilité au tempo (avec la pénalité de répétition de référence).
    for tempo in tempos:
        if abs(tempo - args.tempo_bpm) < 1e-9:
            continue
        rep = args.repetition_penalite if args.repetition_penalite is not None else repetitions[0]
        ctx = ContexteMain(
            modele,
            ergonomie,
            colonnes,
            rep,
            tempo,
            inversion_armure=args.inversion_armure,
        )
        enregistrer(f"tempo_{tempo:g}_repetition_{rep:g}", ctx)

    resultat = {
        "parametres": {
            "date": args.date,
            "geometry": args.geometry,
            "ergonomie": args.ergonomie,
            "colonnes_accessibles": args.colonnes_accessibles,
            "inversion_armure": args.inversion_armure,
            "tempo_reference": args.tempo_bpm,
            "repetition_reference": args.repetition_penalite,
            "tempos": tempos,
            "repetitions": repetitions,
            "pieces": len(pieces),
        },
        "corpus": stats,
        "regularites": regularites,
        "scenarios": scenarios,
    }
    sortie = args.sortie_json or str(dossier_resultats / f"sensibilite_{args.date}.json")
    _sortie_json(sortie, resultat)
    print(f"écrit {sortie}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.commande == "baselines":
        return _commande_baselines(args)
    if args.commande == "optimiser":
        return _commande_optimiser(args)
    if args.commande == "evaluer":
        return _commande_evaluer(args)
    if args.commande == "poc":
        return _commande_poc(args)
    if args.commande == "sensibilite":
        return _commande_sensibilite(args)
    if args.commande == "baseline-utilisateur":
        return _commande_baseline_utilisateur(args)
    if args.commande == "keymap-firmware":
        return _commande_keymap_firmware(args)
    if args.commande == "regles-lilycore":
        return _commande_regles_lilycore(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
