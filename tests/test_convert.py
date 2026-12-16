"""Strasse, Hausnummer und Familienname (scripts/convert.py)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from convert import SAME, clean_street, compound, own_surname, section_of  # noqa: E402


class Street(unittest.TestCase):
    def test_number_moves_to_its_field(self):
        self.assertEqual(clean_street("Bärenplatz 29", ""), ("Bärenplatz", "29"))
        self.assertEqual(clean_street("r. Neuve, 5", ""), ("r. Neuve", "5"))
        self.assertEqual(clean_street("Kramgasse 62", "62"), ("Kramgasse", "62"))

    def test_phone_marks_are_dropped(self):
        self.assertEqual(clean_street("pl. de la Gare. R T 180", ""), ("pl. de la Gare", ""))


class SameAddress(unittest.TestCase):
    def test_marks(self):
        for s in ("m. a", "m. a.", "m.a.", "dito"):
            self.assertTrue(SAME.match(s), s)
        self.assertFalse(SAME.match("Maupas"))


class Surname(unittest.TestCase):
    def test_wrong_inheritance_is_replaced(self):
        self.assertEqual(own_surname({"surname": "Hegner", "dash_prefix": "1", "text": "Grüter, Alfred."}), "Grüter")
        self.assertEqual(own_surname({"surname": "Roth", "dash_prefix": "1", "text": "— Rud., Sohn"}), "Roth")
        self.assertEqual(own_surname({"surname": "☎ Adler", "dash_prefix": "0", "text": "☎ Adler, Gasthaus"}), "Adler")


class Compound(unittest.TestCase):
    """«— —» wiederholt den Doppelnamen, «—» nur den Familiennamen (Seitenbilder 1907 S. 45, 82; 1896 S. 163)."""

    def name(self, surname, ally, text, above=("", ""), firm=False, forename="X"):
        dash = "1" if text.startswith("—") else "0"
        return compound({"alliance_name": ally, "text": text, "dash_prefix": dash, "forename": forename}, surname, firm, above)

    def test_dashes(self):
        bc, pj = ("Blanc", "Corbaz"), ("Pête", "Jaccoud")
        self.assertEqual(self.name("Blanc", "Corbaz", "— — Henri, manœuv.", bc), bc)
        self.assertEqual(self.name("Blanc-Corbaz", "", "— — Henri, manœuv.", bc), bc)
        self.assertEqual(self.name("Pête", "Jaccoud", "— Emile, brasseur, Vallon, 17.", pj), ("Pête", ""))
        self.assertEqual(self.name("Pête", "Jaccoud", "— dame, modiste, m. a.", pj), pj)

    def test_glued(self):
        self.assertEqual(self.name("Gehrig - Eschbacher", "Eschbacher", "Gehrig - Eschbacher, Jean"), ("Gehrig", "Eschbacher"))
        self.assertEqual(self.name("Mercier-de Sandol", "Sandol", "Mercier-de Sandol Arthur"), ("Mercier", "de Sandol"))
        self.assertEqual(self.name("Déglon-Muston", "", "Déglon-Muston Jules, instit."), ("Déglon", "Muston"))
        self.assertEqual(self.name("Della-Torre", "", "Della-Torre François"), ("Della-Torre", ""))
        self.assertEqual(self.name("Cherpil-lod", "", "— Cherpil-lod Sophie"), ("Cherpillod", ""))

    def test_partner_is_no_alliance(self):
        self.assertEqual(self.name("Blanchod", "Chausson", "Blanchod & Chausson, avocats", firm=True), ("Blanchod", ""))


class Sections(unittest.TestCase):
    def test_outside(self):
        self.assertEqual(section_of(next(iter(__import__("convert").SECTIONS)), 1), "")


if __name__ == "__main__":
    unittest.main()
