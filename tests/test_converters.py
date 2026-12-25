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
from lilypond_notes import convert_lilypond_file, convert_lilypond_text  # noqa: E402
from mscx_notes import convert_mscx  # noqa: E402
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
        self.assertEqual(as_fraction("0.3333333333333333"), "1/3")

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

    def test_dcmlab_tie_chain_middle(self):
        # Chaîne de trois notes liées : 1 (début), 0 (milieu), -1 (fin).
        rows_text = (
            "1\t1\t0\t0\t0.5\t0\t0\t4/4\t1\t1\t1/8\t1/8\t1\t1\t0\t60\tC4\t4\t0\n"
            "1\t1\t1/2\t1/2\t0.5\t1/8\t1/8\t4/4\t1\t1\t1/8\t1/8\t1\t0\t0\t60\tC4\t4\t1\n"
            "2\t2\t1\t1\t1\t0\t0\t4/4\t1\t1\t1/4\t1/4\t1\t-1\t0\t60\tC4\t4\t2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            notes = Path(tmp) / "chain.notes.tsv"
            notes.write_text(DCMLAB_HEADER + rows_text, encoding="utf-8")
            rows = convert_dcmlab(notes, "piece_chain", keysig=0)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["midi"], "60")
        self.assertEqual(rows[0]["debut"], "0")
        self.assertEqual(rows[0]["duree"], "2")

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

    def test_lilypond_basic(self):
        text = r'''\version "2.16.1"
\language "catalan"
haut = \relative do'' {
  \time 4/4 \key sol \minor
  sib2 re,8 sol sib do~ |
  do4 \appoggiatura la8 sol4 r2 |
}
bas = \relative do {
  \clef bass \key sol \minor
  sol2 sol'4 sol, |
  re2 r2 |
}
\score { \context PianoStaff <<
  \context Staff = "up" << \haut >>
  \context Staff = "down" << \bas >>
>> }
'''
        rows = convert_lilypond_text(text, "lily1")
        self.assertEqual(len(rows), 11)
        self.assertTrue(all(row["armure"] == "-2" for row in rows))
        first = [row for row in rows if row["portee"] == "1" and row["debut"] == "0"]
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["orthographe"], "Bb4")
        self.assertEqual(first[0]["duree"], "2")
        self.assertEqual(first[0]["main"], "D")
        tied = [row for row in rows if row["portee"] == "1" and row["orthographe"] == "C5"]
        self.assertEqual(len(tied), 1)
        self.assertEqual(tied[0]["debut"], "7/2")
        self.assertEqual(tied[0]["duree"], "3/2")
        graces = [row for row in rows if row["ornement"] == "note_de_grace"]
        self.assertEqual(len(graces), 1)
        self.assertEqual(graces[0]["orthographe"], "A4")
        self.assertEqual(graces[0]["duree"], "0")
        self.assertEqual(graces[0]["mesure"], "2")
        bass = [row for row in rows if row["portee"] == "2"]
        self.assertEqual([(row["debut"], row["midi"], row["main"]) for row in bass], [
            ("0", "43", "G"),
            ("2", "55", "G"),
            ("3", "43", "G"),
            ("4", "38", "G"),
        ])

    def test_lilypond_relative_chord_and_branches(self):
        text = r'''\version "2.16.1"
\language "english"
haut = \relative c' { c4 <e b>4 c4 }
bas = \relative c' { c4 << { e4 g4 } \\ { c,4 e4 } >> f4 }
\score { \context PianoStaff <<
  \context Staff = "up" << \haut >>
  \context Staff = "down" << \bas >>
>> }
'''
        rows = convert_lilypond_text(text, "lily2")
        upper = [row for row in rows if row["portee"] == "1"]
        self.assertEqual([(row["debut"], row["midi"]) for row in upper], [
            ("0", "60"), ("1", "59"), ("1", "64"), ("2", "60"),
        ])
        lower = [row for row in rows if row["portee"] == "2"]
        self.assertEqual(sorted((row["debut"], row["midi"]) for row in lower), [
            ("0", "60"), ("1", "60"), ("1", "64"), ("2", "64"), ("2", "67"), ("3", "65"),
        ])

    def test_lilypond_context_tags_tuplets_and_repeats(self):
        text = r'''\version "2.10.10"
\language "english"
music = \context PianoStaff <<
  \context Staff = "up" <<
    \removeWithTag #'lower \global
    \clef treble
    \voiceA
  >>
  \context Staff = "down" << \global \voiceB >>
>>
global = { \key g \mixolydian \time 2/2 \skip 1*2 }
voiceA = \relative c' { \times 2/3 { c8 d e } \repeat unfold 2 { f4 } }
voiceB = \relative c { c2 g2 }
\score { \music \layout { } }
\score { \unfoldRepeats \music \midi { } }
'''
        rows = convert_lilypond_text(text, "lily3")
        self.assertTrue(all(row["armure"] == "0" for row in rows))
        upper = [row for row in rows if row["portee"] == "1"]
        self.assertEqual([(row["debut"], row["duree"], row["midi"]) for row in upper], [
            ("0", "1/3", "60"), ("1/3", "1/3", "62"), ("2/3", "1/3", "64"),
            ("1", "1", "65"), ("2", "1", "65"),
        ])
        lower = [row for row in rows if row["portee"] == "2"]
        self.assertEqual([(row["debut"], row["duree"], row["midi"]) for row in lower], [
            ("0", "2", "48"), ("2", "2", "43"),
        ])

    def test_lilypond_global_file(self):
        score = r'''\version "2.16.1"
\language "italiano"
\score {
  \notemode {
    \new PianoStaff <<
      \new Staff = "up" << \global { do''16 | <do' mib' sol'>2 } >>
      \new Staff = "down" << \global { \clef bass do,16 | do,2 } >>
    >>
  }
  \layout { }
  \midi { }
}
'''
        global_file = r'''\oldKey sol \minor
\newKey do \minor
\time 4/4
\partial 16 s16 \bar "|:" s1*1 \break
'''
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "score.ily").write_text(score, encoding="utf-8")
            (folder / "global.ily").write_text(global_file, encoding="utf-8")
            rows = convert_lilypond_file(folder / "score.ily", "lily4")
        self.assertTrue(all(row["armure"] == "-3" for row in rows))
        pickup = [row for row in rows if row["debut"] == "0"]
        self.assertEqual(sorted(row["midi"] for row in pickup), ["36", "72"])
        self.assertTrue(all(row["mesure"] == "0" for row in pickup))
        upper = [row for row in rows if row["portee"] == "1" and row["debut"] == "1/4"]
        self.assertEqual(sorted(row["midi"] for row in upper), ["60", "63", "67"])
        self.assertTrue(all(row["duree"] == "2" for row in upper))
        lower = [row for row in rows if row["portee"] == "2" and row["debut"] == "1/4"]
        self.assertEqual(len(lower), 1)
        self.assertEqual(lower[0]["midi"], "36")
        self.assertEqual(lower[0]["duree"], "2")

    def test_lilypond_fingerings_and_tremolo_markers(self):
        text = r'''\version "2.10.10"
\language "english"
haut = \relative c' { c4-1 d8.:16-2 e-3 f4:32 g2:16-4 }
\score { \context PianoStaff <<
  \context Staff = "up" << \haut >>
>> }
'''
        rows = convert_lilypond_text(text, "lily_old_syntax")
        self.assertEqual(
            [(row["debut"], row["duree"], row["midi"]) for row in rows],
            [
                ("0", "1", "60"),
                ("1", "3/4", "62"),
                ("7/4", "3/4", "64"),
                ("5/2", "1", "65"),
                ("7/2", "2", "67"),
            ],
        )

    def test_lilypond_repeat_volta_alternatives(self):
        text = r'''\version "2.16.1"
\language "english"
haut = \relative c' {
  \repeat volta 2 { c4 d } \alternative { { e4 f } { g4 a } } b4
}
\score { \context PianoStaff <<
  \context Staff = "up" << \haut >>
>> }
'''
        rows = convert_lilypond_text(text, "lily_repeat")
        self.assertEqual(
            [(row["debut"], row["midi"]) for row in rows],
            [
                ("0", "60"), ("1", "62"), ("2", "64"), ("3", "65"),
                ("4", "60"), ("5", "62"), ("6", "67"), ("7", "69"),
                ("8", "71"),
            ],
        )

    def test_lilypond_context_variables_define_staves_and_voices(self):
        text = r'''\version "2.16.1"
\include "english.ly"
Soprane = \context Voice = "Soprane" { \voiceOne c'4 d'4 }
Alto = \context Voice = "Alto" { \voiceTwo e'4 f'4 }
Basse = \context Voice = "Basse" { c4 g4 }
SopraneStaff = \context Staff = SopraneStaff << \Soprane \Alto >>
TenorStaff = \context Staff = TenorStaff << \Basse >>
\score { \context PianoStaff << << \SopraneStaff \TenorStaff >> >> }
'''
        rows = convert_lilypond_text(text, "lily_context_vars")
        self.assertEqual(sorted({row["portee"] for row in rows}), ["1", "2"])
        upper = [row for row in rows if row["portee"] == "1"]
        lower = [row for row in rows if row["portee"] == "2"]
        self.assertEqual(
            [(row["debut"], row["midi"]) for row in upper],
            [("0", "60"), ("0", "64"), ("1", "62"), ("1", "65")],
        )
        self.assertEqual(
            [(row["debut"], row["midi"]) for row in lower],
            [("0", "48"), ("1", "55")],
        )

    def test_lilypond_quoted_legacy_repeat_types(self):
        text = r'''\version "2.16.1"
\language "english"
haut = \relative c' { \repeat "volta" 2 { c4 d } \repeat "unfold" 2 { e4 } }
\score { \context Staff << \haut >> }
'''
        rows = convert_lilypond_text(text, "lily_quoted_repeat")
        self.assertEqual(
            [(row["debut"], row["midi"]) for row in rows],
            [
                ("0", "60"), ("1", "62"), ("2", "60"), ("3", "62"),
                ("4", "64"), ("5", "64"),
            ],
        )

    def test_lilypond_includes_parts_and_macros(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            parts = folder / "parts"
            parts.mkdir()
            (folder / "common.ily").write_text(
                r'''\version "2.16.1"
bas = \relative c { c2 g2 }
''', encoding="utf-8")
            (folder / "common2.ily").write_text(
                "hautSuite = { e4 f }\n", encoding="utf-8")
            (parts / "haut.ily").write_text(
                r'''\include "../common2.ily"
haut = \relative c' { c4 d \hautSuite }
''', encoding="utf-8")
            (folder / "score.ly").write_text(
                r'''\version "2.16.1"
\include "english.ly"
\include "mrlUtil.ly"
\include "parts/haut.ily"
\include "common.ily"
\score { \context PianoStaff <<
  \context Staff = "up" << \haut >>
  \context Staff = "down" << \bas >>
>> }
''', encoding="utf-8")
            rows = convert_lilypond_file(folder / "score.ly", "lily_include")
        upper = [r for r in rows if r["portee"] == "1"]
        lower = [r for r in rows if r["portee"] == "2"]
        self.assertEqual(
            [(r["debut"], r["duree"], r["midi"]) for r in upper],
            [("0", "1", "60"), ("1", "1", "62"), ("2", "1", "64"), ("3", "1", "65")],
        )
        self.assertEqual(
            [(r["debut"], r["duree"], r["midi"]) for r in lower],
            [("0", "2", "48"), ("2", "2", "43")],
        )

    def test_lilypond_dutch_and_german_note_names(self):
        dutch = r'''\version "2.16.1"
haut = \relative c' { \key es \major bes4 es as fis }
\score { \context Staff << \haut >> }
'''
        rows = convert_lilypond_text(dutch, "lily_dutch")
        self.assertEqual(
            [(r["midi"], r["orthographe"]) for r in rows],
            [("58", "Bb3"), ("63", "Eb4"), ("68", "Ab4"), ("66", "F#4")],
        )
        self.assertTrue(all(r["armure"] == "-3" for r in rows))

        german = r'''\version "2.16.1"
\language "deutsch"
haut = \fixed c' { \key b \major h'4 b'4 his'4 }
\score { \context Staff << \haut >> }
'''
        rows = convert_lilypond_text(german, "lily_german")
        self.assertEqual(
            [(r["midi"], r["orthographe"]) for r in rows],
            [("71", "B4"), ("70", "Bb4"), ("72", "B#4")],
        )
        self.assertTrue(all(r["armure"] == "-2" for r in rows))

    def test_lilypond_articulations_and_dynamics_tokens(self):
        text = r'''\version "2.25.26"
\language "english"
dyn = { s4\< s8\!\> s16\f }
haut = \relative c' { c4-. d4-. e4-. f4-. }
\score { \new PianoStaff <<
  \new Staff = "up" << \haut >>
  \new Staff = "down" << \dyn c2 g,2 >>
>> }
'''
        rows = convert_lilypond_text(text, "lily_articulation")
        upper = [r for r in rows if r["portee"] == "1"]
        self.assertEqual(
            [(r["debut"], r["midi"]) for r in upper],
            [("0", "60"), ("1", "62"), ("2", "64"), ("3", "65")],
        )

    def test_lilypond_alternative_relative_state_after_chord(self):
        text = r'''\version "2.26.0"
haut = \relative c'' {
  \repeat volta 2 { d4 }
  \alternative { { <fis, a d>4 } { d'4 } }
}
\score { \context Staff << \haut >> }
'''
        rows = convert_lilypond_text(text, "lily_alt_chord")
        # passage 1 : d'' ; accord fis' a' d'' ; passage 2 : d'' ; alternative 2 : d'' (et non d''')
        chords = [(r["debut"], r["midi"]) for r in rows if r["debut"] == "1"]
        self.assertEqual(chords, [("1", "66"), ("1", "69"), ("1", "74")])
        last = rows[-1]
        self.assertEqual((last["midi"], last["orthographe"]), ("74", "D5"))

    def test_lilypond_repeat_unfold_relative_state(self):
        text = r'''\version "2.26.0"
haut = \relative c' { \repeat unfold 2 { c16 ees, d ees c ees d ees } }
\score { \context Staff << \haut >> }
'''
        rows = convert_lilypond_text(text, "lily_repeat_unfold")
        midis = [int(r["midi"]) for r in rows]
        self.assertEqual(midis, [60, 51, 50, 51, 48, 51, 50, 51] * 2)
        self.assertEqual(midis[:8], midis[8:])

    def test_lilypond_relative_without_reference(self):
        text = r'''\version "2.26.0"
\language "english"
haut = \relative { c4 d e f }
\score { \context Staff << \haut >> }
'''
        rows = convert_lilypond_text(text, "lily_relative_default")
        self.assertEqual(
            [(r["debut"], r["midi"]) for r in rows],
            [("0", "48"), ("1", "50"), ("2", "52"), ("3", "53")],
        )
        text2 = r'''\version "2.26.0"
\language "english"
haut = \relative { a'4 b c'4 d }
\score { \context Staff << \haut >> }
'''
        rows2 = convert_lilypond_text(text2, "lily_relative_default2")
        self.assertEqual([int(r["midi"]) for r in rows2], [69, 71, 84, 86])

    def test_lilypond_ossia_staff_ignored(self):
        text = r'''\version "2.23.14"
\language "english"
ossiaVoice = \relative c'' { g1 }
upper = \relative c'' { \repeat unfold 2 { c4 d e f } }
lower = \relative c { c2 g,2 c2 g,2 }
\score { <<
  \new Staff = "ossia" { \ossiaVoice }
  \new PianoStaff <<
    \context Staff = "upper" << \upper >>
    \context Staff = "lower" << \lower >>
  >>
>> }
'''
        rows = convert_lilypond_text(text, "lily_ossia")
        self.assertEqual(sorted(set(r["portee"] for r in rows)), ["1", "2"])
        self.assertEqual(len(rows), 12)
        self.assertEqual([r["midi"] for r in rows if r["portee"] == "1"][0], "72")

    def test_lilypond_variable_score_and_footnote_skip(self):
        template = r'''\version "2.23.4"
\language "english"
upper = \relative c' {
  \footnote "a)" #'(0 . 2) \markup { \score { \relative c' { g1 } } }
  c4 d e f
}
firstMovement = \score { \new Staff { \upper } }
'''
        rows_assigned = convert_lilypond_text(template, "lily_varscore")
        rows_invoked = convert_lilypond_text(template + "\\firstMovement\n", "lily_varscore2")
        expected = [("0", "60"), ("1", "62"), ("2", "64"), ("3", "65")]
        self.assertEqual([(r["debut"], r["midi"]) for r in rows_assigned], expected)
        self.assertEqual([(r["debut"], r["midi"]) for r in rows_invoked], expected)

    def test_lilypond_scheme_string_nested_staves_and_time_macro(self):
        text = r'''\version "2.18.2"
\language "english"
\include "english.ly"
fourTwoCommonTime = { \time 4/2 }
global = { \set Score.doubleRepeatType = #":|.|:" }
haut = \relative c'' { \fourTwoCommonTime c1 d1 }
bas = \relative c { \fourTwoCommonTime c1 g1 }
\score { <<
  \new PianoStaff = choirStaff \with { \override StaffGrouper.staff-staff-spacing.padding = #6 } <<
    \new Voice << \clef "treble" \global \haut >>
    \new Voice << \clef "bass" \global \bas >>
  >>
>> }
'''
        rows = convert_lilypond_text(text, "lily_nested")
        upper = [r for r in rows if r["portee"] == "1"]
        lower = [r for r in rows if r["portee"] == "2"]
        self.assertEqual([(r["debut"], r["duree"], r["midi"]) for r in upper], [
            ("0", "4", "72"), ("4", "4", "74"),
        ])
        self.assertEqual([(r["debut"], r["duree"], r["midi"]) for r in lower], [
            ("0", "4", "48"), ("4", "4", "43"),
        ])

    def test_lilypond_duration_commands_and_time_change(self):
        text = r'''\version "2.18.2"
\language "english"
haut = \relative c' { \time 4/2 R\breve*2 | r1 e2 f2 | \time 6/2 c\breve d2 e2 | \time 4/2 <a' e>\longa*1/2 }
\score { \context PianoStaff << \context Staff = "up" << \haut >> >> }
'''
        rows = convert_lilypond_text(text, "lily_durations")
        self.assertEqual(
            [(r["mesure"], r["debut"], r["duree"], r["midi"]) for r in rows],
            [
                ("3", "20", "2", "64"),
                ("3", "22", "2", "65"),
                ("4", "24", "8", "60"),
                ("4", "32", "2", "62"),
                ("4", "34", "2", "64"),
                ("5", "36", "8", "76"),
                ("5", "36", "8", "81"),
            ],
        )

    def test_lilypond_incipit_skipped_in_simultaneous(self):
        text = r'''\version "2.18.2"
\language "english"
incipitVoice = \relative c' { g1 }
music = \relative c' { c4 d e f }
\score { << \new ChoirStaff <<
  \new Voice << \incipit \incipitVoice \music >>
>> >> }
'''
        rows = convert_lilypond_text(text, "lily_incipit")
        self.assertEqual(
            [(r["debut"], r["midi"]) for r in rows],
            [("0", "60"), ("1", "62"), ("2", "64"), ("3", "65")],
        )

    def test_lilypond_include_upward_ancestor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "include").mkdir()
            (root / "include" / "macros.ly").write_text(
                r'''\version "2.18.2"
haut = \relative c' { c4 d e f }
''', encoding="utf-8")
            piece = root / "one-offs" / "piece" / "single-parts"
            piece.mkdir(parents=True)
            (piece / "score.ly").write_text(
                r'''\version "2.18.2"
\language "english"
\include "../include/macros.ly"
\score { << \new ChoirStaff << \new Voice << \haut >> >> >> }
''', encoding="utf-8")
            rows = convert_lilypond_file(piece / "score.ly", "lily_ancestor")
        self.assertEqual([(r["debut"], r["midi"]) for r in rows], [
            ("0", "60"), ("1", "62"), ("2", "64"), ("3", "65"),
        ])

    def test_mscx_basic_spelling_voices_and_staves(self):
        mscx = """<?xml version="1.0" encoding="UTF-8"?>
<museScore version="3.02">
  <Score>
    <Division>480</Division>
    <Staff id="1">
      <Measure>
        <voice>
          <KeySig><accidental>-1</accidental></KeySig>
          <TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig>
          <Chord><durationType>half</durationType>
            <Note><pitch>60</pitch><tpc>14</tpc></Note></Chord>
          <Chord><durationType>quarter</durationType><dots>1</dots>
            <Note><pitch>70</pitch><tpc>12</tpc></Note>
            <Note><pitch>70</pitch><tpc>24</tpc></Note></Chord>
          <Rest><durationType>eighth</durationType></Rest>
        </voice>
      </Measure>
      <Measure>
        <voice>
          <TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig>
          <Chord><durationType>whole</durationType>
            <Note><pitch>62</pitch><tpc>16</tpc></Note></Chord>
        </voice>
      </Measure>
    </Staff>
    <Staff id="2">
      <Measure>
        <voice>
          <KeySig><accidental>-1</accidental></KeySig>
          <TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig>
          <Chord><durationType>whole</durationType>
            <Note><pitch>48</pitch><tpc>14</tpc></Note></Chord>
        </voice>
        <voice>
          <Rest><durationType>quarter</durationType></Rest>
          <Chord><durationType>quarter</durationType>
            <Note><pitch>52</pitch><tpc>18</tpc></Note></Chord>
          <Rest><durationType>half</durationType></Rest>
        </voice>
      </Measure>
    </Staff>
  </Score>
</museScore>
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "piece.mscx"
            path.write_text(mscx, encoding="utf-8")
            rows = convert_mscx(path, "piece_mscx")
        self.assertEqual(len(rows), 6)
        by_key = {(r["portee"], r["voix"], r["debut"], r["midi"], r["orthographe"]): r for r in rows}
        self.assertIn(("1", "1", "0", "60", "C4"), by_key)
        self.assertIn(("1", "1", "2", "70", "Bb4"), by_key)
        self.assertIn(("1", "1", "2", "70", "A#4"), by_key)
        self.assertIn(("1", "1", "4", "62", "D4"), by_key)
        self.assertIn(("2", "1", "0", "48", "C3"), by_key)
        self.assertIn(("2", "2", "1", "52", "E3"), by_key)
        self.assertEqual(by_key[("1", "1", "2", "70", "Bb4")]["duree"], "3/2")
        self.assertTrue(all(r["armure"] == "-1" for r in rows))
        self.assertEqual(by_key[("2", "2", "1", "52", "E3")]["main"], "G")
        self.assertEqual(by_key[("1", "1", "4", "62", "D4")]["mesure"], "2")

    def test_mscx_grace_tie_and_tuplet(self):
        mscx = """<?xml version="1.0" encoding="UTF-8"?>
<museScore version="3.02">
  <Score>
    <Staff id="1">
      <Measure>
        <voice>
          <KeySig><accidental>0</accidental></KeySig>
          <TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig>
          <Chord><graceNotes/><durationType>eighth</durationType>
            <Note><pitch>72</pitch><tpc>14</tpc></Note></Chord>
          <Chord><durationType>quarter</durationType>
            <Note><pitch>60</pitch><tpc>14</tpc>
              <Spanner type="Tie"><Tie><next/></Tie><next/></Spanner></Note></Chord>
          <Chord><durationType>quarter</durationType>
            <Note><pitch>60</pitch><tpc>14</tpc>
              <Spanner type="Tie"><Tie><prev/></Tie><prev/></Spanner></Note></Chord>
          <Tuplet><normalNotes>2</normalNotes><actualNotes>3</actualNotes></Tuplet>
          <Chord><durationType>eighth</durationType>
            <Note><pitch>64</pitch><tpc>18</tpc></Note></Chord>
          <Chord><durationType>eighth</durationType>
            <Note><pitch>65</pitch><tpc>13</tpc></Note></Chord>
          <Chord><durationType>eighth</durationType><endTuplet/>
            <Note><pitch>67</pitch><tpc>15</tpc></Note></Chord>
          <Rest><durationType>half</durationType></Rest>
          <Rest><durationType>quarter</durationType></Rest>
        </voice>
      </Measure>
    </Staff>
  </Score>
</museScore>
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "orn.mscx"
            path.write_text(mscx, encoding="utf-8")
            rows = convert_mscx(path, "piece_mscx_orn")
        graces = [r for r in rows if r["ornement"] == "note_de_grace"]
        self.assertEqual(len(graces), 1)
        self.assertEqual((graces[0]["midi"], graces[0]["duree"], graces[0]["debut"]), ("72", "0", "0"))
        tied = [r for r in rows if r["midi"] == "60"]
        self.assertEqual(len(tied), 1)
        self.assertEqual(tied[0]["duree"], "2")
        tuplets = [r for r in rows if r["midi"] in {"64", "65", "67"}]
        self.assertEqual(
            [(r["debut"], r["duree"]) for r in tuplets],
            [("2", "1/3"), ("7/3", "1/3"), ("8/3", "1/3")],
        )

    def test_mscx_location_shifts_onset(self):
        mscx = """<?xml version="1.0" encoding="UTF-8"?>
<museScore version="3.02"><Score><Staff id="1"><Measure><voice>
<KeySig><accidental>0</accidental></KeySig>
<TimeSig><sigN>6</sigN><sigD>8</sigD></TimeSig>
<Chord><durationType>16th</durationType>
  <Note><pitch>63</pitch><tpc>23</tpc></Note></Chord>
<location><fractions>9/16</fractions></location>
<Chord><durationType>eighth</durationType>
  <Note><pitch>68</pitch><tpc>22</tpc></Note></Chord>
</voice></Measure></Staff></Score></museScore>
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "loc.mscx"
            path.write_text(mscx, encoding="utf-8")
            rows = convert_mscx(path, "piece_mscx_loc")
        by_midi = {row["midi"]: row for row in rows}
        self.assertEqual(by_midi["63"]["debut"], "0")
        self.assertEqual(by_midi["68"]["debut"], "5/2")

    def test_mscz_archive(self):
        simple = """<?xml version="1.0" encoding="UTF-8"?>
<museScore version="3.02"><Score><Staff id="1"><Measure><voice>
<KeySig><accidental>0</accidental></KeySig>
<TimeSig><sigN>4</sigN><sigD>4</sigD></TimeSig>
<Chord><durationType>whole</durationType>
  <Note><pitch>60</pitch><tpc>14</tpc></Note></Chord>
</voice></Measure></Staff></Score></museScore>
"""
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "piece.mscz"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("META-INF/container.xml", "<container/>")
                archive.writestr("score.mscx", simple)
            rows = convert_mscx(path, "piece_mscz")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["midi"], "60")
        self.assertEqual(rows[0]["duree"], "4")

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
