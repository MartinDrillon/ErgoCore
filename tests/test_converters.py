"""Tests des convertisseurs sur de petits extraits dont le résultat est connu."""
from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dcmlab_notes import convert_dcmlab, keysig_from_text, load_metadata  # noqa: E402
from kern_notes import convert_kern  # noqa: E402
from musicxml_notes import convert_musicxml  # noqa: E402
from notes_schema import FIELDS, as_fraction, write_rows  # noqa: E402


DCMLAB_HEADER = (
    "mc\tmn\tquarterbeats\tquarterbeats_all_endings\tduration_qb\tmc_onset\tmn_onset\t"
    "timesig\tstaff\tvoice\tduration\tnominal_duration\tscalar\ttied\ttpc\tmidi\tname\toctave\tchord_id\n"
)
DCMLAB_ROWS = (
    "1\t0\t0\t0\t0.25\t0\t0\t4/4\t1\t1\t1/16\t1/16\t1\t\t3\t69\tA4\t4\t0\n"
    "1\t0\t1/4\t1/4\t0.5\t1/16\t1/16\t4/4\t2\t1\t1/8\t1/8\t1\t1\t-1\t65\tF4\t4\t1\n"
)

KERN = """!!!COM: Test
**kern\t**kern
*staff2\t*staff1
*k[b-]\t*k[b-]
*M4/4\t*M4/4
=1\t=1
2C\t8r
.\t8cc
=2\t=2
4r\t4g
*-\t*-
"""

MUSICXML = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise>
  <part-list><score-part id="P1"><part-name>Test</part-name></score-part></part-list>
  <part id="P1">
    <measure number="1">
      <attributes>
        <divisions>4</divisions>
        <key><fifths>-1</fifths></key>
        <time><beats>4</beats><beat-type>4</beat-type></time>
        <staves>2</staves>
      </attributes>
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><staff>1</staff></note>
      <note><pitch><step>B</step><alter>-1</alter><octave>4</octave></pitch><duration>8</duration><voice>1</voice><staff>1</staff></note>
      <backup><duration>12</duration></backup>
      <note><pitch><step>C</step><octave>3</octave></pitch><duration>4</duration><voice>2</voice><staff>2</staff></note>
    </measure>
  </part>
</score-partwise>
"""


class ConverterTests(unittest.TestCase):
    def test_fractions(self):
        self.assertEqual(as_fraction("0.25"), "1/4")
        self.assertEqual(as_fraction("1.0"), "1")
        self.assertEqual(as_fraction("3/2"), "3/2")

    def test_keysig_and_metadata(self):
        self.assertEqual(keysig_from_text("1: -2"), -2)
        self.assertEqual(keysig_from_text("1: 3"), 3)
        with tempfile.TemporaryDirectory() as tmp:
            meta = Path(tmp) / "metadata.tsv"
            meta.write_text("piece\tKeySig\tcomposer\nx\t1: -2\tTest\n", encoding="utf-8")
            loaded = load_metadata(meta)
            self.assertEqual(loaded["x"]["KeySig"], "1: -2")

    def test_dcmlab(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / "x.notes.tsv"
            notes.write_text(DCMLAB_HEADER + DCMLAB_ROWS, encoding="utf-8")
            rows = convert_dcmlab(notes, "piece_x", keysig=-1)
        self.assertEqual(len(rows), 2)
        first, second = rows
        self.assertEqual(first["debut"], "0")
        self.assertEqual(first["duree"], "1/4")
        self.assertEqual(first["midi"], "69")
        self.assertEqual(first["orthographe"], "A4")
        self.assertEqual(first["main"], "D")
        self.assertEqual(first["main_origine"], "source")
        self.assertEqual(first["armure"], "-1")
        self.assertEqual(second["debut"], "1/4")
        self.assertEqual(second["duree"], "1/2")
        self.assertEqual(second["main"], "G")
        self.assertEqual(second["orthographe"], "F4")

    def test_kern(self):
        rows = convert_kern(KERN, "piece_k")
        self.assertEqual(len(rows), 3)
        by_midi = {row["midi"]: row for row in rows}
        self.assertIn("48", by_midi)   # C3 (C)
        self.assertIn("72", by_midi)   # C5 (cc)
        self.assertIn("67", by_midi)   # G4 (g)
        self.assertEqual(by_midi["48"]["debut"], "0")
        self.assertEqual(by_midi["48"]["duree"], "2")
        self.assertEqual(by_midi["48"]["main"], "G")
        self.assertEqual(by_midi["48"]["armure"], "-1")
        self.assertEqual(by_midi["72"]["debut"], "1/2")
        self.assertEqual(by_midi["67"]["debut"], "1")
        self.assertEqual(by_midi["67"]["mesure"], "2")

    def test_kern_octaves(self):
        # Convention **kern : c = C4 (60), cc = C5 (72), C = C3 (48), CC = C2 (36).
        rows = convert_kern(
            "**kern\n*c\n4c\n4cc\n4C\n4CC\n*-\n", "piece_oct"
        )
        self.assertEqual(sorted(row["midi"] for row in rows), ["36", "48", "60", "72"])
        spellings = {row["midi"]: row["orthographe"] for row in rows}
        self.assertEqual(spellings["60"], "C4")
        self.assertEqual(spellings["48"], "C3")

    def test_dcmlab_grace_note(self):
        rows_text = (
            "1\t1\t0\t0\t0\t0\t0\t4/4\t1\t1\t0\t0\t1\t\t0\t60\tC4\t4\t0\n"
            "1\t1\t0\t0\t1\t0\t0\t4/4\t1\t1\t1/4\t1/4\t1\t\t0\t62\tD4\t4\t1\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / "grace.notes.tsv"
            notes.write_text(DCMLAB_HEADER + rows_text, encoding="utf-8")
            rows = convert_dcmlab(notes, "piece_grace", keysig=0)
        graces = [row for row in rows if row["ornement"] == "note_de_grace"]
        self.assertEqual(len(graces), 1)
        self.assertEqual(graces[0]["duree"], "0")
        self.assertEqual(graces[0]["midi"], "60")
        normal = [row for row in rows if row["ornement"] == "non"]
        self.assertEqual(len(normal), 1)
        self.assertEqual(normal[0]["midi"], "62")

    def test_dcmlab_ties(self):
        rows_text = (
            "1\t1\t0\t0\t0.5\t0\t0\t4/4\t1\t1\t1/8\t1/8\t1\t1\t0\t60\tC4\t4\t0\n"
            "1\t1\t1/2\t1/2\t0.25\t1/8\t1/8\t4/4\t1\t1\t1/16\t1/16\t1\t-1\t0\t60\tC4\t4\t1\n"
            "2\t2\t1\t1\t1\t0\t0\t4/4\t1\t1\t1/4\t1/4\t1\t\t0\t60\tC4\t4\t2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / "ties.notes.tsv"
            notes.write_text(DCMLAB_HEADER + rows_text, encoding="utf-8")
            rows = convert_dcmlab(notes, "piece_tie", keysig=0)
        self.assertEqual(len(rows), 2)
        first, second = rows
        self.assertEqual(first["midi"], "60")
        self.assertEqual(first["debut"], "0")
        self.assertEqual(first["duree"], "3/4")
        self.assertEqual(second["midi"], "60")
        self.assertEqual(second["debut"], "1")
        self.assertEqual(second["duree"], "1")

    def test_kern_ties(self):
        text = """**kern
*staff1
=1
[2c
=2
2c]
4d
*-
"""
        rows = convert_kern(text, "piece_ktie")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["midi"], "60")
        self.assertEqual(rows[0]["debut"], "0")
        self.assertEqual(rows[0]["duree"], "4")
        self.assertEqual(rows[1]["midi"], "62")
        self.assertEqual(rows[1]["debut"], "4")
        self.assertEqual(rows[1]["duree"], "1")

    def test_kern_grace_notes(self):
        # Grace notes : '8qcc' (durée puis hauteur), '(a8qq' (hauteur puis durée),
        # 'G#q' (hauteur puis q sans durée).
        text = """**kern
*staff1
=1
8qcc
(a8qq
G#q
4d
*-
"""
        rows = convert_kern(text, "piece_kgr")
        graces = [row for row in rows if row["ornement"] == "note_de_grace"]
        self.assertEqual(len(graces), 3)
        self.assertEqual(sorted(int(row["midi"]) for row in graces), [56, 69, 72])
        self.assertTrue(all(row["duree"] == "0" for row in graces))
        normal = [row for row in rows if row["ornement"] == "non"]
        self.assertEqual(len(normal), 1)
        self.assertEqual(normal[0]["midi"], "62")
        self.assertEqual(normal[0]["duree"], "1")

    def test_musicxml(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "x.musicxml"
            xml.write_text(MUSICXML, encoding="utf-8")
            rows = convert_musicxml(xml, "piece_m")
        self.assertEqual(len(rows), 3)
        by_midi = {row["midi"]: row for row in rows}
        self.assertEqual(by_midi["60"]["orthographe"], "C4")
        self.assertEqual(by_midi["60"]["debut"], "0")
        self.assertEqual(by_midi["60"]["duree"], "1")
        self.assertEqual(by_midi["60"]["main"], "D")
        self.assertEqual(by_midi["60"]["armure"], "-1")
        self.assertEqual(by_midi["70"]["orthographe"], "Bb4")
        self.assertEqual(by_midi["70"]["debut"], "1")
        self.assertEqual(by_midi["70"]["duree"], "2")
        self.assertEqual(by_midi["48"]["main"], "G")
        self.assertEqual(by_midi["48"]["debut"], "0")

    def test_musicxml_ties(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise>
  <part-list><score-part id="P1"><part-name>Test</part-name></score-part></part-list>
  <part id="P1">
    <measure number="1">
      <attributes>
        <divisions>4</divisions>
        <key><fifths>0</fifths></key>
        <time><beats>4</beats><beat-type>4</beat-type></time>
      </attributes>
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>4</duration><tie type="start"/><voice>1</voice><staff>1</staff></note>
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>8</duration><tie type="stop"/><voice>1</voice><staff>1</staff></note>
      <note><pitch><step>D</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice><staff>1</staff></note>
    </measure>
  </part>
</score-partwise>
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ties.musicxml"
            path.write_text(xml, encoding="utf-8")
            rows = convert_musicxml(path, "piece_mtie")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["midi"], "60")
        self.assertEqual(rows[0]["debut"], "0")
        self.assertEqual(rows[0]["duree"], "3")
        self.assertEqual(rows[1]["midi"], "62")
        self.assertEqual(rows[1]["debut"], "3")
        self.assertEqual(rows[1]["duree"], "1")

    def test_musicxml_grace_note(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise>
  <part-list><score-part id="P1"><part-name>Test</part-name></score-part></part-list>
  <part id="P1">
    <measure number="1">
      <attributes>
        <divisions>4</divisions>
        <key><fifths>0</fifths></key>
        <time><beats>4</beats><beat-type>4</beat-type></time>
      </attributes>
      <note><grace/><pitch><step>C</step><octave>5</octave></pitch><voice>1</voice><staff>1</staff></note>
      <note><pitch><step>D</step><octave>4</octave></pitch><duration>16</duration><voice>1</voice><staff>1</staff></note>
    </measure>
  </part>
</score-partwise>
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "grace.musicxml"
            path.write_text(xml, encoding="utf-8")
            rows = convert_musicxml(path, "piece_mgrace")
        graces = [row for row in rows if row["ornement"] == "note_de_grace"]
        self.assertEqual(len(graces), 1)
        self.assertEqual(graces[0]["midi"], "72")
        self.assertEqual(graces[0]["debut"], "0")
        self.assertEqual(graces[0]["duree"], "0")
        normal = [row for row in rows if row["ornement"] == "non"]
        self.assertEqual(len(normal), 1)
        self.assertEqual(normal[0]["midi"], "62")
        self.assertEqual(normal[0]["debut"], "0")
        self.assertEqual(normal[0]["duree"], "4")

    def test_musicxml_movements_and_parts(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise>
  <part-list>
    <score-part id="P1"><part-name>Haut</part-name></score-part>
    <score-part id="P2"><part-name>Bas</part-name></score-part>
  </part-list>
  <part id="P1">
    <measure number="1">
      <attributes><divisions>4</divisions><key><fifths>0</fifths></key></attributes>
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>16</duration><voice>1</voice><staff>1</staff></note>
    </measure>
    <measure number="2">
      <note><pitch><step>D</step><octave>4</octave></pitch><duration>16</duration><voice>1</voice><staff>1</staff></note>
    </measure>
    <measure number="1">
      <attributes><key><fifths>1</fifths></key></attributes>
      <note><pitch><step>E</step><octave>4</octave></pitch><duration>16</duration><voice>1</voice><staff>1</staff></note>
    </measure>
    <measure number="2">
      <note><pitch><step>F</step><octave>4</octave></pitch><duration>16</duration><voice>1</voice><staff>1</staff></note>
    </measure>
  </part>
  <part id="P2">
    <measure number="1">
      <attributes><divisions>4</divisions><key><fifths>0</fifths></key></attributes>
      <note><pitch><step>G</step><octave>3</octave></pitch><duration>16</duration><voice>1</voice><staff>2</staff></note>
    </measure>
    <measure number="2">
      <note><pitch><step>A</step><octave>3</octave></pitch><duration>16</duration><voice>1</voice><staff>2</staff></note>
    </measure>
    <measure number="1">
      <note><pitch><step>B</step><octave>3</octave></pitch><duration>16</duration><voice>1</voice><staff>2</staff></note>
    </measure>
    <measure number="2">
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>16</duration><voice>1</voice><staff>2</staff></note>
    </measure>
  </part>
</score-partwise>
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mov.musicxml"
            path.write_text(xml, encoding="utf-8")
            first = convert_musicxml(path, "piece_mov", movement=1)
            second = convert_musicxml(path, "piece_mov", movement=2)
            only_p2 = convert_musicxml(path, "piece_mov", ignore_parts=["P1"], movement=2)
        self.assertEqual(sorted(int(r["midi"]) for r in first), [55, 57, 60, 62])
        self.assertEqual(sorted(int(r["midi"]) for r in second), [59, 60, 64, 65])
        self.assertEqual([r["mesure"] for r in second if r["portee"] == "1"], ["1", "2"])
        self.assertEqual(sorted(int(r["midi"]) for r in only_p2), [59, 60])
        self.assertEqual([r["debut"] for r in second if r["portee"] == "1"], ["0", "4"])

    def test_write_rows_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.csv"
            write_rows(out, [{"piece_id": "p", "midi": "60"}])
            with out.open(encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(reader.fieldnames, FIELDS)
                row = next(reader)
                self.assertEqual(row["midi"], "60")
                self.assertEqual(row["main"], "")


if __name__ == "__main__":
    unittest.main()
