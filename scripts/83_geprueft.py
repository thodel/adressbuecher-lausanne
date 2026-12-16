"""83_geprueft.py — am HLS-Artikel geprüfte Personen → data/csv/10_authority_links.csv.

    python scripts/83_geprueft.py --vs ~/Repos/vernetzte-schweiz [--commit <sha>]

Quelle ist data/csv/32_hls_check.csv, von Hand geführt: je Person das Urteil, die Einträge (entry_ids, mit Leerschlag
getrennt) und der Grund. Geprüft wird gegen den HLS-Artikel (Beruf, Ort, Jahre, Ehefrau = Allianzname).

- bestätigt  → Stufe «wahrscheinlich»: mindestens ein eigenes Merkmal neben dem Namen stimmt (Beruf mit Ort, Amt, Ehefrau)
- plausibel  → Stufe «wahrscheinlich»: nichts widerspricht, aber das HLS belegt Ort oder Beruf im Jahr nicht
(die höchste Stufe, die Aarau, Basel und Vernetzte Schweiz kennen; das Urteil steht in hls_check)
- falsch     → Stufe «verworfen»: bleibt stehen, damit 82_normdaten.py den Kandidaten nicht wieder vorschlägt

Lebensdaten, QID und GND kommen aus der Personenliste von Vernetzte Schweiz (data/ref/wikidata_persons.csv.gz). Die
Datei 10 hat die gleichen Spalten wie in den übrigen Städten; Vernetzte Schweiz übernimmt sie am Pin.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import subprocess
from collections import Counter
from pathlib import Path

CSV_DIR = Path("data/csv")
TIER = {"bestätigt": "wahrscheinlich", "plausibel": "wahrscheinlich", "falsch": "verworfen"}
FIELDS = ["entry_id", "kind", "volume", "surname", "forename", "occupation", "origin", "qid", "label", "birth", "death",
          "hls_id", "gnd", "wd_description", "wd_occupations", "evidence", "score", "n_candidates", "tier",
          "hls_origins", "hls_head", "hls_check"]


def build(checks: list[dict], entries: dict[str, dict], persons: dict[str, dict]) -> list[dict]:
    rows, taken = [], {}
    for c in checks:
        tier = TIER[c["verdict"]]
        p = persons.get(c["hls_id"] or c["qid"])
        if not p:
            raise SystemExit(f"{c['name']}: nicht in der Personenliste von Vernetzte Schweiz")
        for eid in c["entry_ids"].split():
            e = entries[eid]  # unbekannte entry_id: abbrechen, nicht stillschweigend auslassen
            if tier != "verworfen" and taken.setdefault(eid, c["name"]) != c["name"]:
                raise SystemExit(f"{eid}: zwei Personen ({taken[eid]}, {c['name']})")
            rows.append({
                "entry_id": eid, "kind": e["section"], "volume": e["volume"],
                "surname": "-".join(x for x in (e["surname"], e["alliance_name"]) if x), "forename": e["forename"],
                "occupation": e["occupation_raw"] or (e["heading"] if e["section"] in ("berufe", "gemeinden") else ""),
                "origin": e["origin_raw"], "qid": p["qid"], "label": p["label"], "birth": p["birth"][:4],
                "death": p["death"][:4], "hls_id": c["hls_id"], "gnd": p["gnd"],
                "wd_occupations": p["occupations"], "evidence": "HLS-Artikel gelesen" if c["hls_id"] else "von Hand geprüft",
                "score": "", "n_candidates": "1", "tier": tier, "hls_check": f"{c['verdict']}: {c['note']}"})
    return sorted(rows, key=lambda r: (r["entry_id"], r["qid"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--vs", type=Path, required=True)
    ap.add_argument("--commit", default="HEAD")
    args = ap.parse_args()
    entries = {}
    for f in ("04_entries.csv", "04_berufe.csv", "04_gemeinden.csv"):
        entries |= {r["entry_id"]: r for r in csv.DictReader((CSV_DIR / f).open(encoding="utf-8"))}
    raw = subprocess.run(["git", "-C", str(args.vs), "show", f"{args.commit}:data/ref/wikidata_persons.csv.gz"],
                         check=True, capture_output=True).stdout
    persons = {}
    with gzip.open(io.BytesIO(raw), "rt", encoding="utf-8") as fh:
        for w in csv.DictReader(fh):
            persons[w["qid"]] = w
            if w["hls_id"]:
                persons[w["hls_id"]] = w
    checks = list(csv.DictReader((CSV_DIR / "32_hls_check.csv").open(encoding="utf-8")))
    rows = build(checks, entries, persons)
    with (CSV_DIR / "10_authority_links.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, restval="")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "Verknüpfungen:", dict(Counter(r["tier"] for r in rows)),
          "·", len({r["qid"] for r in rows if r["tier"] != "verworfen"}), "Personen")


if __name__ == "__main__":
    main()
