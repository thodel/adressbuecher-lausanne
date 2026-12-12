"""05_rues.py — Strassen- und Häuserverzeichnis 1907 («Indication des immeubles de la ville … avec les noms des
propriétaires ou gérants et des habitants», Bild 429–562) → data/csv/05_rues_1907.csv.

    python scripts/05_rues.py

Liest die Lesung von qwen3.8 (data/qwen/1907/entries.csv, ganzer Band gelesen) und schreibt je Bewohner und je
Eigentümer eine Zeile: Strasse (Kopf), Nummer wie gedruckt und aufgelöst, Hausname, Eigentümer (mit Gérant),
Rolle, Namensfelder, Zusätze. Die Lesung bleibt unverändert; Vorbild ist scripts/05_haeuser.py in
adressbuecher-bern.

Aufbau im Buch (Bild 429, am Bild geprüft):

    ACADÉMIE (rue de l').                     ← Strassenkopf, fett in Versalien, Art in Klammern; teils «TRAMWAY.»
    1 Michoud hoirie.                          ← Nummer, Eigentümer fett (Legende: «noms des propriétaires ou gérants»)
       Doy Marie, veuve.                       ← Bewohner, eingerückt, ohne Nummer
    2 Hurni Hoirie (Krayenbuhl, not., G.).     ← Gérant in Klammern, «G.»
    5-6-7 Société immobilière … (… G.).        ← mehrere Häuser eines Eigentümers;
       5 Bugnon, veuve …                       ←   darunter die einzelnen Nummern mit ihren Bewohnern (nicht fett)
    Villa Cyrano. Ferraris & Brunschwig.       ← Hausname kursiv, dann Eigentümer (Häuser ohne Nummer)
    (Voir Avenue d'Ouchy. Nos impairs 53 à 63) ← Verweis, kein Eintrag

Legende (Bild 429): Ap. = Appartement, At. = Atelier, B. = Bureau, M. = Magasin, G. = Gérant,
O. = Occupant la maison entière. Die Zusätze am Zeilenende stehen in `marks` («Ap;M»).

Die Lesung ist von Seite zu Seite anders gegliedert: Strassenköpfe, Hauszeilen und Hausnamen stehen mal in
`heading`, mal im `text`, mal (Strassenkopf) nur im Feld `street`. Darum zählt ein `heading` nur dort, wo es sich
ändert (eine neue gedruckte Zeile); steht im Kopf eine Hauszeile mit Eigentümer, wird sie als eigene Zeile
ausgegeben (entry_id mit «h»), denn der `text` der ersten Zeile darunter ist dann schon ein Bewohner.

Wer Eigentümer ist, sagt im Buch der Fettdruck, den die Lesung nicht hat. Die Regel hier: die erste Person einer
Hauszeile (Nummer vorn oder Hausname vorn) ist Eigentümer oder Gérant (`role` = proprietaire), alle folgenden
sind Bewohner (habitant). Ausnahme: eine einzelne Nummer innerhalb der Nummern der vorigen Hauszeile («5» unter
«5-6-7») beginnt keine neue Hauszeile; die Person dort ist Bewohnerin des Hauses 5.

Bild 423–428 sind das Strassenregister mit Planquadraten, «Partant de / Aboutissant à», Tramway und die
«Localités rurales»; aus dem Register kommt hier nur die Strassenart für Köpfe ohne Klammer («BARRE» →
«rue de la»). Bild 563–588 ist eine eigene Liste der Landhäuser und Villen («Abeille (l'), propr. Hoffet, …»),
Bild 589 folgen die Behörden; beides gehört nicht zum Häuserverzeichnis.
"""
from __future__ import annotations

import csv
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import convert  # noqa: E402  FIRM, WIDOW, METHOD wie bei den Einwohnern

ROOT = Path(__file__).resolve().parents[1]
QWEN = ROOT / "data" / "qwen"
CSV_DIR = ROOT / "data" / "csv"
VOLUME = "1907"
PAGES = (429, 562)  # am Bild geprüft: 429 Titel und Legende, 562 letzte Seite (danach Liste der Landhäuser)
INDEX_PAGES = (423, 427)  # Strassenregister mit Planquadraten
HEADS_CSV = ROOT / "data" / "ref" / "rues_1907_koepfe.csv"  # von der Lesung ausgelassene Köpfe, am Bild nachgetragen


def load_missing_heads() -> dict[tuple[int, int], str]:
    """(Bild, seq der ersten Zeile unter dem Kopf) → Kopf wie gedruckt."""
    if not HEADS_CSV.exists():
        return {}
    with HEADS_CSV.open(encoding="utf-8") as fh:
        return {(int(r["page"]), int(r["seq"])): r["head"] for r in csv.DictReader(fh)}


MISSING_HEADS = load_missing_heads()

FIELDS = ["entry_id", "volume", "page", "section", "line_from", "line_to", "street_raw", "street_name", "street_type",
          "street_label", "building_no", "nos", "house_name", "owner_text", "gerant", "role", "entry_type", "surname",
          "alliance_name", "forename", "civil_status", "occupation_raw", "marks", "heading", "parse_method",
          "parse_confidence", "text", "municipality", "qa_flags"]

# Strassenkopf: Versalien vorn (mind. drei Grossbuchstaben), «St-FRANÇOIS», «L'ÉLYSÉE», «W. FRAISSE»
UP = "A-ZÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŒ"
HEAD = re.compile(rf"^(?:(?:St|Ste|W|H|L)[-.'’]\s?)?[{UP}][{UP}'’\- ]{{2,}}(?:[ ,.(]|$)")
NOT_STREET = re.compile(r"^(?:TRAMWAYS?|FUNICULAIRE|POSTE|ATELIERS DE CONSTRUCTION)\b")
NOTE = re.compile(r"\s*(?:[—–-]\s*)?\(?\b(TRAMWAYS?|POSTE|FUNICULAIRE)\b\)?\.?")
SKIP = re.compile(r"^\(?\s*Voir\b|^TRAMWAYS?\b|^FUNICULAIRE\b|^\(Station\b|^\(Bâtiments? en construction", re.I)
CONT = re.compile(r"^(Hangar|Dépôt|Entrepôt|Remise)s?\.?$")
GERANT_ONLY = re.compile(r"^\((?P<g>[^()]*\bG\.?\s*\)?)\)?\.?$")
# Hausnummern vorn: «15-16», «14-14bis», «6, 7, 8, 9-10», «7 à 12», «4, 5 et 5 bis.», «1 2 et 3», «6b»
NUM = r"\d{1,3}(?:\s?(?:bis|ter|[a-d])(?![\w'’]))?"
NUMS = re.compile(rf"^(?P<n>{NUM}(?:\s*(?:-|à|,|et|\s)\s*{NUM})*)(?:\s*[.,])?\s+(?=\S)")
LETTER = re.compile(r"^(?P<n>[A-E])\s+(?=[A-ZÀ-Ý])")
MARK = re.compile(r"(?:(?<=[.,])|(?<=\bet))\s+(Ap|At|M|B|O|A)\.?(?=\s*(?:(?:et|,)\s*(?:Ap|At|M|B|O|A)\.?\s*)*$)")
GERANT = re.compile(r"\(([^()]*?)[,.]?\s*\bG(?:r)?\.?\s*\)\.?")
HOUSE_WORD = re.compile(
    r"^(?:Villas?|Chalets?|Clos|Maisons?|Château|Campagne|Pension|Hôtel|Petite?s?|Grande?s?|La|Le|Les|L['’]|Mon|Ma|"
    r"Bel|Belle|Beau|Bon|Bois|Pré|Prés|Champ|Sous|Haut|Joli|Riant|Rose|Val|Temple|Usine|Hangar|Ecole|École|Collège|"
    r"Hôpital|Cercle|Kiosque|Tour|Moulin|Ferme|Domaine|Square|Bâtiment|Immeuble|Remise|Grange|Pavillon|Abattoirs?|"
    r"Chantier|Douanes?|Asile|Eglise|Église|Chapelle|Casernes?|Palais|Pavillons?|Cottage|Castel|Manoir|Bains?|Plaisance)"
    r"(?=[\s'’]|$)")
SURNAME_PARTICLE = re.compile(r"^(?:(?:de|De|du|Du|des|von|Von|van|Van|de la|De la|d['’]|D['’]|di|Di|da|Da|del|Del|le|Le|la|La|St-|Ste-)\s*)+")
CIVIL = re.compile(r"^(?:veuve|Vve|vve|dame|demoiselles?|Mlle|miss|hoirs?|hoirie|frères|sœurs|soeurs|fils|indivision)\b.*", re.I)
PUBLIC = re.compile(r"^(?:Commune de Lausanne|Etat de Vaud|État de Vaud|Confédération|Etat\b|Commune\b|Bourgeoisie|"
                    r"Douanes fédérales|Administration|Postes|Ville de Lausanne|C\. F\. F\.|Chemins de fer)", re.I)


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower().replace("œ", "oe").replace("æ", "ae"))
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


# ----------------------------------------------------------------------------------------------- Strassen

def street_index(rows: list[dict]) -> dict[str, str]:
    """Strassenregister (Bild 423–427): «Barre (rue de la). — B. C. 4.» → {«barre»: «rue de la»}."""
    out = {}
    for r in rows:
        m = re.match(r"^([A-ZÀ-Ý][^()—]{1,40}?)\s*\(([^)]{2,30})\)\.", clean(r["text"]))
        if m and re.match(r"^(?:rue|avenue|av\.|chemin|place|route|ruelle|escaliers?|sentier|passage|chaussée|"
                          r"promenade|esplanade|quartier|square|boulevard|placette|quai|hameau)\b", m.group(2), re.I):
            out.setdefault(fold(m.group(1)), m.group(2).strip())
    return out


def parse_head(h: str, index: dict[str, str]) -> dict | None:
    """Strassenkopf → {raw, name, type, label, note}; None, wenn h kein Kopf ist."""
    h = clean(h)
    if not HEAD.match(h) or NOT_STREET.match(h):
        return None
    note = " ".join(sorted({m.group(1).upper().rstrip("S") for m in NOTE.finditer(h)}))
    raw = NOTE.sub("", h).strip(" .—–-")
    raw = re.sub(r"\s*\.\s*$", "", raw)
    m = re.match(r"^(?P<name>[^()]+)\s*(?:\((?P<type>[^)]*)\))?\s*(?P<rest>.*)$", raw)
    name, typ, rest = clean(m.group("name")).strip(" .,"), clean(m.group("type") or ""), clean(m.group("rest")).strip(" .,")
    if not name or len(re.sub(r"[^A-Za-zÀ-ÿ]", "", name)) < 3:
        return None
    sub = ""
    if typ and (re.search(r"\s[A-ZÀ-Ý]", typ) or re.match(r"^(?:hameau|poste)$", typ, re.I)
                or typ[:1].isupper() and not re.match(TYPES, typ, re.I)) and typ != "Derrière":
        sub, typ = typ, ""  # «CHAILLY (Chemin des Mayoresses)», «LA SALLAZ (hameau)»: Ortsteil, Art in Klammern
    nice = title_fr(re.sub(r"^(.+?),\s*(.+)$", r"\2 \1", name))  # «RAMBERT, EUGÈNE» → «Eugène Rambert»
    if typ == "Derrière":  # «BOURG (Derrière)» → «Derrière-Bourg»
        nice, typ = f"Derrière-{nice}", ""
    if typ and not re.match(TYPES, typ, re.I):
        rest, typ = f"({typ}) {rest}".strip(), ""
    if re.search(r"\bde$", typ) and nice.startswith("L'"):
        nice = "l'" + nice[2:]
    raw = f"{name} ({m.group('type')})" if m.group("type") else name
    if not typ and not sub:
        typ = index.get(fold(name), "")
    kind = typ.split()[0].rstrip(".").lower() if typ else ""
    kind = {"av": "avenue", "escalier": "escaliers"}.get(kind, kind)
    typ = re.sub(r"^av\.", "avenue", typ[:1].lower() + typ[1:])
    if typ and re.fullmatch(r"[\w.]+", typ):  # «(rue)», «(avenue)»: «rue Fabre»
        label = f"{typ.lower()} {nice}"
    elif typ and re.search(r"['’]$", typ):  # «(rue de l')»: «rue de l'Académie»
        label = f"{typ}{nice}"
    elif typ:
        label = f"{typ} {nice}"
    else:
        label = nice
    if sub:
        label = f"{label}, {sub}"
        kind = kind or (sub.split()[0].lower() if re.match(TYPES, sub, re.I) else "")
    if rest:
        label = f"{label} {title_fr(rest) if rest.isupper() else rest}"
    return {"raw": raw, "name": nice, "type": kind, "label": label, "note": note, "typed": bool(m.group("type"))}


TYPES = (r"^(?:rue|avenue|av\.|chemin|place|route|ruelle|escaliers?|sentier|passage|chaussée|promenade|esplanade|"
         r"quartier|square|boulevard|placette|quai|hameau)(?!\w)")
PARTICLES = {"de", "du", "des", "la", "le", "les", "et", "à", "sur", "sous", "en"}


def title_fr(s: str) -> str:
    """«ESCALIER-DU-MARCHÉ» → «Escalier-du-Marché», «DE LA HARPE» → «De la Harpe», «L'ÉLYSÉE» → «L'Élysée»."""
    out = []
    for i, w in enumerate(re.split(r"(\s+|-|['’])", s.lower())):
        if not w or re.fullmatch(r"\s+|-|['’]", w):
            out.append(w)
            continue
        first = not "".join(out).strip()
        after_apos = bool(out) and out[-1] in ("'", "’")
        if (w in PARTICLES or w in ("l", "d")) and not first and not after_apos:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return "".join(out)


# ----------------------------------------------------------------------------------------------- Nummern

def expand_nos(s: str) -> list[str]:
    """«5-6-7» → 5;6;7, «7 à 12» → 7…12, «14-14bis» → 14;14bis, «4, 5 et 5 bis» → 4;5;5bis, «33-35» → 33;35.
    Ein Bindestrich zählt die Nummern auf (gedruckt sind Paare wie «18-20» auf einer Strassenseite); nur «à» ist
    eine Spanne."""
    s = clean(s).strip(" .,")
    out: list[str] = []
    parts = re.split(r"\s*(?:-|,|\bet\b|\s)\s*(?=\d|à)|\s*(?=à)", s)
    prev = None
    span = False
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if p.startswith("à"):
            span, p = True, p[1:].strip()
            if not p:
                continue
        m = re.fullmatch(r"(\d{1,3})\s?(bis|ter|[a-d])?", p)
        if not m:
            if re.fullmatch(r"(bis|ter|[a-d])", p) and prev:  # «5 bis» getrennt geschrieben
                out[-1] = out[-1] + p
            continue
        n = int(m.group(1))
        if span and prev is not None and n > prev and n - prev <= 40:
            out += [str(i) for i in range(prev + 1, n)]
        out.append(f"{n}{m.group(2) or ''}")
        prev, span = n, False
    return list(dict.fromkeys(out))


def split_nos(text: str) -> tuple[str, str]:
    """Nummern vorn → (wie gedruckt, Rest)."""
    t = clean(text)
    m = NUMS.match(t)
    if not m:
        return "", t
    n = m.group("n").strip()
    if re.search(r"\s(?:\d|à)", n) is None and re.search(r"\d\s+\d", n):
        pass
    return n, t[m.end():].strip()


# ----------------------------------------------------------------------------------------------- Zeilen

def house_prefix(rest: str, model_street: str = "", model_surname: str = "") -> tuple[str, str]:
    """«Villa Cyrano. Ferraris & Brunschwig.» → («Villa Cyrano», «Ferraris & Brunschwig.»); sonst («», rest).
    «Les Bégonias 1 et 2. Favre-Bovard» → Hausname mit Nummern."""
    m = re.match(r"^(?P<h>[^.,;()&]{2,48}?)(?:,\s*(?P<n>[\d, eta-dbis]+))?\.\s+(?P<r>\S.*)$", rest)
    if not m:
        return "", rest
    h, r = m.group("h").strip(), m.group("r").strip()
    if m.group("n"):
        h = f"{h} {m.group('n').strip()}"
    if re.fullmatch(r"(?:(?:Ap|At|M|B|O|A|G)\.?\s*(?:et|,)?\s*)+|Café.*|Epicerie.*|Fab\..*|&.*", r):
        return "", rest  # «Pittet Lucien et Henri. M. et Ap.»: Zusätze, kein Haus
    words = h.split()
    last = re.sub(r"[^\wÀ-ÿ]", "", words[-1])
    ms = clean(model_street).rstrip(".")
    if ms and fold(ms) == fold(h):
        return h, r
    if ". " in model_surname and fold(model_surname.split(". ")[0]) == fold(h):  # «Villamont. de Puckler»
        return h, r
    if HOUSE_WORD.match(h) and not (len(words) == 2 and len(last) <= 2):
        return h, r
    if len(words) == 1 and len(last) >= 4 and r[:1].isupper() and fold(model_surname) != fold(h) \
            and not re.match(r"^(?:Confiserie|Café|Epicerie|Boulangerie|Pension|Hôtel|Salle|Remise|Hangar)\b", r):
        return h, r  # «Verdonnet. Paschoud & Dessemontet»
    if re.search(r"\d", h) and HOUSE_WORD.match(h):
        return h, r
    if len(words) >= 2 and re.search(r"\s(?:d['’]|de |du |des |la |le |aux? )", h) and not SURNAME_PARTICLE.match(h) \
            and r[:1].isupper():
        return h, r  # «Bouton d'Or. Hahnemann», «Clos de Bulle»
    return "", rest


def take_marks(s: str) -> tuple[str, list[str]]:
    """Zusätze am Ende («… épicier. Ap. et M.») → (Text ohne Zusätze, [Ap, M])."""
    s = clean(s)
    m = MARK.search(s)
    if not m:
        return s, []
    tail = s[m.start():]
    marks = [x for x in re.findall(r"\b(Ap|At|M|B|O|A)\b\.?", tail)]
    head = s[:m.start()].rstrip()
    head = re.sub(r"\s+et$", "", head).rstrip()
    return head, list(dict.fromkeys(marks))


def take_gerant(s: str) -> tuple[str, str]:
    m = GERANT.search(s)
    if not m:
        return s, ""
    return clean(s[:m.start()] + " " + s[m.end():]).strip(), clean(m.group(1)).strip(" ,.")


def split_name(s: str) -> dict:
    """Eigene Zerlegung für Zeilen ohne passende Felder der Lesung: «Du Plessis Théophile, rentier, Cité Derrière 2.»
    → surname Du Plessis, forename Théophile, occupation rentier."""
    s, _ = take_gerant(s)
    s, _ = take_marks(s)
    s = re.sub(r"\([^()]*\)", " ", s)
    parts = [p.strip(" .") for p in clean(s).split(",") if p.strip(" .")]
    out = {"surname": "", "alliance_name": "", "forename": "", "civil_status": "", "occupation_raw": ""}
    if not parts:
        return out
    first = parts[0]
    if convert.FIRM.search(first) or PUBLIC.match(first) or re.match(r"^Soci[ée]t[ée]|^Soc\.", first):
        out["surname"] = first
    else:
        m = SURNAME_PARTICLE.match(first)
        pre = m.group(0) if m else ""
        words = first[len(pre):].split()
        if words:
            sur = pre + words[0]
            civ = re.search(r"\s(hoirs?|hoirie|frères|sœurs|veuve|fils)\b.*$", " ".join(words[1:]) and " " + " ".join(words[1:]) or "")
            rest = " ".join(words[1:])
            if civ:
                out["civil_status"] = civ.group(0).strip()
                rest = rest[:len(rest) - len(civ.group(0).strip())].strip()
            if "-" in sur and not pre and re.match(r"^[A-ZÀ-Ý][^-]+-[A-ZÀ-Ý]", sur):
                sur, out["alliance_name"] = sur.split("-", 1)
            out["surname"], out["forename"] = sur, rest
        else:
            out["surname"] = first
    for p in parts[1:]:
        if CIVIL.match(p) and not out["civil_status"]:
            out["civil_status"] = p
        elif not out["occupation_raw"] and p[:1].islower():
            out["occupation_raw"] = p
    return out


def entry_type(name: str, text: str) -> str:
    if PUBLIC.match(name) or PUBLIC.match(text):
        return "behoerde"
    if (convert.FIRM.search(f"{name} {text[:60]}") or re.match(r"^Soci[ée]t[ée]|^Soc\.", name)) \
            and not convert.WIDOW.search(text):
        return "firma"
    return "person"


def person_fields(r: dict | None, rest: str) -> tuple[dict, list[str]]:
    """Namensfelder der Lesung, wenn der Familienname vorn im Rest steht; sonst eigene Zerlegung."""
    own = split_name(rest)
    if r is None:
        return own, ["name_selbst"]
    sur = clean(r["surname"])
    if sur and fold(rest).startswith(fold(sur)) and ". " not in sur:
        occ, _ = take_marks(clean(r["occupation"]))
        occ = re.sub(r"^\(.*\)$", "", occ).strip(" .")
        return {"surname": sur, "alliance_name": clean(r["alliance_name"]), "forename": clean(r["forename"]).strip(" .,"),
                "civil_status": clean(r["civil_status"]) or own["civil_status"],
                "occupation_raw": occ}, []
    return own, ["name_selbst"]


# ----------------------------------------------------------------------------------------------- Band

def load_rows() -> list[dict]:
    with (QWEN / VOLUME / "entries.csv").open(encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if INDEX_PAGES[0] <= int(r["page"]) <= PAGES[1]]
    rows.sort(key=lambda r: (int(r["page"]), float(r["seq"])))
    return rows


def convert_rues(rows: list[dict] | None = None) -> tuple[list[dict], Counter]:
    rows = load_rows() if rows is None else rows
    index = street_index([r for r in rows if INDEX_PAGES[0] <= int(r["page"]) <= INDEX_PAGES[1]])
    rows = [r for r in rows if PAGES[0] <= int(r["page"]) <= PAGES[1]]
    out: list[dict] = []
    stats: Counter = Counter()
    street: dict | None = None
    house = {"no": "", "nos": [], "name": "", "owner": "", "gerant": "", "sub": ""}
    pending: dict | None = None  # Hausname oder Nummer aus dem Kopf; die nächste Textzeile ist der Eigentümer
    prev_head, page_seen = None, None
    last_owner: dict | None = None

    def emit(r: dict | None, page: int, seq: str, text: str, rest: str, role: str, flags: list[str], heading: str,
             sub_no: str = "") -> dict:
        nonlocal last_owner
        rest_ng, ger = take_gerant(rest)
        _, marks = take_marks(rest_ng)
        fields, f2 = person_fields(r, rest)
        flags = flags + f2
        if r is not None:
            flags += [f for f in r["qa_flags"].replace(";", " ").split()
                      if f in ("hyphen", "dehyphen", "surname_split", "triple", "unreadable")]
        if not street:
            flags.append("ohne_strasse")
        if role == "proprietaire":
            house["owner"], house["gerant"] = clean(rest_ng).rstrip("."), ger
        if sub_no:
            house["sub"] = sub_no  # die Bewohner darunter gehören zu dieser Nummer, bis die nächste kommt
        sub_no = sub_no or house["sub"]
        no = sub_no or house["no"]
        row = {
            "entry_id": f"{VOLUME}-rues-{page:03d}-{seq}", "volume": VOLUME, "page": page, "section": "rues",
            "line_from": seq.rstrip("h"), "line_to": seq.rstrip("h"),
            "street_raw": street["raw"] if street else "", "street_name": street["name"] if street else "",
            "street_type": street["type"] if street else "", "street_label": street["label"] if street else "",
            "building_no": no, "nos": ";".join(expand_nos(sub_no) if sub_no else house["nos"]),
            "house_name": house["name"], "owner_text": house["owner"], "gerant": house["gerant"], "role": role,
            "entry_type": entry_type(fields["surname"], rest), **fields, "marks": ";".join(marks),
            "heading": heading, "parse_method": convert.METHOD,
            "parse_confidence": "medium" if set(flags) - {"heading_zeile"} else "high",
            "text": text, "municipality": "Lausanne", "qa_flags": ";".join(dict.fromkeys(flags)),
        }
        out.append(row)
        if role == "proprietaire":
            last_owner = row
        return row

    def new_house(no: str, name: str) -> None:
        nos = expand_nos(no) if no else []
        if not no and (m := re.search(r"(?:,?\s+(?:N[o°]s?\s+)?)(\d[\d, et]*|[A-E](?:,\s*[A-E])*(?:,?\s*et\s+[A-E])?)$", name)):
            # «Béthesda 1 et 2», «Coquelicots A, B, C»: die Teile des Hauses; «2. Wicky Paul» darunter wohnt im Teil 2
            nos = expand_nos(m.group(1)) if re.search(r"\d", m.group(1)) else re.findall(r"[A-E]", m.group(1))
        house.update({"no": no, "nos": nos, "name": name, "owner": "", "gerant": "", "sub": ""})

    def house_line(r: dict | None, page: int, seq: str, line: str, heading: str, flags: list[str]) -> bool:
        """Hauszeile (Nummer oder Hausname vorn). False, wenn line keine ist."""
        no, rest = split_nos(line)
        if not no and (lm := LETTER.match(line)) and re.search(r"\b[A-E]\b(?:,| et)", house["name"]):
            no, rest = lm.group("n"), line[lm.end():]  # «Coquelicots A, B, C.» → «A Zumbrunnen frères»
        name, rest2 = house_prefix(rest, r["street"] if r else "", r["surname"] if r else "")
        if not no and not name:
            return False
        nos = expand_nos(no) if re.search(r"\d", no) else ([no] if no else [])
        if no and not name and house["nos"] and len(house["nos"]) > 1 and set(nos) <= set(house["nos"]) \
                and len(nos) < len(house["nos"]):
            emit(r, page, seq, line, rest, "habitant",
                 flags + ["nummer_in_gruppe" if house["no"] else "nummer_im_hausnamen"], heading, sub_no=no)
            return True
        new_house(no, name)
        if not rest2.strip(" ."):
            nonlocal pending
            pending = {"page": page}
            stats["Hauszeile ohne Eigentümer"] += 1
            return True
        emit(r, page, seq, line, rest2, "proprietaire", flags, heading)
        stats["Häuser"] += 1
        return True

    def set_street(st: dict, how: str) -> None:
        """Neuer Kopf; dieselbe Strasse in anderer Schreibung («BETHUSY (avenue de)» / «BÉTHUSY») führt sie fort."""
        nonlocal street, pending
        if street and (fold(st["label"]) == fold(street["label"])
                       or not st["typed"] and fold(st["name"]) == fold(street["name"])):
            return
        street = st
        new_house("", "")
        pending = None
        stats[how] += 1

    for i, r in enumerate(rows):
        page, seq = int(r["page"]), f"{int(float(r['seq'])):03d}"
        text, heading = clean(r["text"]), clean(r["heading"])
        if page != page_seen:
            prev_head, page_seen = None, page
        flags: list[str] = []

        # 0) Köpfe, die die Lesung ausgelassen hat (am Bild nachgetragen, data/ref/rues_1907_koepfe.csv)
        if (page, int(seq)) in MISSING_HEADS:
            head = MISSING_HEADS[(page, int(seq))]
            set_street(parse_head(head, index), "Strassenköpfe (von Hand)")
            if heading and fold(heading) in fold(head):
                prev_head = heading  # «Rue du Lac.»: der Unterkopf steht in heading, ist kein Hausname

        # 1) Strassenkopf nur im Feld street («9 Wannaz» unter «PRÉ (rue du)», «TRAMWAY.» über «RIPONNE»)
        st = parse_head(r["street"], index) if r["street"] and HEAD.match(clean(r["street"])) else None
        if st and not text.startswith(r["street"]):
            set_street(st, "Strassenköpfe (Feld street)")

        # 2) Kopf, wo er sich ändert
        if heading and heading != prev_head:
            st = parse_head(heading, index)
            if st:
                set_street(st, "Strassenköpfe")
            elif NOT_STREET.match(heading) or heading.startswith("("):
                pass  # «TRAMWAY.», «(sous Montagibert).»: Zusatz zum Kopf
            elif re.fullmatch(rf"{NUM}|[A-E]", heading.strip(" .")):
                h = heading.strip(" .")
                new_house(h, house["name"] if re.fullmatch(r"[A-E]", h) else "")
                pending = {"page": page}
            else:
                head_line = heading
                tail = split_nos(heading)[1] or heading
                if not re.search(r"[.)]$", heading) and text and not NUMS.match(text) \
                        and (heading.endswith(",") or ("," not in tail and len(tail.split()) <= 2)):
                    # «9 Wannaz» + «Elise, veuve, nég.»: eine gedruckte Zeile auf heading und text verteilt
                    head_line = f"{heading} {text}"
                    if house_line(r, page, seq, head_line, heading, ["zeile_geteilt"]):
                        prev_head = heading
                        continue
                no, rest = split_nos(heading)
                name, owner = house_prefix(rest, "", "")
                if not no and not name:
                    if PUBLIC.match(rest) or convert.FIRM.search(rest) or re.search(r"\bhoir", rest):
                        owner = rest  # «Commune de Lausanne.»: Eigentümer ohne Nummer und Namen
                    else:
                        name, owner = rest.rstrip(". "), ""  # «Pierrefonds.»: nur der Hausname
                new_house(no, name)
                if owner.strip(" ."):
                    emit(None, page, seq + "h", heading, owner, "proprietaire", ["heading_zeile"], heading)
                    stats["Häuser"] += 1
                    pending = None
                else:
                    pending = {"page": page}
        prev_head = heading or prev_head

        # 3) Text
        if not text:
            continue
        if (st := parse_head(text, index)) and not NUMS.match(text):
            set_street(st, "Strassenköpfe (text)")
            continue
        if SKIP.search(text) or re.search(r"\(Voir\b", text) and not NUMS.match(text):
            stats["Verweis oder Zusatz"] += 1
            continue
        if CONT.match(text) and out:
            # «Hangar.» schliesst die vorige Zeile ab (550: «Francillon & Cie, … Hangar.»)
            out[-1]["text"] += " " + text
            stats["Zusatz angehängt"] += 1
            continue
        if (g := GERANT_ONLY.match(text)) and last_owner is not None:
            last_owner["gerant"] = last_owner["gerant"] or clean(g.group("g")).rstrip(" G.)").strip(" ,.")
            last_owner["text"] += " " + text
            house["gerant"] = last_owner["gerant"]
            stats["Gérant angehängt"] += 1
            continue
        if house_line(r, page, seq, text, heading, flags):
            pending = None
            continue
        if pending is not None:
            emit(r, page, seq, text, text, "proprietaire", flags + (["kopf_vorseite"] if pending["page"] != page else []),
                 heading)
            stats["Häuser"] += 1
            pending = None
            continue
        if not house["no"] and not house["name"]:
            flags.append("ohne_haus")
        emit(r, page, seq, text, text, "habitant", flags, heading)
        stats["Bewohner"] += 1
    return out, stats


def write(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    rows, stats = convert_rues()
    write(CSV_DIR / f"05_rues_{VOLUME}.csv", rows)
    flags = Counter(f for r in rows for f in r["qa_flags"].split(";") if f)
    roles = Counter(r["role"] for r in rows)
    print(f"{len(rows)} Zeilen → data/csv/05_rues_{VOLUME}.csv", dict(roles), dict(stats))
    print("Strassen:", len({r['street_raw'] for r in rows}), "Hinweise:", dict(flags.most_common()))


if __name__ == "__main__":
    main()
