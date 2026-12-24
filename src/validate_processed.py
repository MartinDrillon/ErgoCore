#!/usr/bin/env python3
"""Contrôle des fichiers de notes convertis (corpus/processed/*.csv)."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from notes_schema import FIELDS, parse_fraction


def validate_file(path) -> tuple[list[str], dict]:
    errors = []
    rows = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FIELDS:
            errors.append(f"en-tête inattendu : {reader.fieldnames}")
        for line_no, row in enumerate(reader, start=2):
            try:
                midi = int(row.get("midi", ""))
            except ValueError:
                errors.append(f"ligne {line_no} : midi invalide {row.get('midi')!r}")
                continue
            if not 0 <= midi <= 127:
                errors.append(f"ligne {line_no} : midi hors plage {midi}")
            for field in ("debut", "duree"):
                if row.get(field) and parse_fraction(row.get(field)) is None:
                    errors.append(f"ligne {line_no} : {field} invalide {row.get(field)!r}")
            rows.append(row)
        if not rows:
            errors.append("fichier vide : 0 note")
    summary = {
        "file": str(path),
        "notes": len(rows),
        "midi_min": min((int(r["midi"]) for r in rows), default=None),
        "midi_max": max((int(r["midi"]) for r in rows), default=None),
        "hors_4_octaves": sum(1 for r in rows if not 36 <= int(r["midi"]) <= 84),
        "hors_5_octaves": sum(1 for r in rows if not 29 <= int(r["midi"]) <= 89),
        "mains_inconnues": sum(1 for r in rows if r.get("main") == "inconnue"),
        "erreurs": errors,
    }
    return errors, summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", help="fichiers CSV ou dossiers")
    args = parser.parse_args(argv)
    paths = []
    for item in args.paths:
        path = Path(item)
        if path.is_dir():
            paths.extend(sorted(path.glob("*.csv")))
        else:
            paths.append(path)
    failures = 0
    for path in paths:
        errors, summary = validate_file(path)
        print(
            f"{summary['file']}: {summary['notes']} notes, "
            f"MIDI {summary['midi_min']}-{summary['midi_max']}, "
            f"hors 4 oct. {summary['hors_4_octaves']}, "
            f"hors 5 oct. {summary['hors_5_octaves']}, "
            f"main inconnue {summary['mains_inconnues']}"
        )
        for error in errors:
            print(f"  ERREUR: {error}")
        failures += len(errors)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
