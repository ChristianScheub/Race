# Asset-Quellen

Alle fremden Assets mit Quelle, Autor und Lizenz. CC-BY-Einträge müssen auch im Credits-Bildschirm stehen.

## Oberfläche (`src/ui/`)

| Datei | Quelle | Autor | Lizenz |
|---|---|---|---|
| `studio/studio_small_09_1k.hdr` | https://polyhaven.com/a/studio_small_09 | Sergej Majboroda | CC0 |
| `studio/floor_diff.jpg`, `floor_rough.jpg`, `floor_nor_gl.jpg` | https://polyhaven.com/a/concrete_floor_02 | Rob Tuytel | CC0 |
| `fonts/Barlow*.ttf` | https://github.com/google/fonts/tree/main/ofl/barlow und `barlowcondensed` | The Barlow Project Authors | SIL OFL 1.1 (`fonts/OFL.txt`) |

Die Schriften stehen unter der OFL statt CC0/CC-BY: Für Schriften ist das die übliche freie Lizenz, kostenlos und ohne Nennungspflicht im Spiel (wird trotzdem in den Credits genannt).

## Strecken (`assets/tracks/`)

Alles von Poly Haven, CC0. Die Fotos und Scans werden beim Bauen geladen (`tools/blender/tracks/fetch_ph.py`, Prüfsumme der Schnittstelle); im Repo liegen daraus erzeugte Texturen und Modelle.

| Asset | Autor | Lizenz | Wofür |
|---|---|---|---|
| https://polyhaven.com/a/asphalt_pit_lane | Dimitrios Savva | CC0 | Fahrbahn |
| https://polyhaven.com/a/concrete_floor_worn_001 | Dimitrios Savva, Rico Cilliers | CC0 | Beton, Kai, Vorfeld |
| https://polyhaven.com/a/rusty_metal_02 | Rob Tuytel | CC0 | Rost, Stahl, Container |
| https://polyhaven.com/a/concrete_road_barrier | Amal Kumar | CC0 | Banden |
| https://polyhaven.com/a/Barrel_01 | Jorge Camacho | CC0 | Fässer |
| https://polyhaven.com/a/barrel_03 | Serhii Khromov | CC0 | Fässer |
| https://polyhaven.com/a/wooden_crate_02 | James Ray Cock, Jurita Burger | CC0 | Kisten |
| https://polyhaven.com/a/old_tyre | MP | CC0 | Reifenstapel |
| https://polyhaven.com/a/kloppenheim_07_puresky | Greg Zaal, Jarod Guest | CC0 | Nachthimmel |

## Autos

### Car Concept (Grundlage für alle sechs Autos)

- Quelle: https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept
- Autor: Eric Chadwick, © 2024 Darmstadt Graphics Group GmbH
- Lizenz: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- Ursprung laut Quelle: [„Free Concept Car 004“ von Unity Fan](https://sketchfab.com/3d-models/free-concept-car-004-public-domain-cc0-4cba124633eb494eadc3bb0c4660ad7e) (CC0)
- Credits-Text: „Car Concept“ von Eric Chadwick (Darmstadt Graphics Group GmbH), CC BY 4.0, verändert.
- Änderungen: Logos und Marken entfernt (Kennzeichen, Reifenflanke mit Relief, Lenkrad-Emblem; alle drei sind von der Lizenz ausgenommen), Ersatztexturen selbst erzeugt; Vorderräder gerade gestellt; ausgerichtet und skaliert; Knoten und Materialien auf den Projektvertrag umbenannt; Türen und Hauben zu `Body` zusammengefasst; Glas von Transmission auf Alpha-Blend umgestellt; Bremsscheiben-Textur ersetzt; Diffusor, Endrohre, Gitter, Lufteinlässe, Splitter, Leuchten-Innenleben und Kontaktschatten ergänzt (eigene Arbeit); Flocken-Normalmap im Lack entfernt; Farbvarianten entfernt. Die anderen fünf Autos sind davon abgeleitet: Proportionen und Dachlinie verformt, eigene Felgen, Anbauteile, Farben und Kennzeichen (eigene Arbeit). Die CC-BY-Nennung gilt für alle sechs.

## Autos: HDRIs und Schrift (nur Vorschaubilder bzw. erzeugte Texturen)

`quarry_01` (2k) von [Poly Haven](https://polyhaven.com/a/quarry_01), Lizenz CC0.
Die Godot-Testbilder verwendeten zusätzlich `venice_sunset` (CC0, Poly Haven).

DejaVu Sans Bold (freie DejaVu-Lizenz), als Pixel in Reifen- und Kennzeichentextur.
