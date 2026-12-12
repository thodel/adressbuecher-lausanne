"""Strassen- und Häuserverzeichnis 1907 (Bild 429–562) neu lesen, mit Fettdruck (Issue #2).

Die qwen-Lesung (data/qwen/1907) kennt keinen Fettdruck und lässt auf manchen Seiten die fetten Eigentümerzeilen mit
kursivem Hausnamen ganz aus (Bild 459: 22 von 120 Zeilen). Gemini liest die Seite neu und markiert fett **…** und
kursiv _…_, eingerückte Zeilen (Bewohner) mit «> », Strassenköpfe als «## …».

    uv run -q --with google-genai --with pillow python scripts/02g_gemini_rues.py --pages 447,459
    uv run -q --with google-genai --with pillow python scripts/02g_gemini_rues.py --all

Bilder: Scriptorium IIIF (Objekt 170211), volle Auflösung aus Kacheln (der Server liefert nur 512er-Kacheln),
zwischengespeichert in --cache (nicht im Repo). Ausgabe: data/gemini/rues_1907/<Bild>.json mit `text`, Token, Preis.
Schlüssel aus GEMINI_API_KEY oder ~/Repos/adressbuecher-bern-frueh/.env; er wird nie ausgegeben."""
from __future__ import annotations

import argparse
import io
import json
import os
import time
import urllib.request
from pathlib import Path

MANIFEST = "https://www.scriptorium.ch/api/iiif/v3/170211/manifest"
FIRST, LAST = 429, 562
PRICE_IN, PRICE_OUT = 1.50e-6, 9.00e-6
OUT = Path("data/gemini/rues_1907")

PROMPT = """Seite aus dem «Classement par rues» des Indicateur vaudois 1907 (Lausanne), zweispaltig.
Transkribiere die ganze Seite Zeile für Zeile, erst die linke Spalte von oben nach unten, dann die rechte.
Regeln:
- Strassenkopf (zentriert, fett, Grossbuchstaben, z. B. «DÉLICES (chemin des).» oder «Vuillettaz.») als eigene Zeile «## <Kopf>».
- Ein Eintrag = eine Zeile. Umbrochene Fortsetzungszeilen (tief eingerückt, gehören zum Eintrag darüber) hängst du an.
- Einrückung: Steht der Eintrag bündig am linken Spaltenrand (oder beginnt er mit Hausnummer oder kursivem Hausnamen),
  schreibst du ihn ohne Präfix. Ist er eingerückt (Bewohner unter dem Haus), beginnst du die Zeile mit «> ».
- Fett gesetzten Text in **…** (nur was wirklich fett gedruckt ist, meist der Eigentümer), kursiven Text
  (Hausnamen wie «Villa Léman.», «Clos Souvenir.») in _…_.
  Beispiel: «_Villa Léman._ **Desponds** Louise, veuve, blanchisseuse.» und darunter «> Dœbeli Rodolphe, forgeron.»
- Hausnummern am Zeilenanfang so, wie sie stehen («1», «2-3», «8-9», «7 à 12»).
- Nichts auslassen, nichts ergänzen, nichts korrigieren; Abkürzungen und Satzzeichen wie gedruckt.
- Kolumnentitel («CLASSEMENT PAR RUES», Seitenzahl) und Inserate unten auf der Seite weglassen.
Gib nur die Transkription aus."""


def api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    env = Path.home() / "Repos/adressbuecher-bern-frueh/.env"
    if not key and env.exists():
        for line in env.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY") and v.strip():
                key = v.strip().strip('"').strip("'")
    if not key:
        raise SystemExit("kein GEMINI_API_KEY")
    return key


def image(page: int, cache: Path, services: list[str]) -> Path:
    """Volle Auflösung aus 512er-Kacheln zusammensetzen."""
    from PIL import Image
    p = cache / f"1907_{page:04d}.jpg"
    if p.exists():
        return p
    svc = services[page - 1]
    info = json.load(urllib.request.urlopen(f"{svc}/info.json"))
    w, h, t = info["width"], info["height"], 512
    im = Image.new("RGB", (w, h), "white")
    for y in range(0, h, t):
        for x in range(0, w, t):
            tw, th = min(t, w - x), min(t, h - y)
            data = urllib.request.urlopen(f"{svc}/{x},{y},{tw},{th}/{tw},/0/default.jpg").read()
            im.paste(Image.open(io.BytesIO(data)), (x, y))
    cache.mkdir(parents=True, exist_ok=True)
    im.save(p, quality=90)
    return p


def services() -> list[str]:
    m = json.load(urllib.request.urlopen(MANIFEST))
    out = []
    for c in m["items"]:
        body = c["items"][0]["items"][0]["body"]
        svc = body.get("service", [{}])[0].get("id") or body["id"].split("/full/")[0]
        out.append(svc)
    return out


def read_page(path: Path, model: str, client) -> dict:
    from google.genai import types
    cfg = types.GenerateContentConfig(temperature=0, max_output_tokens=24000,
                                      thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW))
    t0 = time.time()
    r = client.models.generate_content(model=model, config=cfg, contents=[
        types.Part.from_bytes(data=path.read_bytes(), mime_type="image/jpeg"), PROMPT])
    u = r.usage_metadata
    tin, tout = (u.prompt_token_count or 0), (u.candidates_token_count or 0)
    tthink = getattr(u, "thoughts_token_count", 0) or 0
    fin = str(r.candidates[0].finish_reason) if r.candidates else ""
    return {"model": model, "model_version": getattr(r, "model_version", ""), "image": path.name,
            "text": (r.text or "").strip("\n"), "truncated": "MAX_TOKENS" in fin, "finish": fin,
            "timing_ms": int((time.time() - t0) * 1000), "usage": {"input": tin, "output": tout, "thoughts": tthink},
            "cost_usd": round(tin * PRICE_IN + (tout + tthink) * PRICE_OUT, 5),
            "settings": "prompt-02g-rues-v2+think-low|max24000", "recognised_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--model", default="gemini-3.5-flash")
    ap.add_argument("--cache", type=Path, default=Path.home() / "Desktop/claude-workspace/_work/lau-img/1907")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    pages = list(range(FIRST, LAST + 1)) if a.all else [int(p) for p in a.pages.split(",") if p]
    from google import genai
    client = genai.Client(api_key=api_key())
    svcs = services()
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0.0
    for p in pages:
        out = OUT / f"{p:04d}.json"
        if out.exists() and not a.force:
            continue
        d = read_page(image(p, a.cache, svcs), a.model, client)
        d["page"] = p
        out.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        total += d["cost_usd"]
        print(p, len(d["text"].splitlines()), "Zeilen", d["cost_usd"], "$", "ABGESCHNITTEN" if d["truncated"] else "")
    print(f"zusammen {total:.3f} $")


if __name__ == "__main__":
    main()
