#!/usr/bin/env python3
"""Empreintes SHA-256 des originaux de corpus/raw/ (jamais modifiés).

  python src/manifest.py build
  python src/manifest.py add local/nouveau_depot
  python src/manifest.py verify
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(raw_dir: Path, manifest_path: Path) -> int:
    lines = []
    for path in sorted(p for p in raw_dir.rglob("*") if p.is_file()):
        relative = path.relative_to(raw_dir).as_posix()
        lines.append(f"{sha256_file(path)}  {relative}")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    print(f"{manifest_path}: {len(lines)} fichiers")
    return 0


def _read_entries(manifest_path: Path) -> dict[str, str] | None:
    entries: dict[str, str] = {}
    if not manifest_path.exists():
        print(f"manifeste introuvable : {manifest_path}")
        return None
    for line_no, line in enumerate(
        manifest_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            expected, relative = line.split("  ", 1)
        except ValueError:
            print(f"ligne {line_no} illisible")
            return None
        if relative in entries:
            print(f"ligne {line_no} : chemin déjà présent dans le manifeste : {relative}")
            return None
        entries[relative] = expected
    return entries


def add(raw_dir: Path, manifest_path: Path, paths: list[str]) -> int:
    """Ajoute des empreintes sans réécrire les lignes existantes.

    Refuse tout le lot si un fichier déjà empreinté a changé ou si un chemin
    sort de --raw-dir. Les fichiers déjà présents avec la même empreinte sont
    ignorés, ce qui rend la commande idempotente.
    """
    entries = _read_entries(manifest_path)
    if entries is None:
        return 1
    raw_root = raw_dir.resolve()
    files: set[Path] = set()
    for item in paths:
        candidate = Path(item)
        if not candidate.is_absolute():
            candidate = raw_root / candidate
        candidate = candidate.resolve()
        try:
            candidate.relative_to(raw_root)
        except ValueError:
            print(f"chemin hors du dossier des originaux : {item}")
            return 1
        if candidate.is_file():
            files.add(candidate)
        elif candidate.is_dir():
            files.update(p for p in candidate.rglob("*") if p.is_file())
        else:
            print(f"chemin introuvable : {item}")
            return 1
    added: list[str] = []
    skipped = 0
    for path in sorted(files):
        relative = path.relative_to(raw_root).as_posix()
        digest = sha256_file(path)
        if relative in entries:
            if entries[relative] != digest:
                print(f"ANOMALIE: empreinte différente pour {relative}")
                return 1
            skipped += 1
            continue
        added.append(f"{digest}  {relative}")
    if added:
        existing = manifest_path.read_text(encoding="utf-8")
        prefix = "" if not existing or existing.endswith("\n") else "\n"
        with manifest_path.open("a", encoding="utf-8") as handle:
            handle.write(prefix + "\n".join(added) + "\n")
    print(f"{manifest_path}: {len(added)} fichiers ajoutés, {skipped} déjà présents")
    return 0


def verify(raw_dir: Path, manifest_path: Path) -> int:
    if not manifest_path.exists():
        print(f"manifeste introuvable : {manifest_path}")
        return 1
    failures = 0
    checked = 0
    for line_no, line in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            expected, relative = line.split("  ", 1)
        except ValueError:
            print(f"ligne {line_no} illisible")
            failures += 1
            continue
        target = raw_dir / relative
        if not target.is_file():
            print(f"MANQUANT: {relative}")
            failures += 1
            continue
        actual = sha256_file(target)
        checked += 1
        if actual != expected:
            print(f"MODIFIÉ: {relative}")
            failures += 1
    print(f"{checked} fichiers vérifiés, {failures} anomalies")
    return 1 if failures else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "add", "verify"):
        p = sub.add_parser(name)
        p.add_argument("--raw-dir", default="corpus/raw")
        p.add_argument("--manifest", default="corpus/manifest.sha256")
        if name == "add":
            p.add_argument("paths", nargs="+", help="fichiers ou dossiers relatifs à --raw-dir")
    args = parser.parse_args(argv)
    raw_dir = Path(args.raw_dir)
    manifest_path = Path(args.manifest)
    if not raw_dir.is_dir():
        print(f"dossier introuvable : {raw_dir}")
        return 1
    if args.command == "build":
        return build(raw_dir, manifest_path)
    if args.command == "add":
        return add(raw_dir, manifest_path, args.paths)
    return verify(raw_dir, manifest_path)


if __name__ == "__main__":
    sys.exit(main())
