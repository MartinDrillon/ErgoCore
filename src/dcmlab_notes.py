"""Conversion des tables notes.tsv de DCMLab vers le schéma ErgoCore."""
from __future__ import annotations

import csv
import re
from pathlib import Path

from notes_schema import as_fraction, main_for_staff, merge_tied_rows, parse_fraction


def keysig_from_text(text) -> int | None:
    """Lit '1: -1' ou '-1' et retourne le nombre d'altérations (bémols négatifs)."""
    if text is None:
        return None
    text = str(text).strip()
    if not text or text.lower() in {"nan", "none"}:
        return None
    match = re.search(r":\s*(-?\d+)", text) or re.search(r"(-?\d+)", text)
    return int(match.group(1)) if match else None


def load_metadata(path) -> dict[str, dict[str, str]]:
    """Charge metadata.tsv ; indexe par la colonne 'piece'."""
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        return {row["piece"]: row for row in reader if row.get("piece")}


def convert_dcmlab(notes_path, piece_id: str, keysig: int | None = None,
                   metadata_row: dict[str, str] | None = None) -> list[dict[str, str]]:
    notes_path = Path(notes_path)
    if keysig is None and metadata_row:
        keysig = keysig_from_text(metadata_row.get("KeySig"))
    rows = []
    with notes_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for record in reader:
            midi_text = str(record.get("midi", "")).strip()
            if not midi_text:
                continue
            staff = str(record.get("staff", "")).strip()
            main, origin = main_for_staff(staff)
            tied = str(record.get("tied", "")).strip()
            duration_text = as_fraction(record.get("duration_qb", ""))
            duration_value = parse_fraction(duration_text)
            is_grace = duration_value is not None and duration_value == 0
            # Convention DCMLab : 1 = début de liaison, -1 = fin, 0 = note
            # intermédiaire d'une chaîne de liaisons (à la fois fin de la note
            # précédente et début de la suivante).
            tie_start = tied in {"1", "0"}
            tie_end = tied in {"-1", "0"}
            rows.append({
                "piece_id": piece_id,
                "mesure": str(record.get("mn", "")).strip(),
                "debut": as_fraction(record.get("quarterbeats", "")),
                "duree": duration_text,
                "midi": str(int(float(midi_text))),
                "orthographe": str(record.get("name", "")).strip(),
                "armure": "" if keysig is None else str(keysig),
                "portee": staff,
                "voix": str(record.get("voice", "")).strip(),
                "main": main,
                "main_origine": origin,
                "ornement": "note_de_grace" if is_grace else "non",
                "_tie_start": tie_start,
                "_tie_end": tie_end,
            })
    return merge_tied_rows(rows)
