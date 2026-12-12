"""Strassen- und Häuserverzeichnis 1907 (scripts/05_rues.py)."""

import importlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
R = importlib.import_module("05_rues")

FIELDS = ("entry_id,volume,page,seq,heading,text,dash_prefix,surname,alliance_name,forename,title,"
          "civil_status,occupation,origin,street,building_no,district,phone,old_no,new_no,qa_flags").split(",")


def row(seq, heading, text, surname="", forename="", occupation=""):
    r = dict.fromkeys(FIELDS, "")
    r.update(entry_id=f"t-{seq}", page="561", seq=str(seq), heading=heading, text=text,
             surname=surname, forename=forename, occupation=occupation)
    return r


class Heads(unittest.TestCase):
    def test_typed_heads(self):
        for head, label, typ in [
            ("ACADÉMIE (rue de l')", "rue de l'Académie", "rue"),
            ("GEORGETTE (av. de la)", "avenue de la Georgette", "avenue"),
            ("CROIX-ROUGES (chemin des)", "chemin des Croix-Rouges", "chemin"),
            ("RAMBERT, EUGÈNE (avenue)", "avenue Eugène Rambert", "avenue"),
        ]:
            st = R.parse_head(head, {})
            self.assertEqual((st["label"], st["type"]), (label, typ), head)

    def test_sub_location_and_derriere(self):
        self.assertEqual(R.parse_head("CHAILLY (Chemin des Mayoresses)", {})["label"],
                         "Chailly, Chemin des Mayoresses")
        self.assertEqual(R.parse_head("OUCHY (Place du Port)", {})["name"], "Ouchy")
        self.assertEqual(R.parse_head("BOURG (Derrière)", {})["label"], "Derrière-Bourg")

    def test_type_from_register(self):
        st = R.parse_head("BARRE", {"barre": "rue de la"})
        self.assertEqual((st["type"], st["typed"]), ("rue", False))

    def test_not_a_street(self):
        for text in ("TRAMWAY.", "Voir Ouchy.", "Gaillard F., professeur."):
            self.assertIsNone(R.parse_head(text, {}), text)


class Numbers(unittest.TestCase):
    def test_expand(self):
        self.assertEqual(R.expand_nos("5-6-7"), ["5", "6", "7"])
        self.assertEqual(R.expand_nos("15-16"), ["15", "16"])  # Bindestrich zählt auf, keine Spanne
        self.assertEqual(R.expand_nos("7 à 12"), ["7", "8", "9", "10", "11", "12"])
        self.assertEqual(R.expand_nos("14-14bis"), ["14", "14bis"])
        self.assertEqual(R.expand_nos("4, 5 et 5 bis"), ["4", "5", "5bis"])

    def test_split(self):
        self.assertEqual(R.split_nos("4, 5 et 5 bis Dupont Jean"), ("4, 5 et 5 bis", "Dupont Jean"))


class Parts(unittest.TestCase):
    def test_house_prefix(self):
        self.assertEqual(R.house_prefix("Villa Marnier. Marnier, propriétaire"),
                         ("Villa Marnier", "Marnier, propriétaire"))
        self.assertEqual(R.house_prefix("Les Tilleuls. Peneveyre L."), ("Les Tilleuls", "Peneveyre L."))
        self.assertEqual(R.house_prefix("Gonvers Henri, fils"), ("", "Gonvers Henri, fils"))

    def test_marks(self):
        self.assertEqual(R.take_marks("Grandjean Louis, épicerie. Ap. et M."),
                         ("Grandjean Louis, épicerie.", ["Ap", "M"]))
        self.assertEqual(R.take_marks("Simone B., entrepr."), ("Simone B., entrepr.", []))

    def test_gerant(self):
        self.assertEqual(R.take_gerant("Peneveyre L. (Golay, notaire, G.)."), ("Peneveyre L.", "Golay, notaire"))


class Convert(unittest.TestCase):
    def setUp(self):
        h = "VALLON (rue du)."
        self.out, _ = R.convert_rues([
            row(1, h, "1 Roseng Louis, av. Vulliemin 4", "Roseng", "Louis"),
            row(2, h, "Jaccard Louise, veuve.", "Jaccard", "Louise"),
            row(3, h, "2-3 Dupont Jean (Golay, not. G.).", "Dupont", "Jean"),
            row(4, h, "3 Muller Anna, couturière. Ap.", "Muller", "Anna", "couturière"),
            row(5, h, "Les Roses. Favre Paul, rentier.", "Favre", "Paul", "rentier"),
            row(6, h, "Hangar."),
            row(7, "VUACHÈRE (chemin de la).", "Blanc Emile, agriculteur.", "Blanc", "Emile", "agriculteur"),
        ])

    def test_rows(self):
        got = [(o["street_label"], o["building_no"], o["house_name"], o["role"], o["surname"]) for o in self.out]
        self.assertEqual(got, [
            ("rue du Vallon", "1", "", "proprietaire", "Roseng"),
            ("rue du Vallon", "1", "", "habitant", "Jaccard"),
            ("rue du Vallon", "2-3", "", "proprietaire", "Dupont"),
            ("rue du Vallon", "3", "", "habitant", "Muller"),  # Unternummer in der Gruppe 2-3
            ("rue du Vallon", "", "Les Roses", "proprietaire", "Favre"),
            ("chemin de la Vuachère", "", "", "habitant", "Blanc"),
        ])

    def test_details(self):
        dupont, muller = self.out[2], self.out[3]
        self.assertEqual(dupont["nos"], "2;3")
        self.assertTrue(dupont["gerant"].startswith("Golay"))
        self.assertEqual(muller["owner_text"], "Dupont Jean")
        self.assertEqual(muller["marks"], "Ap")
        self.assertIn("nummer_in_gruppe", muller["qa_flags"])
        self.assertTrue(self.out[4]["text"].endswith("Hangar."))  # Zusatzzeile, keine Person
        self.assertIn("ohne_haus", self.out[5]["qa_flags"])


if __name__ == "__main__":
    unittest.main()
