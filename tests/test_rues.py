"""Strassen- und Häuserverzeichnis 1907 (scripts/05_rues.py)."""

import importlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
R = importlib.import_module("05_rues")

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
    def test_marks(self):
        self.assertEqual(R.take_marks("Grandjean Louis, épicerie. Ap. et M."),
                         ("Grandjean Louis, épicerie.", ["Ap", "M"]))
        self.assertEqual(R.take_marks("Simone B., entrepr."), ("Simone B., entrepr.", []))

    def test_gerant(self):
        self.assertEqual(R.take_gerant("Peneveyre L. (Golay, notaire, G.)."), ("Peneveyre L.", "Golay, notaire"))


class Gemini(unittest.TestCase):
    """Lesung mit Fettdruck und Einrückung (scripts/02g_gemini_rues.py)."""

    def test_line(self):
        e = R.gemini_line("_Villa Léman._ **Desponds** Louise, veuve.")
        self.assertEqual((e["house"], e["bold"], e["indent"]), ("Villa Léman", True, False))
        e = R.gemini_line("> Dœbeli Rodolphe, forgeron.")
        self.assertEqual((e["indent"], e["bold"], e["no"]), (True, False, ""))
        e = R.gemini_line("**2-3** **Welty & Chavannes** E., ing.")
        self.assertEqual((e["no"], e["bold"]), ("2-3", True))
        self.assertEqual(R.gemini_line("1 > Decrè Jules, voiturier.")["no"], "1")

    def test_owner_by_bold(self):
        text = "\n".join([
            "## DÉLICES (chemin des).",
            "_Les Délices._ **Arn-Roux** A.",
            "> Reuss Georges, ingénieur.",
            "**Eugster** Jacob, commissionnaire.",
            "_Grand Souvenir 1, 2 et 3._ **Trummer** Ab., voiturier.",
            "1 Gavillet, facteur.",
            "_Passage à niveau._ Bolomey Vincent, cantonnier.",
            "(Krayenbuhl **G.**)",
        ])
        out, _ = R.convert_gemini([(459, text, "gemini-test")])
        got = [(o["street_label"], o["building_no"], o["house_name"], o["role"], o["surname"]) for o in out]
        self.assertEqual(got, [
            ("chemin des Délices", "", "Les Délices", "proprietaire", "Arn"),
            ("chemin des Délices", "", "Les Délices", "habitant", "Reuss"),
            ("chemin des Délices", "", "", "proprietaire", "Eugster"),  # Eigentümer ohne Nummer und Hausname
            ("chemin des Délices", "", "Grand Souvenir 1, 2 et 3", "proprietaire", "Trummer"),
            ("chemin des Délices", "1", "Grand Souvenir 1, 2 et 3", "habitant", "Gavillet"),
            ("chemin des Délices", "", "Passage à niveau", "habitant", "Bolomey"),  # nicht fett: kein Eigentümer
        ])
        self.assertEqual(out[1]["owner_text"], "Arn-Roux A")
        self.assertIn("haus_ohne_eigentuemer", out[5]["qa_flags"])

    def test_indent_when_bold_fails(self):
        lines = ["## VALLON (rue du)."] + ["**Dupont** Jean."] + [f"> **Muller{i}** Anna." for i in range(5)]
        out, st = R.convert_gemini([(500, "\n".join(lines), "gemini-test")])
        self.assertEqual([o["role"] for o in out], ["proprietaire"] + ["habitant"] * 5)
        self.assertEqual(st["Seiten Einrückung"], 1)
        self.assertIn("rolle_aus_einrueckung", out[0]["qa_flags"])


if __name__ == "__main__":
    unittest.main()
