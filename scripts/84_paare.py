"""84_paare.py — dieselbe Person 1896 und 1907, als Paare für «Vernetzte Schweiz».

    python scripts/84_paare.py        # nach 81_baende.py und 83_geprueft.py

Vernetzte Schweiz bündelt Einträge nur über höchstens fünf Jahre; zwischen den Lausanner Bänden liegen elf. Dieses
Skript wählt aus web/baende.csv die Paare aus, die auch über elf Jahre tragen, und schreibt data/csv/33_paare.csv.
Beide Einträge stehen im alphabetischen Teil und sind gegenseitig der beste Treffer, der Vorname passt, und dazu:

- **Allianzname** gleich («Candolfi-Recordon, Louis»); «veuve» darf dann auch nur in einem Band stehen.
- **Allianzname in zwei Schreibungen** («Porchet-Jeannin» / «Porchet-Janin», SIMILAR): zählt als gleich. Zwei wirklich
  verschiedene Allianznamen sind zwei Personen (oder eine zweite Ehe, die sich so nicht belegen lässt).
- **Ohne Allianznamen:** gleiche Hausnummer, oder ein Beruf, der nicht allzu häufig ist (MASSE: Dienstboten, Taglöhner,
  Studenten … brauchen die gleiche Strasse).
- **Allianzname nur in einem Band:** gleicher Beruf (nicht MASSE). Bei Frauen nicht: «Bolomey, Lina-Fanny» heisst nach
  der Heirat nicht «Bolomey-Demont», sondern «…-Bolomey».

Dazu kommen die Paare einer am HLS-Artikel geprüften Person (10_authority_links.csv). Die übrigen Waadtländer Gemeinden
stehen nur im Band 1907 und haben keine Paare. Stufe: «sicher» wie in web/baende.csv, sonst «wahrscheinlich» (auch was
dort «möglich» heisst, hat die Regel hier bestanden). Stichprobe am Text der Einträge: siehe README.
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from importlib import import_module
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
fold = import_module("81_baende").fold

CSV_DIR = Path("data/csv")
OUT = CSV_DIR / "33_paare.csv"
WIDOW = re.compile(r"\b(vve|ve|veuve)\b", re.I)
MASSE = re.compile(r"^(m\. ?|anc\. ?)?(dom(\.|est)|ménag|mén\.|journ(\.|al(\.|ier))|man(\.|œuv)|étud|empl|rent|commis|coutur|lingère|cuisin"
                   r"|volont|élève|bonne|portier|somm|femme|fille|repass)", re.I)
FEMININE = re.compile(r"\b(veuve|vve|ve|ménag\w*|couturière|lingère|rentière|institutrice|journalière|repasseuse|cuisinière|tailleuse|modiste)\b", re.I)
SIMILAR = 0.7
FIELDS = ["entry_id", "other_id", "tier", "evidence"]


def mutual(rows: list[dict]) -> dict[tuple[str, str], dict]:
    best = {r["entry_id"]: r for r in rows if "-einwohner-" in r["entry_id"] and "-einwohner-" in r["other_id"]}
    return {(a, r["other_id"]): r for a, r in best.items()
            if a < r["other_id"] and best.get(r["other_id"], {}).get("other_id") == a}


def women(entries: list[dict]) -> set[str]:
    """Erste Vornamen, die mehrheitlich mit weiblichem Beruf oder «veuve» vorkommen, gemessen an männlichen Berufen."""
    fem, all_ = Counter(), Counter()
    for e in entries:
        name = (fold(e["forename"].replace("-", " ")).split() or [""])[0]
        all_[name] += 1
        fem[name] += bool(FEMININE.search(e["text"]))
    return {n for n, k in all_.items() if n and fem[n] / k >= 0.25}


def keeps(r: dict, a: dict, b: dict, female: set[str]) -> bool:
    ev = r["evidence"].split(";")
    if not ev[0].startswith("vorname") or ("&" in a["text"]) != ("&" in b["text"]):
        return False
    if "allianz" in ev:
        return True
    if bool(WIDOW.search(a["text"])) != bool(WIDOW.search(b["text"])):
        return False
    x, y = fold(a["alliance_name"]), fold(b["alliance_name"])
    if x and y:
        return not ev[0].endswith("+1") and SequenceMatcher(None, x, y).ratio() >= SIMILAR
    mass = MASSE.search(a["occupation_raw"]) or MASSE.search(b["occupation_raw"])
    if x or y:
        first = (fold(a["forename"].replace("-", " ")).split() or [""])[0]
        return "beruf" in ev and not mass and first not in female and not ev[0].endswith("+1")
    if ev[0].endswith("+1"):
        return False
    return "nr" in ev or ("beruf" in ev and (not mass or "strasse" in ev))


def reviewed(links: list[dict]) -> set[tuple[str, str]]:
    """Je geprüfte Person der erste Einwohner-Eintrag jedes Bandes, mit dem des nächsten Bandes verbunden."""
    by = defaultdict(dict)
    for r in sorted(links, key=lambda r: r["entry_id"]):
        if r["hls_check"].startswith("bestätigt") and r["kind"] == "einwohner":
            by[r["qid"]].setdefault(r["volume"], r["entry_id"])
    out = set()
    for vols in by.values():
        ids = [vols[v] for v in sorted(vols)]
        out |= set(zip(ids, ids[1:]))
    return out


def main() -> None:
    def read(p):
        return list(csv.DictReader(Path(p).open(encoding="utf-8")))
    entries = {r["entry_id"]: r for r in read(CSV_DIR / "04_entries.csv")}
    female = women(list(entries.values()))
    out = {k: {"entry_id": k[0], "other_id": k[1], "tier": "sicher" if r["tier"] == "sicher" else "wahrscheinlich", "evidence": r["evidence"]}
           for k, r in mutual(read("web/baende.csv")).items() if keeps(r, entries[k[0]], entries[k[1]], female)}
    hls = reviewed(read(CSV_DIR / "10_authority_links.csv"))
    for a, b in hls:
        out[(a, b)] = {"entry_id": a, "other_id": b, "tier": "sicher", "evidence": "person geprüft"}
    for side in (0, 1):  # ein Eintrag steht höchstens in einem Paar
        twice = [k for k, n in Counter(k[side] for k in out).items() if n > 1]
        if twice:
            raise SystemExit(f"mehrfach gepaart: {twice}")
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out[k] for k in sorted(out))
    print(len(out), "Paare:", dict(Counter(r["tier"] for r in out.values())), "· davon geprüfte Personen:", len(hls))


if __name__ == "__main__":
    main()
