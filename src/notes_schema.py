"""Schéma commun des notes converties (voir docs/adr/0001-representation-des-notes.md)."""
from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path

FIELDS = [
    "piece_id",
    "mesure",
    "debut",
    "duree",
    "midi",
    "orthographe",
    "armure",
    "portee",
    "voix",
    "main",
    "main_origine",
    "ornement",
]


def as_fraction(value) -> str:
    """Écrit une durée en fraction exacte de noire (ex. 0.25 -> 1/4).

    Les nombres décimaux produits par certains encodages (ex.
    ``0.3333333333333333`` pour un triolet) sont ramenés à la fraction
    musicale simple la plus proche (``1/3``) pour que deux sources d'une même
    pièce se comparent exactement.
    """
    if value is None:
        return ""
    text = str(value).strip()
    if text == "" or text.lower() in {"nan", "none"}:
        return ""
    try:
        fraction = Fraction(text)
    except (ValueError, ZeroDivisionError):
        return text
    if ("." in text or "e" in text.lower()) and fraction.denominator > 1:
        fraction = fraction.limit_denominator(100000)
    return str(fraction)


def parse_fraction(value):
    try:
        return Fraction(str(value).strip())
    except (ValueError, ZeroDivisionError):
        return None


def merge_tied_rows(rows) -> list[dict[str, str]]:
    """Fusionne les notes liées en une seule note tenue (ADR 0001).

    Les convertisseurs marquent temporairement une note de début de liaison
    avec ``_tie_start`` et une note de continuation avec ``_tie_end``. Deux
    notes ne sont fusionnées que si elles ont la même portée, la même voix, la
    même hauteur et si la continuation commence exactement à la fin de la note
    précédente. La durée de la note de départ est allongée, la continuation est
    supprimée.
    """
    def onset(row):
        value = parse_fraction(row.get("debut"))
        return value if value is not None else Fraction(0)

    def duration(row):
        value = parse_fraction(row.get("duree"))
        return value if value is not None else Fraction(0)

    def sort_key(row):
        try:
            midi = int(row.get("midi", 0) or 0)
        except ValueError:
            midi = 0
        return (
            onset(row),
            str(row.get("portee", "")),
            str(row.get("voix", "")),
            midi,
        )

    ordered = sorted((dict(row) for row in rows), key=sort_key)
    result = []
    open_ties = {}
    for row in ordered:
        tie_start = bool(row.pop("_tie_start", False))
        tie_end = bool(row.pop("_tie_end", False))
        key = (
            str(row.get("portee", "")),
            str(row.get("voix", "")),
            str(row.get("midi", "")),
        )
        previous_index = open_ties.get(key)
        if tie_end and previous_index is not None:
            previous = result[previous_index]
            if onset(row) == onset(previous) + duration(previous):
                previous["duree"] = as_fraction(duration(previous) + duration(row))
                if tie_start:
                    open_ties[key] = previous_index
                else:
                    open_ties.pop(key, None)
                continue
        result.append(row)
        if tie_start:
            open_ties[key] = len(result) - 1
    return result


def write_rows(path, rows) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in FIELDS})


def main_for_staff(staff: str) -> tuple[str, str]:
    """Associe une portée à une main. Retourne (main, origine)."""
    staff = str(staff or "").strip()
    if staff == "1":
        return "D", "source"
    if staff == "2":
        return "G", "source"
    return "inconnue", "estimee"


def note_name(step: str, alter: int, octave: int) -> str:
    """Nom scientifique avec orthographe conservée : Bb4, F#5, C##4."""
    if alter > 0:
        accidental = "#" * alter
    elif alter < 0:
        accidental = "b" * (-alter)
    else:
        accidental = ""
    return f"{step.upper()}{accidental}{octave}"


def midi_pitch(step: str, alter: int, octave: int) -> int:
    semitones = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    return 12 * (octave + 1) + semitones[step.upper()] + alter
