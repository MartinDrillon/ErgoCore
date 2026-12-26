#!/usr/bin/env python3
"""Génération du fichier ``regles.txt`` de LilyCore depuis une disposition.

LilyCore associe chaque hauteur d'une partition à un symbole affiché sous la
portée. Ce module traduit une disposition ErgoCore en règles prêtes à copier
dans ``lilycore/regles.txt`` :

1. la disposition fournit, pour chaque position du keymap firmware, une note
   MIDI (convention firmware : ``do4 = MIDI 60``) ;
2. la table ``config/geometry.yaml`` du pont ``bridge-`` associe chaque
   position Clavicore à une touche du clavier bureautique (``bepo_label``) ;
3. les libellés des touches spéciales sont remplacés par les symboles de
   LilyCore, et deux cas particuliers sont traités : l'apostrophe devient
   ``❜`` et le second ``w`` devient ``Ϟ`` ;
4. les notes communes aux deux mains reçoivent une règle générique (main
   gauche) et des règles par clef : ``ClefFa`` pour la main gauche, ``ClefSol``
   pour la main droite.

Les positions non atteignables depuis le clavier bureautique (rangée non
présente dans le pont, pouce extrême ignoré, touche de bascule ``ç``) ne
produisent aucune règle : LilyCore affiche alors son symbole de repli.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from geometrie import charger_yaml

MIDI_MIN = 36
MIDI_MAX = 84
MIDI_PLAUSIBLE_MIN = 0
MIDI_PLAUSIBLE_MAX = 127

# Noms français en notation scientifique LilyCore : do4 = MIDI 60.
NOTES_FR = ["do", "do#", "ré", "ré#", "mi", "fa", "fa#", "sol", "sol#", "la", "la#", "si"]

# Libellés du pont -> symboles affichés dans les paroles.
SYMBOLES_LIBELLES = {
    "TAB": "↹",
    "LAlt": "⥢",
    "LCtrl": "⥒",
    "Lower": "⥘",
    "LShift": "⥣",
    "BspcG": "⥥",
    "BspcD": "⥕",
    "Espace": "⥎",
    "RShift": "⥓",
    "RAlt": "⥤",
    ",": "❟",
    "'": "❜",
    "’": "❜",
}

# Deux touches du pont portent le libellé « w » ; la seconde (dans l'ordre des
# positions Clavicore) affiche Ϟ pour la distinguer dans les paroles.
LIBELLE_DOUBLE = "w"
SYMBOLE_SECOND = "Ϟ"

# Lignes fixes reprises quand aucun modèle LilyCore n'est fourni.
LIGNES_FIXES_DEFAUT = [
    "groupe_debut = (",
    "groupe_fin   = )",
    "ordre_groupe = grave_aigu",
    "repli        = ✕",
    "",
    "ornement.trill = +1 | 0 +1 0",
    "ornement.prall = +1 | 0 +1 0",
]

_RE_NOTE_FR = re.compile(
    r"^(do|re|mi|fa|sol|la|si)(#{1,2}|b{1,2})?\s*(-?\d+)$", re.IGNORECASE
)


def nom_lilycore(midi: int) -> str:
    """Nom français scientifique d'une note MIDI (60 -> ``do4``)."""
    if not isinstance(midi, int) or not MIDI_PLAUSIBLE_MIN <= midi <= MIDI_PLAUSIBLE_MAX:
        raise ValueError(
            f"note MIDI hors de la plage {MIDI_PLAUSIBLE_MIN}..{MIDI_PLAUSIBLE_MAX} : {midi!r}"
        )
    return f"{NOTES_FR[midi % 12]}{midi // 12 - 1}"


def _sans_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def _est_cle_de_note(cle: str) -> bool:
    """Vrai pour une clé de hauteur générique ou de règle par clef."""
    texte = cle.strip()
    if texte[:4].lower() == "clef":
        return True
    return bool(_RE_NOTE_FR.match(_sans_accents(texte).lower()))


def charger_geometrie_pont(chemin: str | Path) -> list[dict[str, Any]]:
    """Lit la table ``geometry.yaml`` du pont et normalise ses touches.

    Renvoie une liste triée par position Clavicore, chaque entrée contenant
    ``clavicore_pos``, ``bepo_label``, ``role`` et ``hand``.
    """
    donnees = charger_yaml(chemin)
    cles_brutes = donnees.get("keys")
    if not isinstance(cles_brutes, list) or not cles_brutes:
        raise ValueError(f"{chemin}: liste « keys » absente ou vide")
    cles: list[dict[str, Any]] = []
    for index, brute in enumerate(cles_brutes):
        if not isinstance(brute, dict):
            raise ValueError(f"{chemin}: touche {index} invalide")
        for champ in ("clavicore_pos", "bepo_label", "role", "hand"):
            if champ not in brute:
                raise ValueError(f"{chemin}: touche {index} sans {champ}")
        position = brute["clavicore_pos"]
        if isinstance(position, bool) or not isinstance(position, int):
            raise ValueError(f"{chemin}: clavicore_pos invalide : {position!r}")
        main = str(brute["hand"])
        if main not in ("left", "right"):
            raise ValueError(f"{chemin}: hand invalide pour la position {position} : {main!r}")
        cles.append(
            {
                "clavicore_pos": position,
                "bepo_label": str(brute["bepo_label"]),
                "role": str(brute["role"]),
                "hand": main,
            }
        )
    cles.sort(key=lambda touche: touche["clavicore_pos"])
    return cles


def symboles_des_touches(cles_pont: list[dict[str, Any]]) -> dict[int, str]:
    """Associe chaque position Clavicore jouable à son symbole LilyCore.

    Seules les touches de rôle ``play`` sont retenues : la touche de bascule du
    mode musique (``ç``) ne joue aucune note et n'apparaît donc pas.
    """
    occurrences: Counter[str] = Counter()
    symboles: dict[int, str] = {}
    for touche in sorted(cles_pont, key=lambda t: t["clavicore_pos"]):
        if touche["role"] != "play":
            continue
        libelle = touche["bepo_label"]
        if libelle == LIBELLE_DOUBLE:
            rang = occurrences[libelle]
            occurrences[libelle] += 1
            symbole = libelle if rang == 0 else SYMBOLE_SECOND
        else:
            symbole = SYMBOLES_LIBELLES.get(libelle, libelle)
        symboles[touche["clavicore_pos"]] = symbole
    return symboles


def lignes_fixes_modele(chemin: str | Path) -> list[str]:
    """Extrait d'un ``regles.txt`` existant les lignes fixes (hors notes)."""
    texte = Path(chemin).read_text(encoding="utf-8-sig")
    lignes: list[str] = []
    for brute in texte.splitlines():
        ligne = brute.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, _ = ligne.split("=", 1)
        if _est_cle_de_note(cle):
            continue
        lignes.append(brute.rstrip())
    if not lignes:
        raise ValueError(f"{chemin}: aucune ligne fixe (paramètres ou ornements) trouvée")
    return lignes


def _valeur_regle(symbole: str) -> str:
    if any(caractere.isspace() for caractere in symbole):
        return f'"{symbole}"'
    return symbole


def _symboles_par_main(
    midi_par_position: dict[int | str, int],
    cles_pont: list[dict[str, Any]],
) -> tuple[dict[str, dict[int, str]], list[int]]:
    """Regroupe les symboles jouables par main et note MIDI."""
    midi_normalise = {int(position): int(midi) for position, midi in midi_par_position.items()}
    symboles = symboles_des_touches(cles_pont)
    main_par_position = {
        touche["clavicore_pos"]: touche["hand"]
        for touche in cles_pont
        if touche["role"] == "play"
    }

    symboles_par_main: dict[str, dict[int, str]] = {"left": {}, "right": {}}
    positions_hors_keymap: list[int] = []
    for position, symbole in sorted(symboles.items()):
        if position not in midi_normalise:
            positions_hors_keymap.append(position)
            continue
        midi = midi_normalise[position]
        if not MIDI_PLAUSIBLE_MIN <= midi <= MIDI_PLAUSIBLE_MAX:
            raise ValueError(
                f"note MIDI {midi} hors de la plage "
                f"{MIDI_PLAUSIBLE_MIN}..{MIDI_PLAUSIBLE_MAX} à la position {position}"
            )
        main = main_par_position[position]
        deja = symboles_par_main[main].get(midi)
        if deja is not None and deja != symbole:
            raise ValueError(
                f"deux touches de la main {main} donnent deux symboles différents "
                f"({deja!r}, {symbole!r}) pour la note {nom_lilycore(midi)}"
            )
        symboles_par_main[main][midi] = symbole
    return symboles_par_main, positions_hors_keymap


def generer_section_notes_lilycore(
    midi_par_position: dict[int | str, int],
    cles_pont: list[dict[str, Any]],
    *,
    source_geometrie: str = "",
    midi_min: int = MIDI_MIN,
    midi_max: int = MIDI_MAX,
) -> tuple[str, dict[str, Any]]:
    """Construit uniquement la section des règles de notes (sans lignes fixes).

    Cette section est destinée à être insérée entre les balises
    ``# ERGOCORE_REGLES_BEGIN`` et ``# ERGOCORE_REGLES_END`` d'un
    ``regles.txt`` existant, afin de conserver ses commentaires et paramètres.
    ``midi_min``/``midi_max`` bornent la liste chromatique parcourue (par défaut
    la plage standard 36..84 ; les dispositions étendues peuvent dépasser).
    """
    if midi_min > midi_max:
        raise ValueError(f"plage MIDI invalide : {midi_min}..{midi_max}")
    symboles_par_main, positions_hors_keymap = _symboles_par_main(
        midi_par_position, cles_pont
    )
    lignes: list[str] = [
        "# Notes (règle générique ; main gauche par défaut si la note est sur les deux mains)."
    ]
    notes_ecrites = 0
    regles_clef: list[str] = []
    for midi in range(midi_min, midi_max + 1):
        gauche = symboles_par_main["left"].get(midi)
        droite = symboles_par_main["right"].get(midi)
        if gauche is None and droite is None:
            continue
        generique = gauche if gauche is not None else droite
        lignes.append(f"{nom_lilycore(midi):8} = {_valeur_regle(generique)}")
        notes_ecrites += 1
        if gauche is not None and droite is not None:
            regles_clef.append(
                f"ClefFa {nom_lilycore(midi):8} = {_valeur_regle(gauche)}"
            )
            regles_clef.append(
                f"ClefSol {nom_lilycore(midi):8} = {_valeur_regle(droite)}"
            )

    if regles_clef:
        lignes.append("")
        lignes.append("# Règles par clef : ClefFa = main gauche, ClefSol = main droite.")
        lignes.extend(regles_clef)

    notes_sans_symbole = (midi_max - midi_min + 1) - notes_ecrites
    diagnostic = {
        "notes_ecrites": notes_ecrites,
        "regles_clef": len(regles_clef) // 2,
        "notes_sans_symbole": notes_sans_symbole,
        "midi_min": midi_min,
        "midi_max": midi_max,
        "positions_pont_hors_keymap": positions_hors_keymap,
        "source_geometrie": source_geometrie or None,
    }
    return "\n".join(lignes) + "\n", diagnostic


def generer_regles_lilycore(
    midi_par_position: dict[int | str, int],
    cles_pont: list[dict[str, Any]],
    modele_regles: str | Path | None = None,
    *,
    source_geometrie: str = "",
    midi_min: int = MIDI_MIN,
    midi_max: int = MIDI_MAX,
) -> tuple[str, dict[str, Any]]:
    """Construit le contenu complet d'un ``regles.txt`` LilyCore et son diagnostic.

    ``midi_par_position`` provient de l'export keymap firmware (positions
    d'origine ou chaînes issues d'un JSON relu). Les notes sans touche jouable
    du clavier bureautique sont omises pour laisser le repli LilyCore agir.
    """
    lignes_fixes = (
        lignes_fixes_modele(modele_regles)
        if modele_regles is not None
        else list(LIGNES_FIXES_DEFAUT)
    )
    section, diagnostic = generer_section_notes_lilycore(
        midi_par_position,
        cles_pont,
        source_geometrie=source_geometrie,
        midi_min=midi_min,
        midi_max=midi_max,
    )

    lignes: list[str] = [
        "# Fichier regles.txt pour LilyCore — généré par ErgoCore.",
        "# Convention d'octave : do4 = MIDI 60 (même convention que le keymap firmware).",
        "# Les notes sans touche atteignable depuis le clavier bureautique sont absentes :",
        "# LilyCore utilise son symbole de repli.",
        "",
        *lignes_fixes,
        "",
    ]
    diagnostic["modele_regles"] = str(modele_regles) if modele_regles is not None else None
    return "\n".join(lignes) + "\n" + section, diagnostic
