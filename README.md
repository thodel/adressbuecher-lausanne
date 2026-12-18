# Indicateur vaudois 1896 und 1907: Lausanne

Einträge der Lausanner Adressbücher (Indicateur vaudois), maschinell gelesen. Quelle für
[Vernetzte Schweiz 1860–1914](https://thodel.github.io/vernetzte-schweiz/).

| Band | Seiten | Einwohner | Berufsregister |
|---|---:|---:|---:|
| Indicateur vaudois 1896 | 342 | 18 554 (S. 15–217) | 5 398 (S. 219–290) |
| Indicateur vaudois 1907 | 1 019 | 23 175 (S. 21–294) | 6 579 (S. 311–411) |

Dazu aus dem Band 1907 **die übrigen Waadtländer Gemeinden** (S. 670–962): 29 107 Einträge in 386 Gemeinden
(`data/csv/04_gemeinden.csv`, siehe unten), und **das Strassen- und Häuserverzeichnis 1907** (S. 429–562):
15 896 Zeilen, je Eigentümer oder Bewohner eine (`data/csv/05_rues_1907.csv`, siehe unten).

Seite = Bildnummer im IIIF-Manifest von Scriptorium (BCU Lausanne): 1896 Objekt 170201, 1907 Objekt 170211
(`data/csv/00_volumes.csv`).

## Seite

Oberfläche französisch. Startseite: Suche über alle Bände (Liste, Karte, Facetten, Zeitstrahl) mit Seite je Eintrag:
https://thodel.github.io/adressbuecher-lausanne/ (`scripts/89_suche.py` mit dem gemeinsamen `scripts/site_search.py`).
Im Teil «Communes vaudoises» ist die Gemeinde das Gebiet (Facette).

Korrekturmodus (Kontrollseite): https://thodel.github.io/adressbuecher-lausanne/korrektur/ — Filter nach Band, Gemeinde,
Strasse, Konfidenz, Hinweis und Telefon; je Zeile Link auf die Seite bei Scriptorium (`zoom/<Objekt>/view?page=<Bild>`),
Flagging wie bei Aarau, Basel, Baden und Bern. Karte: `karte.html`.

- `python scripts/90_seite.py --out _site/korrektur`, `python scripts/92_karte.py --out _site/karte.html` und zuletzt
  `python scripts/89_suche.py --out _site` bauen alles lokal wie Pages; GitHub Actions baut und veröffentlicht bei jedem Push.
- Verknüpfungen in `web/`, erzeugt mit den Skripten und eingecheckt, damit der Bau ohne Netz und ohne
  vernetzte-schweiz läuft:
  - `telefon.csv` (`scripts/80_telefon.py --vs …`): Einträge mit ☎ → PTT-Telefonbuch (gedruckte Nummer + Name,
    sonst Verknüpfung von Vernetzte Schweiz); Quelle und Commit in `telefon_source.txt`.
  - `baende.csv` (`scripts/81_baende.py`): dieselbe Person im anderen Band. Seit 18.12.2026 prüft `scripts/baende_netz.py` jeden
    Verweis (wie in Zürich, braucht numpy): 9360 → 8391; `data/csv/33_paare.csv` ist noch aus den alten Verweisen (Vernetzte Schweiz ist darauf gepinnt).
  - `normdaten.csv` (`scripts/82_normdaten.py --vs …`): geprüfte Personen aus `10_authority_links.csv`, dazu ungeprüfte
    Kandidaten aus HLS/DHS und Wikidata.
  - `geo/` (`scripts/10_geo.py streets`): Strassen nach OpenStreetMap (Nominatim, Cache in `geo/nominatim_cache.json`).
- Flags von der Seite: CSV exportieren, `python scripts/91_merge_flags.py <datei.csv>`, committen.
- Die Waadtländer Gemeinden 1907 stehen im Reiter «Communes vaudoises» (Filter nach Gemeinde, Gemeindekreise auf der Karte).
- Das Häuserverzeichnis 1907 steht im Reiter «Rues et maisons 1907» und in der Suche (Teil «Rues et maisons 1907»);
  verortet über die Strasse (`rues_key()` in `scripts/90_seite.py`).
- Plan und offene Teile: `docs/SITE_PLAN.md`.

## Dateien

Schema wie [adressbuecher-aarau](https://github.com/thodel/adressbuecher-aarau), dazu `municipality`
(hier immer «Lausanne») und `qa_flags`.

- `data/csv/04_entries.csv`: «Indicateur des adresses», alphabetisch.
- `data/csv/04_berufe.csv`: Berufsregister; der Beruf steht in `heading`.
- `data/csv/04_gemeinden.csv`: die übrigen Waadtländer Gemeinden 1907, mit `municipality` (Gemeinde 1914).
- `data/csv/05_rues_1907.csv`: Strassen- und Häuserverzeichnis 1907 (`scripts/05_rues.py`), siehe unten.
- `data/csv/03_sections.csv`, `data/csv/00_volumes.csv`: Seitenbereiche und Bände.
- `data/csv/10_authority_links.csv`: geprüfte Personen mit HLS-Nummer, QID und GND (`scripts/83_geprueft.py`).
- `data/csv/32_hls_check.csv`: die Urteile dazu, von Hand geführt, mit Begründung.
- `data/csv/33_paare.csv`: dieselbe Person 1896 und 1907 (`scripts/84_paare.py`).
- `data/qwen/<Jahr>/`: die Lesung, wie sie vom Modell kam.

`python scripts/convert.py` erzeugt `data/csv/04_*.csv` aus `data/qwen/`, `python scripts/05_rues.py` das
Häuserverzeichnis; `python -m unittest discover -s tests`.

## Wie gelesen

- **Modell:** `qwen3.8-27b` auf GPUStack der Universität Bern, Seitenbild 2× vergrössert. Die Bilder
  kommen in voller Auflösung (1 600 × 2 500 px) über IIIF von Scriptorium.
- **Stichprobe, von Hand am Seitenbild:** je ein Drittel einer Spalte, 1896 S. 100 (13 Einträge) und 1907
  S. 150 (17 Einträge): alle 30 zeichengenau. Das ist eine kleine Stichprobe; die Scans sind deutlich
  besser als die e-rara-PDFs der Deutschschweizer Bände.
- **«m. a.»** (même adresse) übernimmt die Adresse des vorigen Eintrags (1896: 1 001-mal, 1907: 1 350-mal).
- Keine Nachkorrektur; `qa_flags` markiert Verdachtsfälle.

## Personen und Verknüpfungen (16.12.2026)

- **Allianznamen:** «— —» wiederholt den ganzen Doppelnamen («Mercier-de Molin»), «—» nur den Familiennamen. Geprüft am
  Seitenbild (1907 S. 45 und 82, 1896 S. 163). Einträge mit einfachem Strich hatten den Allianznamen der Zeile darüber
  geerbt; `scripts/convert.py` (`compound()`) lässt ihn jetzt leer. Ausnahme: «— dame, m. a.» ist die Ehefrau des Eintrags
  darüber. Auch «Gehrig - Eschbacher» und «Déglon-Muston» sind jetzt in Familien- und Allianzname geteilt.
- **Personen:** Zu jedem Eintrag, dessen Name zu einer Person im Historischen Lexikon der Schweiz (HLS) passt, wurde der
  Artikel gelesen. Im Doppelnamen steht die Ehefrau, und das HLS nennt sie: «Walras-Mailly, Léon, professeur». Ergebnis:
  **313 Personen an 554 Einträgen** (329 Zeilen bestätigt, 28 plausibel), 25 Zeilen als falsch verworfen, meist Vater,
  Witwe oder Namensvetter. Nur ein Kandidat bleibt ungeprüft: Charles Fauconnet in Nyon fehlt noch in der
  Personenliste von «Vernetzte Schweiz».
- **Paare 1896–1907:** 2 705, davon 1 215 sicher und 1 490 wahrscheinlich. Regel im Kopf von `scripts/84_paare.py`.
  Stichprobe am Text der Einträge, vom Modell gelesen: 40 zufällige Paare, alle stimmig; 40 ohne gleich geschriebenen
  Allianznamen, 2 bis 3 davon fraglich. Nicht gepaart sind Dienstboten und Taglöhner ohne gleiche Strasse.

## Die Waadtländer Gemeinden (1907)

- **Aufbau im Buch:** Bezirk für Bezirk, darin die Gemeinden alphabetisch; jede beginnt mit ihrem Namen in
  Versalien und «… habitants — Altitude …». Darunter Behörden (Syndic, Municipaux …) und Berufe, oft mehrere
  Personen in einer Zeile: «Charrons. — Péclard Emile — Rouilly Constant».
- **Gemeinde:** `scripts/communes.py` sucht den Namen im Buch unter den Gemeinden von 1914 des laufenden Bezirks
  (`data/ref/municipalities_vd_1914.csv`, BFS): «ROMANEL» im Bezirk Lausanne → Romanel-sur-Lausanne, im Bezirk
  Morges → Romanel-sur-Morges. Gefunden: 386 von 388 Gemeinden; Lausanne steht im ersten Teil, Dully fehlt im Buch.
  Ortsteile der Vallée und von Montreux (Le Pont, Orient, 2° Les Planches) zählen für ihre Gemeinde.
- **Montreux:** Nach den Köpfen von Le Châtelard, Les Planches und Veytaux folgt ein Berufsverzeichnis für den
  ganzen Kreis (S. 920–938). Die Gemeinde kommt dort aus dem Ortsteil in der Adresse (Clarens → Le Châtelard,
  Territet → Les Planches); 1 066 Einträge ohne Ortsteil bleiben weg.
- **Listen:** Hat die Lesung von «— Chevalley Louis — Wagnière Gustave» nur den ersten Namen als Zeile ausgegeben,
  werden die übrigen aus dem Text ergänzt (2947 Einträge, `qa_flags` = `aus_liste`). Eine Zeile mit zwei
  Namen in einem Feld («Bovay, Burdet») wird geteilt.
- **Geprüft:** S. 958 (Orzens, Pomy) am Seitenbild: alle Namen richtig gelesen; die Liste der Municipaux
  fehlte vor der Ergänzung bis auf den ersten Namen.

## Rues et maisons (1907)

`python scripts/05_rues.py` → `data/csv/05_rues_1907.csv`, aus einer eigenen Gemini-Lesung der S. 429–562
(`scripts/02g_gemini_rues.py` → `data/gemini/rues_1907/<Bild>.json`, gemini-3.5-flash, 2,04 $ am 12.12.2026). Die
qwen-Lesung des Bandes kennt keinen Fettdruck und liess auf manchen Seiten die fetten Eigentümerzeilen ganz aus
(S. 459: 22 Zeilen, S. 443 und 497 fast die ganze Seite). Vorbild: `scripts/05_haeuser.py` in adressbuecher-bern.

- **Aufbau im Buch:** «Classement par rues», die Strassen alphabetisch («ACADÉMIE (rue de l')»), darunter die Häuser
  mit Nummer oder Hausname (kursiv), dahinter der Eigentümer (fett), eingerückt die Bewohner. Legende auf S. 429:
  Ap. Appartement, At. Atelier, B. Bureau, M. Magasin, G. Gérant, O. Occupant la maison entière.
- **Eigentümer:** Gemini markiert Fettdruck, Kursiv (Hausnamen) und Einrückung. `role` = `proprietaire`, wenn der
  Name fett ist, sonst `habitant`; so zählt auch ein Eigentümer ohne Nummer und Hausname («**Eugster** Jacob»,
  S. 459) als eigenes Haus. Auf 7 Seiten (431, 440, 444, 445, 452, 460, 510) hat Gemini fast jeden Namen fett
  gesetzt; dort entscheidet die Einrückung (bündig = Eigentümer, `rolle_aus_einrueckung`, 816 Zeilen; S. 510 am
  Bild geprüft, 30 von 30 richtig). Ein Haus mit Nummer oder Hausname ohne fetten Namen: `haus_ohne_eigentuemer`.
- **Eine Zeile je Person:** Bewohner erben Strasse, Nummer, Hausname, Eigentümer (`owner_text`) und Gérant. Steht in
  einer Häusergruppe («5-6-7») eine Unternummer vor einem Bewohner, gilt sie für ihn und die folgenden
  (`nummer_in_gruppe`). Ein Bindestrich zählt Nummern auf («15-16» = 15 und 16), nur «7 à 12» ist eine Spanne (`nos`).
- **Strasse:** `street_raw` ist der gedruckte Kopf, `street_label` ausgeschrieben («avenue de Chailly»); Köpfe ohne
  Klammer bekommen den Typ aus dem Strassenregister (S. 423–427). Köpfe in gemischter Schreibung sind Unterorte der
  laufenden Strasse («Ouchy, Place du Port», «Vernand, Taulard»). Lesefehler von Gemini in Köpfen («GRANCI»,
  «CHAUGRAU» …) korrigiert `HEAD_FIX`; ein Kopf, der nur den folgenden fetten Namen wiederholt («## GRENIER» vor
  «38 **Grenier** Louis», S. 449), fällt weg.
- **Zahlen:** 15 896 Zeilen (3 137 Eigentümer, 12 759 Bewohner) in 215 Strassen; 2 130 mit Lokal (M., Ap. …),
  3 426 mit Gérant. 81 % liegen in einer Strasse mit Punkt in `web/geo/`; die übrigen in Strassen ohne Punkt
  (Martheray, Halle, Pré, Bugnion, rue d'Échallens …). Gegenüber der qwen-Fassung: +375 Zeilen, +291 Eigentümer,
  dazu der Chemin des Délices und der Unterkopf Vuillettaz.
- **Geprüft am Seitenbild:** S. 459 (alle 22 fehlenden Eigentümer mit Hausnamen da, «1 Gavillet» unter «Grand
  Souvenir 1, 2, 3 et 4»), S. 447 (Gindroz Isaac jetzt eigenes Haus, Cherbuin Jeanne darunter), S. 449, S. 510.
  Abgleich mit der qwen-Lesung: von 14 982 qwen-Zeilen fehlen in der Gemini-Lesung höchstens 118 (0,8 %, darin
  auch Inserattext und Schreibvarianten; S. 457 mit 6 am meisten).
- **Grenzen:** Gemini lässt vereinzelt Zeilen aus (siehe oben) und liest Namen falsch wie jedes Modell. Wo der
  Fettdruck auf einer Seite nicht unterschieden ist, kann ein bündig gesetzter Bewohner am Spaltenanfang als
  Eigentümer zählen.

## Nicht übernommen

Strassenregister mit Planquadraten (1907 S. 423–427), die Liste der Campagnes und Villas (S. 563–588), das
Ortsverzeichnis (S. 664–669), Behörden des Kantons und
der Bezirke, Vereine, Tarife, Inserate.
Die Nutzungsbedingungen der Scans sind noch nicht geklärt; die Bilder liegen darum nicht hier.

## Lizenz

Die Bücher sind vor 1914 erschienen; ihr Inhalt ist gemeinfrei (URG Art. 2 Abs. 1, Art. 29 Abs. 2).
Die Daten in `data/` stehen unter [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), der Code
unter MIT.
