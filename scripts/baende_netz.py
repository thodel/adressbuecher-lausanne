"""Verweise zwischen den Bänden prüfen (von 81_baende.py aufgerufen; braucht numpy).

81_baende.py sucht zu jedem Eintrag in jedem anderen Band den besten Treffer. Bei häufigen Namen und über viele Jahre
ist der beste Treffer oft eine andere Person: «Müller-Weber, Joh.», 1890 Müller in der Hardmühle, hing so an einem
Hilfsarbeiter von 1945. Gemessen am 17.12.2026 an den Verweisen, bei denen beide Einträge einen Allianznamen tragen
(verschiedene Ehefrauen = verschiedene Personen), waren rund 14 % der Verweise ohne gleichen Allianznamen falsch.

Ein Verweis bleibt, wenn

- **gegenseitig**: der beste Treffer des anderen Eintrags im eigenen Band wieder dieser Eintrag ist. Auf das
  Berufsregister wird nie verwiesen; dort zählt der Einwohner-Eintrag derselben Person im selben Band, falls es ihn gibt.
  Passen dort mehrere gleich gut, braucht der Verweis eine gleiche Strasse (oder einen gleichen Allianznamen);
- **einig**: beide Einträge in den übrigen Bänden auf dieselben Einträge verweisen (mindestens 95 % der Bände, in
  denen beide einen Treffer haben);
- **nicht zu weit**: der Abstand der Bände höchstens so gross ist, wie der Beleg trägt (JAHRE). Je häufiger der Name
  (Familienname und die ersten drei Buchstaben des Vornamens in einem der beiden Bände), desto weniger trägt er.

Firmen: keine gegenseitige Bedingung; ein Verweis von einer Firma auf eine Person braucht einen passenden Vornamen.
"""
from __future__ import annotations

import numpy as np

EINIG = 0.95
EINIG_ALLIANZ = 0.5  # gleicher Allianzname ist selbst ein starker Beleg
HAEUFIG = (2, 4, 11)  # Grenzen der Spalten in JAHRE: Name 1-mal, 2–3-mal, 4–10-mal, öfter

# (Punkte für den Vornamen, weiterer Beleg) → höchster Abstand in Jahren je Häufigkeit. Gesetzt, wo der geschätzte Fehler
# einer Zelle über rund 15 % steigt. 3 = voller Vorname, 2 = Abkürzung, 1 = nur Initiale.
JAHRE = {
    (3, "nr"): (45, 45, 30, 30), (2, "nr"): (30, 30, 30, 15), (1, "nr"): (30, 30, 30, 30),
    (3, "strasse+beruf"): (45, 30, 30, 15), (2, "strasse+beruf"): (30, 30, 15, 15), (1, "strasse+beruf"): (8, 8, 8, 8),
    (3, "strasse"): (30, 15, 8, 3), (2, "strasse"): (30, 8, 3, 0), (1, "strasse"): (8, 8, 3, 3),
    (3, "beruf"): (30, 30, 15, 15), (2, "beruf"): (30, 15, 15, 0), (1, "beruf"): (15, 15, 8, 8),
    (3, ""): (30, 30, 30, 30), (2, ""): (0, 0, 0, 0), (1, ""): (0, 0, 0, 0),
}
JAHRE_ALLIANZ = {True: (60, 60, 60, 60), False: (30, 30, 15, 15)}  # mit bzw. ohne Beruf oder Strasse dazu
ALLIANZ, BERUF, STRASSE, NR = 1, 2, 4, 8  # Bits im Feld «beleg»


def _tabelle() -> np.ndarray:
    t = np.zeros((4, 16, 4), np.int16)
    for bits in range(16):
        dazu = ("nr" if bits & NR else "strasse+beruf" if bits & STRASSE and bits & BERUF
                else "strasse" if bits & STRASSE else "beruf" if bits & BERUF else "")
        for fn in range(1, 4):
            t[fn, bits] = JAHRE_ALLIANZ[bool(dazu)] if bits & ALLIANZ else JAHRE[(fn, dazu)]
    return t


def pruefen(von, nach, vorname, beleg, haeufig, band, jahre, person, einwohner, stueck: int = 2_000_000) -> np.ndarray:
    """Maske der Verweise, die bleiben.

    von, nach, vorname, beleg, haeufig: je Verweis (nach = Nummer des anderen Eintrags, haeufig = wie oft der Name vorkommt);
    band, person, einwohner: je Eintrag (band = Nummer des Bandes); jahre: Jahr je Band.
    Verweise innerhalb eines Bandes (Berufsregister → Einwohner) nennen den Einwohner-Eintrag derselben Person; sie
    dienen nur der Prüfung und bleiben nie. Verweist ein Eintrag dort auf sich selbst, passen mehrere Einwohner gleich gut."""
    von, nach, vorname, beleg, haeufig = (np.asarray(x) for x in (von, nach, vorname, beleg, haeufig))
    band, jahre, person, einwohner = (np.asarray(x) for x in (band, jahre, person, einwohner))
    netz = np.full((len(band), len(jahre)), -1, np.int32)
    netz[von, band[nach]] = nach
    selbst = np.arange(len(band), dtype=np.int32)
    zwilling = netz[selbst, band]  # Einwohner-Eintrag zum Eintrag im Berufsregister, sonst -1
    gegenstueck = np.where(zwilling >= 0, zwilling, selbst)
    frei = ~einwohner & (zwilling < 0)  # Berufsregister ohne Einwohner-Eintrag: nichts zu vergleichen
    unklar = ~einwohner & (zwilling == selbst)  # mehrere Einwohner-Einträge passen gleich gut
    netz[selbst, band] = gegenstueck
    tab, bleibt = _tabelle(), np.zeros(len(von), bool)
    for s in range(0, len(von), stueck):
        z = slice(s, s + stueck)
        a, b, fn, ev = von[z], nach[z], vorname[z], beleg[z]
        r = np.arange(len(a))
        na, nb = netz[a], netz[b]
        gegenseitig = (nb[r, band[a]] == gegenstueck[a]) | frei[a] | (unklar[a] & ((ev & STRASSE) > 0))
        na[r, band[a]] = na[r, band[b]] = -1
        beide = (na >= 0) & (nb >= 0)
        n, gleich = beide.sum(1), (beide & (na == nb)).sum(1)
        einig = np.where(n > 0, gleich / np.maximum(n, 1), 1.0)
        abstand = np.abs(jahre[band[a]].astype(int) - jahre[band[b]])
        grenze = tab[fn, ev, np.digitize(haeufig[z], HAEUFIG)]
        allianz = (ev & ALLIANZ) > 0
        ok_person = (abstand <= grenze) & np.where(allianz, einig >= EINIG_ALLIANZ, (einig >= EINIG) & gegenseitig)
        ok_firma = (einig >= EINIG_ALLIANZ) & (~person[b] | (ok_person & (fn > 0)))
        bleibt[z] = np.where(person[a], ok_person, ok_firma) & (band[a] != band[b])
    return bleibt
