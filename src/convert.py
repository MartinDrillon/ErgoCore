#!/usr/bin/env python3
"""Point d'entrée de conversion vers le schéma de notes ErgoCore.

Exemples :
  python src/convert.py dcmlab --notes notes/00_allemande.notes.tsv --out corpus/processed/x.csv --piece-id couperin_00_allemande --keysig -1
  python src/convert.py kern --input L001K514.krn --out corpus/processed/scarlatti_k514.csv --piece-id scarlatti_k514
  python src/convert.py musicxml --input piece.mxl --out corpus/processed/piece.csv --piece-id piece
  python src/convert.py lilypond --input piece.ly --out corpus/processed/piece.csv --piece-id piece --movement 1
  python src/convert.py mscx --input piece.mscz --out corpus/processed/piece.csv --piece-id piece
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dcmlab_notes import convert_dcmlab, keysig_from_text, load_metadata
from kern_notes import convert_kern_file
from lilypond_notes import convert_lilypond_file
from mscx_notes import convert_mscx
from musicxml_notes import convert_musicxml
from notes_schema import write_rows


def cmd_dcmlab(args) -> int:
    metadata_row = None
    if args.metadata:
        metadata = load_metadata(args.metadata)
        stem = Path(args.notes).name.replace(".notes.tsv", "")
        metadata_row = metadata.get(args.piece_id) or metadata.get(stem)
    rows = convert_dcmlab(args.notes, args.piece_id, keysig=args.keysig, metadata_row=metadata_row)
    write_rows(args.out, rows)
    print(f"{args.out}: {len(rows)} notes")
    return 0


def cmd_dcmlab_batch(args) -> int:
    metadata = load_metadata(args.metadata) if args.metadata else {}
    notes_dir = Path(args.notes_dir)
    out_dir = Path(args.out_dir)
    count = 0
    for notes_path in sorted(notes_dir.glob("*.notes.tsv")):
        stem = notes_path.name.replace(".notes.tsv", "")
        metadata_row = metadata.get(stem)
        piece_id = f"{args.prefix}{stem}" if args.prefix else stem
        keysig = keysig_from_text(metadata_row.get("KeySig")) if metadata_row else None
        rows = convert_dcmlab(notes_path, piece_id, keysig=keysig, metadata_row=metadata_row)
        write_rows(out_dir / f"{piece_id}.csv", rows)
        count += 1
        print(f"{piece_id}: {len(rows)} notes")
    print(f"{count} pièces converties")
    return 0


def cmd_kern(args) -> int:
    rows = convert_kern_file(args.input, args.piece_id)
    write_rows(args.out, rows)
    print(f"{args.out}: {len(rows)} notes")
    return 0


def cmd_musicxml(args) -> int:
    rows = convert_musicxml(
        args.input,
        args.piece_id,
        keysig_override=args.keysig,
        ignore_parts=args.ignore_parts,
        movement=args.movement,
    )
    write_rows(args.out, rows)
    print(f"{args.out}: {len(rows)} notes")
    return 0


def cmd_lilypond(args) -> int:
    rows = convert_lilypond_file(
        args.input,
        args.piece_id,
        language=args.language,
        movement=args.movement,
        global_file=args.global_file,
    )
    if not rows:
        print(f"ERREUR {args.input}: aucune note convertie", file=sys.stderr)
        return 1
    write_rows(args.out, rows)
    print(f"{args.out}: {len(rows)} notes")
    return 0


def cmd_mscx(args) -> int:
    rows = convert_mscx(args.input, args.piece_id, keysig_override=args.keysig)
    write_rows(args.out, rows)
    print(f"{args.out}: {len(rows)} notes")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("dcmlab", help="Convertir un fichier notes.tsv DCMLab")
    p.add_argument("--notes", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--piece-id", required=True)
    p.add_argument("--keysig", type=int, default=None)
    p.add_argument("--metadata", default=None)
    p.set_defaults(func=cmd_dcmlab)

    p = sub.add_parser("dcmlab-batch", help="Convertir un dossier notes.tsv DCMLab")
    p.add_argument("--metadata", required=True)
    p.add_argument("--notes-dir", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--prefix", default="")
    p.set_defaults(func=cmd_dcmlab_batch)

    p = sub.add_parser("kern", help="Convertir un fichier **kern")
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--piece-id", required=True)
    p.set_defaults(func=cmd_kern)

    p = sub.add_parser("musicxml", help="Convertir un fichier MusicXML ou MXL")
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--piece-id", required=True)
    p.add_argument("--keysig", type=int, default=None)
    p.add_argument("--ignore-part", action="append", default=[], dest="ignore_parts",
                   help="identifiant de partie MusicXML à ignorer (répétable)")
    p.add_argument("--movement", type=int, default=None,
                   help="numéro de mouvement (1-based) lorsque la numérotation des mesures repart à 1")
    p.set_defaults(func=cmd_musicxml)

    p = sub.add_parser("lilypond", help="Convertir un fichier LilyPond (.ly)")
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--piece-id", required=True)
    p.add_argument("--language",
                   choices=("italiano", "catalan", "english", "nederlands", "deutsch"),
                   default=None,
                   help="langue de noms de notes (détectée automatiquement par défaut)")
    p.add_argument("--movement", type=int, default=None,
                   help="numéro de bloc \\score (1-based) pour un fichier multi-mouvements")
    p.add_argument("--global-file", default=None,
                   help="fichier global.ily à charger comme définition de \\global (sinon sibling global.ily)")
    p.set_defaults(func=cmd_lilypond)

    p = sub.add_parser("mscx", help="Convertir un fichier MuseScore (.mscx ou .mscz)")
    p.add_argument("--input", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--piece-id", required=True)
    p.add_argument("--keysig", type=int, default=None)
    p.set_defaults(func=cmd_mscx)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
