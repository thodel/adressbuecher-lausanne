"""Verweise zwischen den Bänden: widersprechende Allianznamen und die Netzprüfung (scripts/baende_netz.py)."""
import importlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    import baende_netz as netz
    b81 = importlib.import_module("81_baende")
except ModuleNotFoundError as e:  # numpy fehlt
    if e.name != "numpy":
        raise
    netz = None

A, B, S, N = 1, 2, 4, 8


@unittest.skipIf(netz is None, "numpy fehlt")
class Allianz(unittest.TestCase):
    def test_vergleich(self):
        m = b81.alliance_match
        self.assertIs(m("Weber", "Weber"), True)
        self.assertIsNone(m("Aeppli", "Aepli"))  # Schreibvariante: weder Beleg noch Widerspruch
        self.assertIsNone(m("Weber", ""))
        self.assertIs(m("Weber", "Hauser"), False)

    def test_verschiedene_ehefrauen_kein_treffer(self):
        e = dict(forename="Hans", alliance_name="Weber", k_occ="kaufm", k_st="seestr", k_no="1")
        self.assertIsNone(b81.score(e, {**e, "alliance_name": "Hauser"}))
        self.assertEqual(b81.score(e, e), (10, 3, A | B | S | N))


@unittest.skipIf(netz is None, "numpy fehlt")
class Netz(unittest.TestCase):
    JAHRE = (1890, 1892, 1895, 1945)

    def pruefe(self, links, person=None, einwohner=None, baende=None):
        """links: (von, nach, Vorname, Belege, Häufigkeit); Eintrag i steht im Band i % 4, ausser baende sagt es anders."""
        n = 1 + max(max(x[:2]) for x in links)
        z = list(zip(*links))
        return netz.pruefen(*z, baende or [i % 4 for i in range(n)], self.JAHRE, person or [True] * n, einwohner or [True] * n).tolist()

    def test_gemeldeter_fall(self):
        # Müller-Weber, Joh.: 1890 in der Hardmühle, 1945 Hilfsarbeiter; nur Vorname (Abkürzung) und Allianzname gleich, 55 Jahre
        self.assertEqual(self.pruefe([(0, 3, 2, A, 5), (3, 0, 2, A, 5)]), [False, False])
        # gleiches Paar mit zwei Jahren Abstand bleibt
        self.assertEqual(self.pruefe([(0, 1, 2, A, 5), (1, 0, 2, A, 5)]), [True, True])

    def test_gegenseitig(self):
        # 0 (1890) zeigt auf 1 (1892), 1 aber auf 4 (1890): nur das gegenseitige Paar bleibt
        links = [(0, 1, 3, B, 2), (1, 4, 3, B, 2), (4, 1, 3, B, 2)]
        self.assertEqual(self.pruefe(links), [False, True, True])

    def test_berufsregister_ohne_gegenseitigkeit(self):
        self.assertEqual(self.pruefe([(0, 1, 3, B, 2)], einwohner=[False, True]), [True])
        self.assertEqual(self.pruefe([(0, 1, 3, B, 2)], einwohner=[True, True]), [False])

    def test_berufsregister_ueber_den_einwohner(self):
        # 0 = Berufsregister 1890, 4 = Einwohner 1890 derselben Person, 8 = ein anderer Einwohner 1890, 1 = 1892
        ew = [False] + [True] * 8
        kern = [(0, 1, 3, B, 2), (0, 4, 3, B, 2)]
        self.assertEqual(self.pruefe(kern + [(1, 4, 3, B, 2), (8, 1, 3, B, 2)], einwohner=ew)[:2], [True, False])
        self.assertEqual(self.pruefe(kern + [(1, 8, 3, B, 2), (8, 1, 3, B, 2)], einwohner=ew)[:2], [False, False])

    def test_berufsregister_mehrere_einwohner_passen(self):
        # Müller-Weber im Berufsregister 1890: drei Einwohner passen gleich gut (Verweis auf sich selbst) → nur mit gleicher Strasse
        ew = [False, True]
        self.assertEqual(self.pruefe([(0, 0, 0, 0, 0), (0, 1, 3, B, 2)], einwohner=ew), [False, False])
        self.assertEqual(self.pruefe([(0, 0, 0, 0, 0), (0, 1, 3, S, 1)], einwohner=ew), [False, True])

    def test_uneinig(self):
        # 0 und 1 verweisen gegenseitig aufeinander, im Band 1895 aber auf verschiedene Einträge (2 und 6)
        paar = [(0, 1, 3, B, 2), (1, 0, 3, B, 2)]
        self.assertEqual(self.pruefe(paar + [(0, 2, 3, B, 2), (1, 2, 3, B, 2)])[:2], [True, True])
        self.assertEqual(self.pruefe(paar + [(0, 2, 3, B, 2), (1, 6, 3, B, 2)])[:2], [False, False])

    def test_haeufiger_name_traegt_weniger_weit(self):
        self.JAHRE = (1890, 1915, 1916, 1945)
        for haeufig, bleibt in ((1, True), (20, False)):
            self.assertEqual(self.pruefe([(0, 1, 3, B, haeufig), (1, 0, 3, B, haeufig)]), [bleibt] * 2, haeufig)

    def test_firma(self):
        # Firma → Firma mit gleicher Adresse bleibt; Firma → Person ohne gemeinsamen Vornamen nicht
        self.assertEqual(self.pruefe([(0, 1, 0, S | N, 1)], person=[False, False]), [True])
        self.assertEqual(self.pruefe([(0, 1, 0, S | N, 1)], person=[False, True]), [False])

    def test_tabelle_faellt_mit_der_haeufigkeit(self):
        for zeile in (*netz.JAHRE.values(), *netz.JAHRE_ALLIANZ.values()):
            self.assertEqual(list(zeile), sorted(zeile, reverse=True))


if __name__ == "__main__":
    unittest.main()
