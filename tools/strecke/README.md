# Strecke aus freien Daten (Probe)

Eingabe: Start- und Endkoordinate. Ausgabe: `fahrt.jpg` (Fahrersicht in Godot) und `vergleich.jpg`
(Mapillary-Foto neben dem Engine-Bild). Kein LLM, keine Handplatzierung.

## Voraussetzungen
- Godot 4.8 (`--godot` oder Umgebungsvariable `GODOT`), Vulkan; ohne Bildschirm `xvfb-run` und `mesa-vulkan-drivers`
- Python 3 mit `numpy`, `Pillow`
- Mapillary-Token: Umgebungsvariable `MAPILLARY_TOKEN` oder `--token-file` (ohne Token: keine Schilder/Laternen, kein Vergleich)
- Spiel-Texturen (`assets/tracks/alpine_pass/tex`); liegt der Ordner im Repo unter `tools/<name>/`, wird er selbst gefunden, sonst `--assets`

## Aufruf
    python3 build.py --start 49.0043741,9.4958161 --end 49.0043521,9.4955697 --out /pfad/ausgabe \
        --car <repo>/assets/cars/axon/axon.glb [--road strasse.geojson] [--photo auto|none|<id>]

`--photo auto` nimmt ein Foto auf der Straße kurz vor der Strecke (belaubte Monate zuerst). Ohne `--pose` gilt die von Mapillary berechnete Kameralage; sie liegt oft einige Meter daneben.
`--road`: Mittellinie(n) als GeoJSON oder `[{"pts": [[lon,lat],...]}]`. Ohne Angabe OpenStreetMap (Overpass);
ist das nicht erreichbar, eine gerade Linie Start–Ende (nur zum Testen brauchbar).
`--pose`, `--attributes`: optional genauere Kameralage bzw. Hausmerkmale aus einem anderen Programm.

## Cache und Datenmengen
`<cache>/32_<x>_<y>/{dgm,dom,lod2,dop}` je 2-km-Kachel; jederzeit löschbar. Nur LGL Baden-Württemberg.

| Download | je 2-km-Kachel | Art |
|---|---|---|
| Luftbild DOP20 | 291 MB | gemessen (Content-Length, eine Kachel) |
| Gelände DGM1 | 14 MB | gemessen |
| Oberfläche DOM1 | 13 MB | gemessen |
| Gebäude LoD2 | 2 MB (Ortslage) | gemessen |
| Poly Haven (einmalig) | ca. 12 MB | gemessen |

Zusammen rund 320 MB Download je Kachel. Erstlauf mit leerem Cache für diesen Ausschnitt (2 Kacheln): ca. 10 min, fast nur Download, 880 MB auf der Platte (gemessen, `--no-render`). 30 km Strecke: grob 16–25 Kacheln, 5–8 GB (Schätzung).

## Laufzeit
Dieser Ausschnitt mit gefülltem Cache: ca. 65 s auf 4 CPU-Kernen ohne Grafikkarte, davon ca. 33 s Erzeugen
und 32 s Software-Rendern (gemessen). Die Laufzeit je ganzer Kachel ist **nicht gemessen**: das Programm baut
bisher einen Ausschnitt (Detailzone 45 m, Kulisse 245 m), noch keine fortlaufende Strecke in Abschnitten.

## Was aus welchen Daten kommt
- Häuser: LoD2-Form; Stockwerke, Fenster, Tür, Regenrinne, Fallrohr, Kamin nach Regeln; Dachfarbe aus dem Luftbild;
  Wandfarbe aus dem Foto (nur mit Vergleichsfoto), sonst Palette; Fensterläden nach Bautyp-Regel (steiles Dach, 2+ Stockwerke)
- Gelände: DGM1; Gras/Pflaster/Erde aus der Luftbildfarbe; Stützmauer bei Geländesprung am Gehweg
- Straße: Mittellinie, feste Breite (`--road-width`), Markierung als Standard
- Bäume, Hecken: DOM1 minus DGM1 minus Gebäude, nur wo das Luftbild grün ist; Arten/Formen erfunden
- Laternen, Ampeln, Schilder: Mapillary-Kartenobjekte, Mehrfachfunde zusammengefasst (Lage auf einige Meter)

## Lizenzen und Nennung
© LGL, www.lgl-bw.de (dl-de/by-2-0) · Fotos: Mapillary-Urheber, CC BY-SA 4.0 · Poly Haven CC0 · OSM ODbL
