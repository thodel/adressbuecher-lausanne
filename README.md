# Indicateur vaudois 1896 und 1907: Lausanne

Einträge der Lausanner Adressbücher (Indicateur vaudois), maschinell gelesen. Quelle für
[Vernetzte Schweiz 1860–1914](https://thodel.github.io/vernetzte-schweiz/).

| Band | Seiten | Einwohner | Berufsregister |
|---|---:|---:|---:|
| Indicateur vaudois 1896 | 342 | 18 554 (S. 15–217) | 5 398 (S. 219–290) |
| Indicateur vaudois 1907 | 1 019 | 23 175 (S. 21–294) | 6 578 (S. 311–411) |

Dazu aus dem Band 1907 **die übrigen Waadtländer Gemeinden** (S. 670–962): 29 122 Einträge in 386 Gemeinden
(`data/csv/04_gemeinden.csv`, siehe unten), und **das Strassen- und Häuserverzeichnis 1907** (S. 429–562):
15 521 Zeilen, je Eigentümer oder Bewohner eine (`data/csv/05_rues_1907.csv`, siehe unten).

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
  - `baende.csv` (`scripts/81_baende.py`): dieselbe Person im anderen Band.
  - `normdaten.csv` (`scripts/82_normdaten.py --vs …`): ungeprüfte Kandidaten aus HLS/DHS und Wikidata.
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
- `data/csv/10_authority_links.csv`: leer; Normdaten verknüpft «Vernetzte Schweiz» über die Personen.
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

`python scripts/05_rues.py` → `data/csv/05_rues_1907.csv`, aus der vorhandenen Lesung (`data/qwen/1907/entries.csv`,
S. 429–562), ohne neuen Modelllauf. Vorbild: `04_entries.csv` und `scripts/05_haeuser.py` in adressbuecher-bern.

- **Aufbau im Buch:** «Classement par rues», die Strassen alphabetisch («ACADÉMIE (rue de l')»), darunter die Häuser
  mit Nummer oder Hausname (kursiv), dahinter der Eigentümer (fett), eingerückt die Bewohner. Legende auf S. 429:
  Ap. Appartement, At. Atelier, B. Bureau, M. Magasin, G. Gérant, O. Occupant la maison entière.
- **Eine Zeile je Person:** `role` = `proprietaire` für die Hauszeile (Nummer oder Hausname vorne), sonst `habitant`.
  Bewohner erben Strasse, Nummer, Hausname, Eigentümer (`owner_text`) und Gérant. Steht in einer Häusergruppe
  («5-6-7») eine Unternummer vor einem Bewohner, gilt sie für ihn und die folgenden (`nummer_in_gruppe`).
  Ein Bindestrich zählt Nummern auf («15-16» = 15 und 16), nur «7 à 12» ist eine Spanne (`nos`).
- **Strasse:** `street_raw` ist der gedruckte Kopf, `street_label` ausgeschrieben («avenue de Chailly»); Köpfe ohne
  Klammer bekommen den Typ aus dem Strassenregister (S. 423–427). Unterorte bleiben getrennt («Ouchy, Place du Port»,
  «Chailly, Chemin des Mayoresses»).
- **Köpfe von Hand:** Das Modell hat Köpfe vor «TRAMWAY.» oft weggelassen. 52 fehlende Köpfe sind am Seitenbild
  nachgetragen (`data/ref/rues_1907_koepfe.csv`, Seite, Zeile, Kopf, erste Zeile). Alle 229 Köpfe der 134 Seiten
  wurden am Bild gelesen und mit der Ausgabe verglichen; offen bleiben der Chemin des Délices (S. 459, fehlt in der
  Lesung ganz) und der Zwischenkopf Vuillettaz (S. 447, unter «Chalet à Gobet et Vuillettaz»).
- **Zahlen:** 15 521 Zeilen (2 846 Eigentümer, 12 675 Bewohner) in 212 Strassen; 2 062 mit Lokal (M., Ap. …),
  3 737 mit Gérant. Auf der Seite haben 81 % eine Strasse mit Punkt, die übrigen liegen in Strassen ohne Punkt in
  `web/geo/` (Martheray, Halle, Pré, Bugnion, rue d'Échallens …).
- **Geprüft am Seitenbild:** S. 430 Zeile für Zeile (danach ergänzt: Kopf Chemin des Alpes; Unternummern 5/6/7) und
  eine Stichprobe von 20 Zeilen (Zufall, Seed 2026): Strasse, Nummer, Haus und Rolle stimmten bei 17. Behoben: die
  Strasse auf S. 508 (Kopf «MORGES (route de)» fehlte, nachgetragen) und «Hangar.» als Person (S. 550, jetzt an
  die vorige Zeile gehängt). Offen: S. 447 «Cherbuin Jeanne» steht unter dem Eigentümer «Gindroz Isaac» (fett,
  ohne Haus), nicht unter «La Tabenière» (siehe Grenzen). Lesefehler des Modells (Pilato statt Pilate, Bébout statt Béboux) bleiben.
- **Grenzen:** Der Fettdruck ist nicht gelesen. Ein Eigentümer ohne Nummer und Hausname (fett, ausgerückt, z. B.
  «Gindroz Isaac» S. 447) zählt als Bewohner des vorigen Hauses. Das Modell hat manchmal mehrere Zeilen in eine
  gefasst (S. 443 «1-2 Pache Ch., veuve … Rod-Duclox Louis. Guex-Feyler …»); die Zeile bleibt dann eine.
  Hinweise in `qa_flags`: `name_selbst` (Name vom Skript getrennt), `heading_zeile` (Hauszeile stand im Kopf),
  `ohne_haus`, `nummer_im_hausnamen`, `zeile_geteilt`.

## Nicht übernommen

Strassenregister mit Planquadraten (1907 S. 423–427), die Liste der Campagnes und Villas (S. 563–588), das
Ortsverzeichnis (S. 664–669), Behörden des Kantons und
der Bezirke, Vereine, Tarife, Inserate.
Die Nutzungsbedingungen der Scans sind noch nicht geklärt; die Bilder liegen darum nicht hier.

## Lizenz

Die Bücher sind vor 1914 erschienen; ihr Inhalt ist gemeinfrei (URG Art. 2 Abs. 1, Art. 29 Abs. 2).
Die Daten in `data/` stehen unter [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), der Code
unter MIT.
