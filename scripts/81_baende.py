"""81_baende.py — dieselbe Person bzw. Firma in den beiden Bänden finden.

    python scripts/81_baende.py

Vergleicht jeden Eintrag (Einwohner und Berufsregister) mit den Einwohner-Einträgen des anderen Bandes
derselben Gemeinde und schreibt den besten Treffer nach web/baende.csv.

Regeln (Familienname immer gleich nach Faltung: Kleinschreibung, ohne Akzente, ß → ss):
- Vorname: gleich (+3), einer ist Abkürzung des anderen («Joh.» / «Johann», +2), nur Initiale (+1);
  widersprechen sich die Vornamen, kein Treffer. Fehlt einer, 0.
- Allianzname gleich (+2); zwei verschiedene Allianznamen: kein Treffer (seit 17.12.2026). Beruf gleich in den ersten fünf Buchstaben (+2), gleiche Strasse (+2),
  gleiche Strasse und Hausnummer (+1 dazu).
- Personen brauchen einen passenden Vornamen; passt *nur* der Vorname, zählt der Treffer nur, wenn der
  Familienname im anderen Band höchstens dreimal vorkommt.
- Stufe: **sicher** ab 6 Punkten, **wahrscheinlich** ab 4, **möglich** ab 3. Haben zwei Kandidaten im
  anderen Band dieselbe beste Punktzahl, gilt der Treffer als **mehrdeutig** und wird nicht verlinkt.
- Zuletzt die Prüfung in `baende_netz.py` (seit 17.12.2026): gegenseitig, einig mit den übrigen Bänden, nicht zu weit.

Braucht numpy und bei 62 Bänden rund 15 GB Speicher; auf einem grossen Rechner `--prozesse 24`. `--blind` misst den Fehler, `--baende` beschränkt die Bände.

Die Daten in data/csv bleiben unverändert.
"""
from __future__ import annotations

import argparse
import csv
import gc
import importlib
import multiprocessing
import re
import sys
import unicodedata
from array import array
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import baende_netz as netz  # noqa: E402

try:  # Baden, Bern, Lausanne: Normalisierung aus 10_geo; Aarau, Basel: einfache Fassung
    norm_street = importlib.import_module("10_geo").norm_street
except (ModuleNotFoundError, AttributeError):
    def norm_street(s: str) -> str:
        return re.sub(r"\s+", " ", s.replace("ß", "ss")).strip(" .,;")

CSV_DIR = Path("data/csv")
OUT = Path("web/baende.csv")


@lru_cache(maxsize=None)  # dieselben Namen kommen millionenfach vor
def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("ß", "ss")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()


@lru_cache(maxsize=1 << 21)
def forename_score(a: str, b: str) -> int | None:
    """Punkte für zwei Vornamen; None = Widerspruch."""
    ta, tb = fold(a).split(), fold(b).split()
    if not ta or not tb:
        return 0
    pts = []
    for x, y in zip(ta, tb):  # jeder Vorname, der in beiden steht, muss passen
        if x == y:
            pts.append(3 if len(x) > 2 else 2)
        elif x[0] != y[0]:
            return None
        elif len(x) == 1 or len(y) == 1:
            pts.append(1)
        elif (x.startswith(y) or y.startswith(x)) and min(len(x), len(y)) <= 4:
            pts.append(2)  # Abkürzung («Joh.» / «Johann»); zwei volle Namen wie «Louis» / «Louise» widersprechen sich
        else:
            return None
    return pts[0]


def initial(s: str) -> str:
    return fold(s)[:1]


def load() -> list[dict]:
    rows = []
    for f in sorted(p.name for p in CSV_DIR.glob("04_*.csv") if "probe" not in p.name):  # Einwohner, Berufe, ggf. Gemeinden
        with (CSV_DIR / f).open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["tab"] = tab = r["section"]
                r["municipality"] = r.get("municipality") or Path.cwd().name.removeprefix("adressbuecher-").capitalize()
                r["k_sur"] = fold(r["surname"]).replace(" ", "")
                r["k_occ"] = fold(r["occupation_raw"] or (r["heading"] if tab == "berufe" else ""))[:5]
                r["k_st"] = norm_street(r["street_raw"]).lower() if r["street_raw"] else ""
                r["k_no"] = re.sub(r"\s", "", r["building_no"]).lower()
                rows.append(r)
    return rows


@lru_cache(maxsize=1 << 20)
def alliance_match(a: str, b: str) -> bool | None:
    """Allianznamen: True = gleich, None = ähnlich geschrieben oder einer fehlt, False = verschiedene Personen."""
    a, b = fold(a).replace(" ", ""), fold(b).replace(" ", "")
    if not a or not b:
        return None
    if a == b:
        return True
    return None if a[:4] == b[:4] or SequenceMatcher(None, a, b).ratio() >= 0.7 else False


def score(a: dict, b: dict, blind: bool = False) -> tuple[int, int, int] | None:
    """(Punkte, Punkte für den Vornamen, Belege als Bits wie in baende_netz.py); None = Widerspruch."""
    fs = forename_score(a["forename"], b["forename"])
    if fs is None:
        return None
    al = alliance_match(a["alliance_name"], b["alliance_name"]) if a["alliance_name"] and b["alliance_name"] else None
    if al is False and not blind:
        return None
    s, ev = fs, 0
    if al:
        s += 2; ev |= netz.ALLIANZ
    if a["k_occ"] and a["k_occ"] == b["k_occ"]:
        s += 2; ev |= netz.BERUF
    if a["k_st"] and a["k_st"] == b["k_st"]:
        s += 2; ev |= netz.STRASSE
        if a["k_no"] and a["k_no"] == b["k_no"]:
            s += 1; ev |= netz.NR
    return s, fs, ev


def evidence(fs: int, ev: int) -> str:
    return ";".join(([f"vorname+{fs}"] if fs else []) +
                    [n for n, b in (("allianz", netz.ALLIANZ), ("beruf", netz.BERUF), ("strasse", netz.STRASSE), ("nr", netz.NR)) if ev & b])


def tier(s: int) -> str:
    return "sicher" if s >= 6 else "wahrscheinlich" if s >= 4 else "möglich" if s >= 3 else ""


def name_key(r: dict) -> tuple[str, str, str]:
    return r["volume"], r["k_sur"], fold(r["forename"])[:3]


def treffer(von_bis: tuple[int, int]) -> tuple[array, Counter]:
    """Der beste Treffer je Eintrag und Band: flaches Feld (von, nach, Punkte, Vorname, Belege, Häufigkeit des Namens) …"""
    rows, vols, index, by_initial, freq, blind = G["rows"], G["vols"], G["index"], G["by_initial"], G["freq"], G["blind"]
    out, stats = array("i"), Counter()
    for i in range(*von_bis):
        a = rows[i]
        if not a["k_sur"]:
            continue
        ini, person, (_v, sur, vor) = initial(a["forename"]), a["entry_type"] == "person", name_key(a)
        for v in vols:
            if v == a["volume"] and a["tab"] != "berufe":
                continue  # im eigenen Band nur Berufsregister → Einwohner, für die Prüfung in baende_netz.py
            key = (v, a["municipality"], sur)
            pool = index.get(key)
            if not pool:
                continue
            best, doppelt = None, False
            for j in (by_initial.get((*key, ini), []) + by_initial.get((*key, ""), []) if ini else pool):
                sc = score(a, rows[j], blind)
                if not sc or not tier(sc[0]):
                    continue
                if person and not sc[1]:
                    continue  # Person ohne passenden Vornamen: kein Treffer
                if sc[1] and not sc[2] and len(pool) > 3:
                    continue  # nur der Vorname passt: nur bei seltenem Familiennamen
                if best is None or sc[0] > best[0][0]:
                    best, doppelt = (sc, j), False
                elif sc[0] == best[0][0]:
                    doppelt = True
            if best is None:
                continue
            if doppelt:
                if v == a["volume"]:
                    out.extend((i, i, 0, 0, 0, 0))  # mehrere Einwohner-Einträge passen gleich gut: für baende_netz.py vermerken
                else:
                    stats["mehrdeutig"] += 1
                continue
            (s, fs, ev), j = best
            vor_b = name_key(rows[j])[2]
            out.extend((i, j, s, fs, ev, max(freq[(v, sur, vor_b)], freq[(a["volume"], sur, vor_b)])))
    return out, stats


G: dict = {}  # für die Teilprozesse (fork)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prozesse", type=int, default=1, help="parallel rechnen (nur Linux: fork teilt den Speicher)")
    ap.add_argument("--blind", action="store_true",
                    help="nur messen: widersprechende Allianznamen nicht ausschliessen, sondern am Ergebnis zählen; schreibt nichts")
    ap.add_argument("--baende", help="nur diese Bände, durch Komma getrennt (Basel: 1841,1850,1862)")
    args = ap.parse_args()
    rows = load()
    if args.baende:
        rows = [r for r in rows if r["volume"] in args.baende.split(",")]
    by_initial = defaultdict(list)  # dazu der Anfangsbuchstabe des Vornamens: andere widersprechen sich immer
    index = defaultdict(list)  # (Band, Gemeinde, Name) → Einwohner-Einträge
    freq: Counter = Counter()
    for i, r in enumerate(rows):
        if r["tab"] in ("einwohner", "gemeinden"):
            index[(r["volume"], r["municipality"], r["k_sur"])].append(i)
            by_initial[(r["volume"], r["municipality"], r["k_sur"], initial(r["forename"]))].append(i)
            freq[name_key(r)] += 1
    vols = sorted({r["volume"] for r in rows})
    G.update(rows=rows, vols=vols, index=index, by_initial=by_initial, freq=freq, blind=args.blind)
    teile = [(s, min(s + 20_000, len(rows))) for s in range(0, len(rows), 20_000)]
    if args.prozesse > 1:
        gc.freeze()
        with multiprocessing.get_context("fork").Pool(args.prozesse) as pool:
            erg = pool.map(treffer, teile, chunksize=1)
    else:
        erg = [treffer(t) for t in teile]
    stats = sum((st for _o, st in erg), Counter())
    t = np.concatenate([np.frombuffer(o, np.int32).reshape(-1, 6) for o, _st in erg if o])
    del erg
    nr = {v: k for k, v in enumerate(vols)}
    band = np.array([nr[r["volume"]] for r in rows])
    bleibt = netz.pruefen(t[:, 0], t[:, 1], t[:, 3], t[:, 4], t[:, 5], band,
                          [int(v[:4]) for v in vols], [r["entry_type"] == "person" for r in rows],
                          [r["tab"] != "berufe" for r in rows])
    if args.blind:
        anderer = band[t[:, 0]] != band[t[:, 1]]
        messen(rows, t[anderer], bleibt[anderer])
        return
    stats["verworfen"] = int((~bleibt & (band[t[:, 0]] != band[t[:, 1]])).sum())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["entry_id", "other_volume", "other_id", "tier", "score", "evidence", "other_text"])
        for i, j, s, fs, ev, _h in t[bleibt].tolist():
            b = rows[j]
            stats[tier(s)] += 1
            n += 1
            w.writerow([rows[i]["entry_id"], b["volume"], b["entry_id"], tier(s), s, evidence(fs, ev), b["text"][:160]])
    print(f"{len(rows)} Einträge → {n} Treffer im anderen Band: " +
          ", ".join(f"{k} {v}" for k, v in stats.most_common()) + f" → {OUT}")


def messen(rows: list[dict], t: np.ndarray, bleibt: np.ndarray) -> None:
    """Fehler schätzen: Anteil widersprechender Allianznamen unter den Verweisen von Personen, bei denen beide einen tragen."""
    al = [bool(r["alliance_name"]) and r["entry_type"] == "person" for r in rows]
    al = np.array(al)
    z = np.flatnonzero(al[t[:, 0]] & al[t[:, 1]])
    falsch = np.array([alliance_match(rows[i]["alliance_name"], rows[j]["alliance_name"]) is False for i, j in t[z][:, :2].tolist()])
    for name, maske in (("vorher", np.ones(len(z), bool)), ("nachher", bleibt[z])):
        k = falsch[maske]
        print(f"{name}: {len(k)} Verweise mit zwei Allianznamen, widersprechend {k.sum()} = {k.mean():.2%}")
    print(f"richtige behalten: {(~falsch & bleibt[z]).sum() / (~falsch).sum():.1%}; alle Verweise {len(t)} → {bleibt.sum()}")


if __name__ == "__main__":
    main()
