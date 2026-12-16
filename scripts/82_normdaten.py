"""82_normdaten.py — Kandidaten für Normdaten (HLS, Wikidata, GND) je Eintrag.

    python scripts/82_normdaten.py --vs ~/Repos/vernetzte-schweiz [--commit <sha>]

Quelle sind die Personenlisten von «Vernetzte Schweiz» am angegebenen Commit (Standard: HEAD):
- data/norm/hls_coverage.csv.gz: HLS-Personen mit Orten und Jahren (Wirkungs-, Wohn-, Sterbeort),
- data/ref/wikidata_persons.csv.gz: Wikidata-Personen mit Lebensdaten, GND, HLS-Nummer und Orten (BFS-Nummer),
- data/ref/municipalities_1914.csv: Gemeinde → BFS-Nummer.

Eine Person kommt für einen Eintrag in Frage, wenn sie mit der Gemeinde des Eintrags verbunden ist, im Jahr des
Bandes lebte und mindestens 18 war (soweit die Daten das sagen), der Familienname gleich ist und der Vorname passt
(gleich, Abkürzung oder Initiale). Stufen:
- **wahrscheinlich**: Vorname gleich oder Abkürzung, und im selben Verzeichnis des Bandes passt kein zweiter Eintrag
  ebenso gut (Einwohner und Berufsregister zählen getrennt, weil dieselbe Person in beiden steht);
  dazu muss der Beruf im Adressbuch zum Feld der Person passen (Politik, Bildung, Wirtschaft, Kunst; Stichwörter
  in FIT) oder der Familienname im Band selten sein (höchstens 3 Einträge);
- **möglich**: sonst, wenn Beruf oder Seltenheit passen (also auch bei blosser Initiale oder mehreren Einträgen).

Kein Kandidat wird, wer ein Handwerk ausübt, das dem Feld der Person widerspricht (HANDWERK: Sattlermeister August
Mühlebach ist nicht der Agronom), und wessen Initiale auf mehr als drei Einträge passt.

Das sind **ungeprüfte Kandidaten**; die Seite zeigt sie so an. Was am HLS-Artikel geprüft ist
(data/csv/10_authority_links.csv, scripts/83_geprueft.py), geht vor: bestätigt oder plausibel → Stufe **geprüft**,
falsch → kein Kandidat mehr. Ergebnis: web/normdaten.csv.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import importlib
import io
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
b = importlib.import_module("81_baende")
fold, forename_score = b.fold, b.forename_score

CSV_DIR = Path("data/csv")
OUT = Path("web/normdaten.csv")


def git_show(vs: Path, commit: str, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(vs), "show", f"{commit}:{path}"], check=True, capture_output=True).stdout


FIT = {  # Stichwörter im Beruf des Adressbuchs → passt zu diesen Feldern/Berufen der Normdaten
    "polit": r"rat|räth|ammann|präsident|fürspr|advokat|richter|regierung|depart|bundes|kanzler|sekretär|statthalter|oberst|major"
             r"|juge|conseill|syndic|député|avocat|notaire|préfet|municip|colonel|fédéral|chancel",
    "bildung": r"prof|dr\.|lehrer|rektor|biblioth|archiv|schul|pfarrer|seminar|chemiker|arzt|doktor"
               r"|docteur|médecin|instituteur|pasteur|recteur|collège|académ|universit",
    "wirtschaft": r"fabrik|kaufm|direktor|ingenieur|ingen|bank|verlag|buchdruck|handl|brauerei|hotel|gasthof|unternehm|inhaber|fabrikant|agent"
                  r"|banquier|négoc|fabricant|directeur|ingénieur|imprim|éditeur|hôtel|entrepren|commerç",
    "kunst": r"maler|musik|architekt|bildhauer|kunst|schriftst|redakt|photogr|sänger|komponist|theater"
             r"|peintre|musicien|architecte|sculpteur|rédact|photograph|chanteur|composit|théâtre|écrivain",
}
FIELD = {"polit": r"politi|juriste|avocat|richter|juge", "bildung": r"bildung|wissenschaft|religion|lehrer|enseign|médecin|arzt|universit",
         "wirtschaft": r"wirtschaft|beruf|ingénieur|ingenieur|entrepreneur|unternehm|banq", "kunst": r"künste|kunst|architect|archit|musi|peintre|maler|literat"}


HANDWERK = re.compile(r"sattler|tapezier|schuster|schuhmach|schreiner|schlosser|schmied|dreher|spengler|zimmermann|maurer"
                      r"|bäcker|metzger|schneider|coiffeur|taglöhn|handlanger|landarb|wickler|fuhrhalter|gärtner"
                      r"|sellier|tapissier|cordonnier|menuisier|serrurier|boulanger|boucher|tailleur|coiffeur|jardinier", re.I)


def contradicts(occupation: str, field: str) -> bool:
    """Handwerk im Adressbuch, aber das Feld der Person ist bekannt und nicht die Wirtschaft (oder die Politik)."""
    return bool(field and HANDWERK.search(occupation) and not re.search(f"{FIELD['wirtschaft']}|{FIELD['polit']}", field.lower()))


def reviewed() -> tuple[dict[str, dict], set[tuple[str, str]]]:
    """(Eintrag → geprüfte Verknüpfung, {(Eintrag, QID oder HLS-Nummer)} der als falsch erkannten)."""
    p = CSV_DIR / "10_authority_links.csv"
    ok, wrong = {}, set()
    for r in csv.DictReader(p.open(encoding="utf-8")) if p.exists() else ():
        verdict = r["hls_check"].split(":")[0]
        if verdict in ("bestätigt", "plausibel"):
            ok[r["entry_id"]] = r
        elif verdict == "falsch":
            wrong |= {(r["entry_id"], r["qid"]), (r["entry_id"], r["hls_id"])}
    return ok, wrong


def fits(occupation: str, field: str) -> bool:
    occ, fld = occupation.lower(), field.lower()
    return any(re.search(FIT[k], occ) and re.search(FIELD[k], fld) for k in FIT)


def full_given(w: dict) -> str:
    """Alle Vornamen aus dem Label («Johann Ludwig Spyri» → «Johann Ludwig»), Bindestrich als Trenner («Charles-Juste»
    passt zu «Charles»). Das Feld given nennt oft nur den ersten, und «Johann» passte zu «Joh. Bernhard» Spyri."""
    first = w["given"].split("|")[0]
    for fam in sorted(set(w["family"].split("|")), key=len, reverse=True):
        if fam and w["label"].endswith(" " + fam):
            g = w["label"][: -len(fam)].strip()
            if first and fold(g).startswith(fold(first)):
                return g.replace("-", " ")
    return first


def female_abbrev(entry_forename: str, given: str) -> bool:
    """«Joh.» im Eintrag, «Johanna» in den Normdaten: die Abkürzung steht ebenso für die männliche Form davor
    (Johann; auch Henr. → Henriette, Wilh. → Wilhelmina). «Joh. Bernhard» Spyri ist nicht Johanna Spyri."""
    ta, tb = fold(entry_forename).split(), fold(given).split()
    if not ta or not tb or len(ta[0]) >= len(tb[0]) or not tb[0].startswith(ta[0]):
        return False
    full = tb[0]
    # Stamm vor -ine/-ette muss ein Name sein (Joseph-ine, Henri-ette), nicht Anto-ine
    return any(full.endswith(s) and len(full) - len(s) >= (2 if s == "a" else 5) and full[: -len(s)].startswith(ta[0])
               for s in ("ette", "ine", "a"))


FEMALE = re.compile(r"\b(frau|fr\.|wwe|witwe|wittwe|jgfr|jungfer|fraulein|frl|mme|mlle|madame|veuve|vve|demoiselle)\b"
                    r"|\w(erin|arin|euse|iere|trice|esse)\b")


def year(s: str) -> int | None:
    m = re.match(r"-?\d{3,4}", s or "")
    return int(m.group(0)) if m else None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--vs", type=Path, required=True)
    ap.add_argument("--commit", default="HEAD")
    args = ap.parse_args()
    commit = subprocess.run(["git", "-C", str(args.vs), "rev-parse", args.commit], check=True,
                            capture_output=True, text=True).stdout.strip()

    entries = []
    for f in sorted(p.name for p in CSV_DIR.glob("04_*.csv") if "probe" not in p.name):  # Einwohner, Berufe, ggf. Gemeinden
        entries += [r for r in csv.DictReader((CSV_DIR / f).open(encoding="utf-8")) if r["entry_type"] == "person"]
    for r in entries:
        r["municipality"] = r.get("municipality") or Path.cwd().name.removeprefix("adressbuecher-").capitalize()
    munis = {r["municipality"] for r in entries if r["municipality"]}
    bfs = {}
    for r in csv.DictReader(io.StringIO(git_show(args.vs, commit, "data/ref/municipalities_1914.csv").decode())):
        # Bern und Zürich haben 1914 keine eigene BFS-Nummer in der Tabelle (leer); dann gilt die heutige, aber nur für
        # die Gemeinde, die heute so heisst (sonst nähme Höngg, 1934 eingemeindet, die 261 von Zürich).
        code = r["bfs"] or (r["bfs_today"] if r["name"] == r["name_today"] else "")
        if r["name"] in munis and code:
            bfs.setdefault(code, r["name"])
    vols = sorted({int(r["volume"]) for r in entries})

    # Personen je (Gemeinde, Familienname): [(Quelle, id, Vorname, Name, geb., gest., Jahre am Ort, qid, hls, gnd, Feld)]
    people = defaultdict(list)
    from_hls = defaultdict(list)  # (HLS-Nummer, Gemeinde) → ihre Einträge in people
    wd_by_hls = {}
    with gzip.open(io.BytesIO(git_show(args.vs, commit, "data/ref/wikidata_persons.csv.gz")), "rt", encoding="utf-8") as fh:
        wd = list(csv.DictReader(fh))
    for w in wd:
        if w["hls_id"]:
            wd_by_hls[w["hls_id"]] = w
    with gzip.open(io.BytesIO(git_show(args.vs, commit, "data/norm/hls_coverage.csv.gz")), "rt", encoding="utf-8") as fh:
        for h in csv.DictReader(fh):
            for p in h["places"].split(";"):
                parts = p.split("|")
                if len(parts) >= 3 and parts[0] in munis:
                    toks = h["name"].split()
                    if len(toks) < 2:
                        continue
                    w = wd_by_hls.get(h["hls_id"], {})
                    people[(parts[0], fold(toks[-1]))].append(hp := {
                        "src": "hls", "given": " ".join(toks[:-1]), "name": h["name"], "birth": year(h["birth"]),
                        "death": year(h["death"]), "from": int(parts[1]), "to": int(parts[2]), "hls": h["hls_id"],
                        "qid": w.get("qid", ""), "gnd": w.get("gnd", ""), "field": h["fields"]})
                    from_hls[(h["hls_id"], parts[0])].append(hp)
    for w in wd:
        places = {x.split(":")[1] for x in w["places"].split("|") if ":" in x}
        for code in places & set(bfs):
            given = full_given(w)
            occ = w["occupations"].split("|")[-1] if w["occupations"] else ""
            if hps := from_hls.get((w["hls_id"], bfs[code])):
                # dieselbe Person an diesem Ort auch im HLS: Beruf aus beiden (Francis Isoz: HLS «Wirtschaft und Beruf»,
                # Wikidata «architect»). Die Wikidata-Kopie bleibt, weil sie ohne Jahre am Ort gilt (Otto Dorer, Baden).
                for hp in hps:
                    if occ and occ not in hp["field"]:
                        hp["field"] = f"{hp['field']}|{occ}" if hp["field"] else occ
                occ = hps[0]["field"]
            for fam in set(w["family"].split("|")):
                if fam and given:
                    people[(bfs[code], fold(fam))].append({
                        "src": "wikidata", "given": given, "name": w["label"], "birth": year(w["birth"]),
                        "death": year(w["death"]), "from": None, "to": None, "hls": w["hls_id"], "qid": w["qid"],
                        "gnd": w["gnd"], "field": occ})

    n_sur = Counter((e["volume"], e["municipality"], fold(e["surname"])) for e in entries)
    cand = defaultdict(list)  # (Person-Schlüssel, Band) → [(Punkte, Eintrag)]
    for e in entries:
        vol = int(e["volume"])
        for p in people.get((e["municipality"], fold(e["surname"]).replace(" ", "")), []):
            if p["birth"] and vol - p["birth"] < 18 or p["death"] and p["death"] < vol:
                continue
            if p["from"] and not (p["from"] - 5 <= vol <= p["to"] + 5):
                continue
            fs = forename_score(e["forename"], p["given"])
            if not fs:
                continue
            if fs == 2 and female_abbrev(e["forename"], p["given"]) and not FEMALE.search(
                    fold(" ".join((e["title"], e.get("civil_status", ""), e["occupation_raw"], e["heading"])))):
                fs = 1  # wie eine Initiale; nur wenn der Eintrag selbst eine Frau nennt, gilt die Abkürzung voll
            key = p["hls"] or p["qid"]
            if any(c[1] is e for c in cand[(key, vol)]):
                continue  # dieselbe Person aus HLS und Wikidata: ein Eintrag zählt nur einmal (HLS zuerst)
            p = {**p, "ntok": min(len(e["forename"].split()), len(p["given"].split()))}  # passende Vornamen
            cand[(key, vol)].append((fs, e, p))
    ok, wrong = reviewed()
    out, stats = {}, Counter()
    for (key, vol), cs in cand.items():
        cs.sort(key=lambda c: -c[0])
        best = cs[0][0]
        top = [c for c in cs if c[0] == best]
        per_sec = Counter(e["section"] for _fs, e, _p in top)
        for fs, e, p in top:
            if e["entry_id"] in ok or {(e["entry_id"], p["qid"]), (e["entry_id"], p["hls"])} & wrong:
                continue
            if fs < 2 and per_sec[e["section"]] > 3:
                continue  # eine Initiale, die auf viele passt, sagt nichts
            # dieselbe Person steht oft im Einwohnerverzeichnis und im Berufsregister: eindeutig je Verzeichnis genügt
            occ = " ".join((e["title"], e["occupation_raw"], e["heading"]))
            if contradicts(occ, p["field"]):
                continue
            fit = fits(occ, p["field"])
            rare = n_sur[(e["volume"], e["municipality"], fold(e["surname"]))] <= 3
            if fs >= 2 and per_sec[e["section"]] == 1 and (fit or rare):
                t = "wahrscheinlich"
            elif fit or rare:
                t = "möglich"
            else:
                continue  # häufiger Name und der Beruf passt nicht: zu unsicher
            prev = out.get(e["entry_id"])
            if prev and (prev["tier"] == "wahrscheinlich" or t == "möglich"):
                if prev["hls_id"] != p["hls"] or prev["qid"] != p["qid"]:
                    prev["tier"] = "möglich"; prev["note"] = "mehrere Personen möglich"
                    if p["ntok"] > prev["ntok"]:  # «J. L.» Spyri: Johann Ludwig vor Johanna nennen
                        prev.update(label=p["name"], life=f"{p['birth'] or ''}–{p['death'] or ''}", hls_id=p["hls"],
                                    qid=p["qid"], gnd=p["gnd"], field=p["field"][:80], source=p["src"], ntok=p["ntok"])
                continue
            out[e["entry_id"]] = {"entry_id": e["entry_id"], "tier": t, "label": p["name"],
                                  "life": f"{p['birth'] or ''}–{p['death'] or ''}", "hls_id": p["hls"], "qid": p["qid"],
                                  "gnd": p["gnd"], "field": p["field"][:80], "source": p["src"], "note": "",
                                  "ntok": p["ntok"]}
    for eid, r in ok.items():
        out[eid] = {"entry_id": eid, "tier": "geprüft", "label": r["label"], "life": f"{r['birth']}–{r['death']}",
                    "hls_id": r["hls_id"], "qid": r["qid"], "gnd": r["gnd"], "field": r["wd_occupations"][:80],
                    "source": "hls" if r["hls_id"] else "wikidata", "note": r["hls_check"]}
    for r in out.values():
        stats[r["tier"]] += 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        fields = ["entry_id", "tier", "label", "life", "hls_id", "qid", "gnd", "field", "source", "note"]
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(out.values(), key=lambda r: r["entry_id"]))
    (OUT.parent / "normdaten_source.txt").write_text(
        f"web/normdaten.csv aus thodel/vernetzte-schweiz @ {commit}\n(data/norm/hls_coverage.csv.gz, "
        "data/ref/wikidata_persons.csv.gz, data/ref/municipalities_1914.csv) mit scripts/82_normdaten.py; "
        "Stufe «geprüft» aus data/csv/10_authority_links.csv, sonst ungeprüfte Kandidaten\n", encoding="utf-8")
    print(f"{len(entries)} Personen-Einträge, {sum(len(v) for v in people.values())} Normdaten-Personen an "
          f"{len(munis)} Gemeinden → {len(out)} Einträge mit Kandidat: " + ", ".join(f"{k} {v}" for k, v in stats.items()))


if __name__ == "__main__":
    main()
