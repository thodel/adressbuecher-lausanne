"""Verknüpfung mit HLS/Wikidata (scripts/82_normdaten.py, 83_geprueft.py) und der geprüfte Bestand."""

import csv
import importlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
nd = importlib.import_module("82_normdaten")
pa = importlib.import_module("84_paare")
gp = importlib.import_module("83_geprueft")


def read(p):
    return list(csv.DictReader((ROOT / p).open(encoding="utf-8")))


class Contradiction(unittest.TestCase):
    def test_craft_against_field(self):
        self.assertTrue(nd.contradicts("Sattlermeister", "Wissenschaft|Agronom"))
        self.assertTrue(nd.contradicts("Tapezierer", "Bildung und Wissenschaft"))
        self.assertFalse(nd.contradicts("Seminardirektor", "Bildung und Wissenschaft"))
        self.assertFalse(nd.contradicts("Wickler", "Politik"))
        self.assertFalse(nd.contradicts("Schlosser", ""))


class Build(unittest.TestCase):
    E = {"a": {"section": "einwohner", "volume": "1910", "surname": "Brown", "alliance_name": "Nathan", "forename": "C.",
               "occupation_raw": "Ingenieur", "heading": "", "origin_raw": ""}}
    P = {x: {"qid": f"Q{x}", "label": x, "birth": "1863-06-17", "death": "", "gnd": "", "occupations": ""} for x in "12"}

    def check(self, hls, verdict):
        return {"hls_id": hls, "qid": "", "name": hls, "verdict": verdict, "entry_ids": "a", "note": "n"}

    def test_tiers(self):
        rows = gp.build([self.check("1", "bestätigt"), self.check("2", "falsch")], self.E, self.P)
        self.assertEqual([(r["qid"], r["tier"], r["surname"], r["birth"]) for r in rows],
                         [("Q1", "wahrscheinlich", "Brown-Nathan", "1863"), ("Q2", "verworfen", "Brown-Nathan", "1863")])

    def test_one_person_per_entry(self):
        with self.assertRaises(SystemExit):
            gp.build([self.check("1", "bestätigt"), self.check("2", "plausibel")], self.E, self.P)


class Pairs(unittest.TestCase):
    @staticmethod
    def keeps(ev, a, b):
        """a, b = (Allianzname, Vorname, Beruf, Text)"""
        e = [dict(zip(("alliance_name", "forename", "occupation_raw", "text"), x)) for x in (a, b)]
        return pa.keeps({"evidence": ev}, *e, {"louise", "fanny"})

    def test_alliance(self):
        a, b = ("Baup", "Cécile", "rent.", "Leresche-Baup, Cécile, veuve, rent."), ("Baup", "Cécile", "rentière", "Leresche-Baup Cécile, rentière")
        self.assertTrue(self.keeps("vorname+3;allianz", a, b))  # «veuve» nur in einem Band
        a, b = ("Jeannin", "François", "manœuvre", "x"), ("Janin", "François", "manœuvre", "x")
        self.assertTrue(self.keeps("vorname+3;beruf", a, b))  # zwei Schreibungen
        a, b = ("Rohrer", "Jacob", "ébéniste", "x"), ("Plattner", "Jacob", "ébéniste", "x")
        self.assertFalse(self.keeps("vorname+3;beruf;strasse", a, b))

    def test_without_alliance(self):
        dom, rel = ("", "Louise", "dom.", "x"), ("", "Emile", "relieur", "x")
        self.assertFalse(self.keeps("vorname+3;beruf", dom, dom))
        self.assertTrue(self.keeps("vorname+3;beruf;strasse", dom, dom))
        self.assertTrue(self.keeps("vorname+3;beruf", rel, rel))
        self.assertFalse(self.keeps("vorname+3;strasse", rel, rel))

    def test_married_in_between(self):
        self.assertTrue(self.keeps("vorname+3;beruf", ("", "Emile", "relieur", "x"), ("Pahud", "Emile", "relieur", "x")))
        self.assertFalse(self.keeps("vorname+3;beruf", ("", "Fanny", "modiste", "x"), ("Demont", "Fanny", "modiste", "x")))

    def test_only_mutual_best(self):
        rows = [{"entry_id": "1896-einwohner-1", "other_id": "1907-einwohner-1"},
                {"entry_id": "1907-einwohner-1", "other_id": "1896-einwohner-1"},
                {"entry_id": "1896-einwohner-2", "other_id": "1907-einwohner-1"}]
        self.assertEqual(list(pa.mutual(rows)), [("1896-einwohner-1", "1907-einwohner-1")])


class Published(unittest.TestCase):
    def test_pairs_use_known_tiers(self):
        self.assertEqual({r["tier"] for r in read("data/csv/33_paare.csv")}, {"sicher", "wahrscheinlich"})  # cluster.py kennt nur diese

    def test_links_follow_the_verdicts(self):
        want = {(e, c["hls_id"] or c["qid"], gp.TIER[c["verdict"]])
                for c in read("data/csv/32_hls_check.csv") for e in c["entry_ids"].split()}
        have = {(r["entry_id"], r["hls_id"] or r["qid"], r["tier"]) for r in read("data/csv/10_authority_links.csv")}
        self.assertEqual(want, have)

    def test_page_shows_no_rejected_person(self):
        shown = {(r["entry_id"], r["qid"]): r["tier"] for r in read("web/normdaten.csv")}
        for r in read("data/csv/10_authority_links.csv"):
            got = shown.get((r["entry_id"], r["qid"]))
            self.assertEqual(got, None if r["tier"] == "verworfen" else "geprüft", r["entry_id"])


if __name__ == "__main__":
    unittest.main()
