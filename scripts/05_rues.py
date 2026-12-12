"""05_rues.py — Strassen- und Häuserverzeichnis 1907 («Indication des immeubles de la ville … avec les noms des
propriétaires ou gérants et des habitants», Bild 429–562) → data/csv/05_rues_1907.csv.

    python scripts/05_rues.py

Liest die Gemini-Lesung (data/gemini/rues_1907/<Bild>.json, scripts/02g_gemini_rues.py) mit Fettdruck **…**,
Kursiv _…_ (Hausnamen), Einrückung «> » (Bewohner) und Köpfen «## …», und schreibt je Bewohner und je Eigentümer
eine Zeile: Strasse (Kopf), Nummer wie gedruckt und aufgelöst, Hausname, Eigentümer (mit Gérant), Rolle,
Namensfelder, Zusätze. Vorbild ist scripts/05_haeuser.py in adressbuecher-bern. Die frühere qwen-Lesung liess die
fetten Eigentümerzeilen auf manchen Seiten ganz aus (Bild 459: 22 Zeilen; Bild 443 und 497: fast die ganze Seite).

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

Wer Eigentümer ist, sagt im Buch der Fettdruck (Legende: «noms des propriétaires ou gérants» fett). Hat Gemini auf
einer Seite fast jeden Namen fett gesetzt (mehr als 70 % der Zeilen), entscheidet dort die Einrückung: bündig =
Eigentümer (Hinweis `rolle_aus_einrueckung`). Eine einzelne Nummer innerhalb der Nummern der vorigen Hauszeile
(«5» unter «5-6-7») beginnt kein neues Haus; die Person dort wohnt im Haus 5 (`nummer_in_gruppe`). Ein Haus mit
Nummer oder Hausname, aber ohne fetten Eigentümer, hat `haus_ohne_eigentuemer`. Köpfe in gemischter Schreibung
(«Chemin des Plaines.» unter COUR) sind Unterköpfe der laufenden Strasse.

Bild 423–428 sind das Strassenregister mit Planquadraten, «Partant de / Aboutissant à», Tramway und die
«Localités rurales»; aus dem Register kommt hier nur die Strassenart für Köpfe ohne Klammer («BARRE» →
«rue de la»). Bild 563–588 ist eine eigene Liste der Landhäuser und Villen («Abeille (l'), propr. Hoffet, …»),
Bild 589 folgen die Behörden; beides gehört nicht zum Häuserverzeichnis.
"""
from __future__ import annotations

import csv
import json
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


# ----------------------------------------------------------------------------------------------- Gemini-Lesung

GEMINI = ROOT / "data" / "gemini" / "rues_1907"  # scripts/02g_gemini_rues.py: fett **…**, kursiv _…_, eingerückt «> »
BOLD_SHARE_MAX = 0.7  # mehr fette Zeilen auf einer Seite: Gemini hat jeden Namen fett gesetzt, Einrückung entscheidet
FLUSH_SHARE_MAX = 0.85  # mehr bündige Zeilen: Gemini hat die Einrückung nicht gesehen


def load_gemini() -> list[tuple[int, str, str]]:
    """[(Bild, Text, Modell)] für Bild 429–562; leer, wenn eine Seite fehlt."""
    out = []
    for p in range(PAGES[0], PAGES[1] + 1):
        f = GEMINI / f"{p:04d}.json"
        if not f.exists():
            return []
        d = json.loads(f.read_text(encoding="utf-8"))
        out.append((p, d["text"], d["model"]))
    return out


def plain(s: str) -> str:
    return clean(s.replace("**", "").replace("_", ""))


def gemini_line(line: str) -> dict:
    """«2-3 _Villa X._ **Dupont** Jean» → {indent, no, house, rest (mit Markierungen), bold}."""
    s = line.strip()
    indent = False
    if s.startswith(">"):
        indent, s = True, s[1:].strip()
    if m := re.match(r"^(\S{1,12})\s+>\s+(.*)$", s):  # «1 > Decrè Jules»
        indent, s = True, f"{m.group(1)} {m.group(2)}"
    s = re.sub(rf"^\*\*({NUM}(?:\s*(?:-|à|,|et)\s*{NUM})*)\*\*\s*", r"\1 ", s)  # fette Nummer
    no, rest = split_nos(s)
    house = ""
    if m := re.match(r"^_([^_]+)_\s*(.*)$", rest):
        house, rest = m.group(1).strip(" ."), m.group(2)
    return {"indent": indent, "no": no, "house": house, "rest": rest.strip(), "bold": rest.lstrip().startswith("**")}


# Lesefehler von Gemini in Köpfen, am Bild geprüft (12.12.2026)
HEAD_FIX = {"BEALIEU": "BEAULIEU", "GRANCI": "GRANCY", "CHAUGRAU": "CHAUCRAU", "THÉATRE": "THÉÂTRE",
            "SAINT-PÂUL": "SAINT-PAUL"}
RUNNING_TITLE = re.compile(r"^(?:annuaire lausannois|classement par rues|indication par rues|des|immeubles de la ville)",
                           re.I)


def head_kind(h: str) -> str:
    """Was Gemini als «## …» markiert: kopf, unterkopf (gemischte Schreibung: «Chemin des Plaines.» unter COUR),
    zusatz («(Avenue de).»), titel (Kolumnentitel), verweis oder eintrag (eine Zeile, die nur fett und zentriert aussah)."""
    if RUNNING_TITLE.match(h) or not re.search(r"[A-Za-zÀ-ÿ]", h):
        return "titel"
    if h.startswith("("):
        return "zusatz"
    if re.search(r"\bvoir\b", h, re.I):
        return "verweis"
    caps = re.match(r"^(?:St-|Ste-|W\. )?[A-ZÀ-Ý'’-]{3,}\b", h) is not None
    if GERANT.search(h):
        return "eintrag"  # «SOCIÉTÉ DE L'HÔTEL GIBBON (Bergier, notaire. G.)»
    if not caps and (re.search(r"\.\s+\S", h.rstrip(".")) or PUBLIC.match(h) or re.match(r"^Chemins? de fer", h)):
        return "eintrag"
    name = re.split(r"\s*\(", h)[0]
    if re.search(r"[a-zà-ÿ]{2}", re.sub(r"\b(?:et|à|de|du|des|la|le|les|environs|sous|sur)\b", "", name)):
        return "unterkopf"
    return "kopf"


def convert_gemini(pages: list[tuple[int, str, str]]) -> tuple[list[dict], Counter]:
    rows = load_rows()
    reg = [r for r in rows if INDEX_PAGES[0] <= int(r["page"]) <= INDEX_PAGES[1]]
    index = street_index(reg)
    parent: dict | None = None  # letzter Kopf in Grossbuchstaben; Unterköpfe hängen an ihm
    out: list[dict] = []
    stats: Counter = Counter()
    street: dict | None = None
    house = {"no": "", "nos": [], "name": "", "owner": "", "gerant": "", "sub": ""}
    last_owner: dict | None = None

    def new_house(no: str, name: str) -> None:
        nos = expand_nos(no) if re.search(r"\d", no) else ([no] if no else [])
        if not no and (m := re.search(r"(?:,?\s+(?:N[o°]s?\s+)?)(\d[\d, et]*|[A-E](?:,\s*[A-E])*(?:,?\s*et\s+[A-E])?)$", name)):
            nos = expand_nos(m.group(1)) if re.search(r"\d", m.group(1)) else re.findall(r"[A-E]", m.group(1))
        house.update({"no": no, "nos": nos, "name": name, "owner": "", "gerant": "", "sub": ""})

    def emit(page: int, seq: str, line: str, rest: str, role: str, flags: list[str], method: str,
             sub_no: str = "") -> None:
        nonlocal last_owner
        rest_ng, ger = take_gerant(rest)
        _, marks = take_marks(rest_ng)
        fields = split_name(rest)
        if not street:
            flags = flags + ["ohne_strasse"]
        if role == "proprietaire":
            house["owner"], house["gerant"] = clean(rest_ng).rstrip("."), ger
        if sub_no:
            house["sub"] = sub_no
        sub_no = sub_no or house["sub"]
        row = {
            "entry_id": f"{VOLUME}-rues-{page:03d}-{seq}", "volume": VOLUME, "page": page, "section": "rues",
            "line_from": seq, "line_to": seq,
            "street_raw": street["raw"] if street else "", "street_name": street["name"] if street else "",
            "street_type": street["type"] if street else "", "street_label": street["label"] if street else "",
            "building_no": sub_no or house["no"], "nos": ";".join(expand_nos(sub_no) if sub_no else house["nos"]),
            "house_name": house["name"], "owner_text": house["owner"], "gerant": house["gerant"], "role": role,
            "entry_type": entry_type(fields["surname"], rest), **fields, "marks": ";".join(marks),
            "heading": street["raw"] if street else "", "parse_method": method,
            "parse_confidence": "medium" if flags else "high",
            "text": line, "municipality": "Lausanne", "qa_flags": ";".join(dict.fromkeys(flags)),
        }
        out.append(row)
        if role == "proprietaire":
            last_owner = row

    def set_street(st: dict) -> None:
        nonlocal street
        if street and st is not street and (fold(st["label"]) == fold(street["label"])
                       or not st["typed"] and fold(st["name"]) == fold(street["name"])):
            return
        street = st
        new_house("", "")
        stats["Strassenköpfe"] += 1

    for page, text, model in pages:
        method = f"{model}, 02g"
        lines = [l for l in text.splitlines() if l.strip()]
        entries = [gemini_line(l) for l in lines if not l.startswith("##")]
        n = max(len(entries), 1)
        bold_ok = sum(e["bold"] for e in entries) / n <= BOLD_SHARE_MAX
        flush_ok = sum(not e["indent"] for e in entries) / n <= FLUSH_SHARE_MAX
        stats["Seiten Fettdruck" if bold_ok else "Seiten Einrückung" if flush_ok else "Seiten ohne Merkmal"] += 1
        seq_n = 0
        for raw in lines:
            if raw.startswith("#"):
                h = raw.lstrip("#").strip()
                for a, b in HEAD_FIX.items():
                    h = re.sub(rf"^{a}\b", b, h)
                nxt = next((l for l in lines[lines.index(raw) + 1:] if l.strip()), "")
                nxt = "" if nxt.startswith("#") else plain(nxt)
                if fold(h) and fold(split_nos(nxt)[1]).startswith(fold(h) + " "):
                    stats["Kopf = folgender Name"] += 1  # «## GRENIER» vor «38 **Grenier** Louis» (Bild 449)
                    continue
                kind = head_kind(h)
                if kind == "eintrag":  # «Sous la Grangette. Corbaz Daniel, …», «Chemins de fer fédéraux.»
                    hn, _, own = h.partition(". ")
                    raw = f"_{hn}._ **{own}**" if own and not PUBLIC.match(h) else f"**{h}**"
                    stats["Kopf als Eintrag"] += 1
                else:
                    if kind in ("titel", "verweis") or NOT_STREET.match(h.upper()):
                        stats[f"Kopf: {kind}"] += 1
                        continue
                    base = parent["raw"].split(" (")[0] if parent else ""
                    if kind == "zusatz":  # «CHAILLY» + «(Avenue de).»
                        st = parse_head(f"{base} {h}", index) if base else None
                    elif kind == "unterkopf":
                        st = parse_head(f"{base} ({h.rstrip('.')})", index) if base else None
                    else:
                        h = re.sub(r"[!*]", "", h)
                        st = parse_head(h, index) or parse_head(h.upper(), index)
                    if st:
                        set_street(st)
                        if kind == "kopf":
                            parent = st
                    else:
                        stats["Kopf nicht erkannt"] += 1
                    continue
            seq_n += 1
            seq = f"{seq_n:03d}"
            e = gemini_line(raw)
            line, rest = plain(raw.lstrip("> ")), plain(e["rest"])
            if SKIP.search(line) or re.search(r"\(Voir\b", line) and not e["no"] and not e["house"] and not rest:
                stats["Verweis oder Zusatz"] += 1
                continue
            if street is None:
                stats["Vorspann (Bild 429)"] += 1  # Titel und Legende vor dem ersten Kopf
                continue
            if re.fullmatch(r"\((?:Chemin|Avenue|Rue|Route|Place|Sentier|Passage|Ruelle)\b[^()]*\)\.?", line) and parent:
                # «(Chemin du Ravin).» unter BÉTHUSY
                if st := parse_head(f"{parent['raw'].split(' (')[0]} ({line.strip('(). ')})", index):
                    set_street(st)
                    continue
            if CONT.match(line) and out:
                out[-1]["text"] += " " + line
                stats["Zusatz angehängt"] += 1
                continue
            if (g := GERANT_ONLY.match(line)) and last_owner is not None:
                last_owner["gerant"] = last_owner["gerant"] or clean(g.group("g")).rstrip(" G.)").strip(" ,.")
                last_owner["text"] += " " + line
                house["gerant"] = last_owner["gerant"]
                stats["Gérant angehängt"] += 1
                continue
            flags: list[str] = []
            if bold_ok:
                owner = e["bold"]
            elif flush_ok:
                owner = not e["indent"]
                flags.append("rolle_aus_einrueckung")
            else:
                owner = bool(e["no"] or e["house"])
                flags.append("rolle_geraten")
            no = e["no"]
            if not no and (lm := LETTER.match(rest)) and re.search(r"\b[A-E]\b(?:,| et)", house["name"]):
                no, rest = lm.group("n"), rest[lm.end():]  # «Coquelicots A, B, C.» → «A Zumbrunnen frères»
            if owner:
                if not rest:
                    new_house(no, e["house"])
                    stats["Hauszeile ohne Eigentümer"] += 1
                    continue
                new_house(no, e["house"])
                emit(page, seq, line, rest, "proprietaire", flags, method)
                stats["Häuser"] += 1
                continue
            if no and not e["house"]:
                nos = expand_nos(no) if re.search(r"\d", no) else [no]
                if house["nos"] and set(nos) <= set(house["nos"]) and len(nos) < len(house["nos"]):
                    emit(page, seq, line, rest, "habitant", flags + ["nummer_in_gruppe"], method, sub_no=no)
                    stats["Bewohner"] += 1
                    continue
            if no or e["house"]:
                new_house(no, e["house"])
                flags.append("haus_ohne_eigentuemer")
                if not rest:
                    continue
            elif not house["no"] and not house["name"] and not house["owner"]:
                flags.append("ohne_haus")
            emit(page, seq, line, rest, "habitant", flags, method)
            stats["Bewohner"] += 1
    return out, stats


def write(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    pages = load_gemini()
    if not pages:
        raise SystemExit("Gemini-Lesung unvollständig: scripts/02g_gemini_rues.py --all")
    rows, stats = convert_gemini(pages)
    write(CSV_DIR / f"05_rues_{VOLUME}.csv", rows)
    flags = Counter(f for r in rows for f in r["qa_flags"].split(";") if f)
    roles = Counter(r["role"] for r in rows)
    print(f"{len(rows)} Zeilen → data/csv/05_rues_{VOLUME}.csv", dict(roles), dict(stats))
    print("Strassen:", len({r['street_raw'] for r in rows}), "Hinweise:", dict(flags.most_common()))


if __name__ == "__main__":
    main()
