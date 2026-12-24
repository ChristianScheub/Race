# Grafikoffensive

Urteil des Auftraggebers: Auflösung und Effekte sind noch „ultra unrealistisch“. Das hat jetzt Vorrang vor neuen Funktionen.

## Befunde auf `main` (da5f7e2)

| Befund | Stelle | Folge |
|---|---|---|
| Handys der Stufe Mittel rendern 3D mit 77 %, Niedrig mit 67 % | `src/core/graphics.gd`, `apply_viewport` | unscharf |
| Nur MSAA 2x (Ultra 4x), keine Nachschärfung | ebd. | Flimmern an Zäunen und Kanten |
| `mesh_lod_threshold` 2,0 (Mittel), 4,0 (Niedrig) | ebd. | kantige Modelle |
| Reflexionssonde nur ab „Hoch“ | `src/camera/chase_camera.gd` | Lack auf den meisten Handys stumpf |
| Streckenstufe „medium“: keine Lampen-Glanzlichter | `track_environment.gd` | nasse Straße wirkt trocken |
| Rauch: ein weiches Einzelbild, 36 Teilchen, Deckkraft 0,22, unbeleuchtet | `src/fx/car_effects.gd` | wirkt wie Schleier |
| Nitro: zwei kleine Kegel | ebd. | keine Wucht |
| Autos fehlen auf `main` (PR #9) | | Ersatzkarossen im Rennen |

## Aufträge

**Fahren** (Renderer, Effekte, Kamera)
1. Native Auflösung als Standard ab Stufe Mittel. Dynamische Auflösung nur als Notbremse: in Schritten bis 0,8, wenn die Bildzeit dauerhaft über 33 ms liegt, danach wieder hoch.
2. Saubere Kanten: MSAA 4x, wo die Bildrate reicht, sonst FXAA oder TAA prüfen; anisotrope Filterung 16x; LOD-Schwelle höchstens 1,0 ab Mittel.
3. Reflexionssonde fürs Spielerauto schon ab Mittel (kleiner oder seltener erneuert).
4. Effekte: Rauch als beleuchtete Bildfolge (Flipbook, mit Blender selbst rendern), weiche Teilchenkanten, Reifenspuren, Nitro mit Bildfolge, Licht auf der Straße und Hitzeflimmern, Staub in der Wüste, Gischt auf nasser Straße.
5. Bild wie aus der Kamera: Farbkorrektur-LUT je Strecke, Bloom, dezente Vignette und Linsenreflexe.
6. Einblendbare Bildraten-Anzeige (Schalter in den Einstellungen mit „Rennen und Menüs“ abstimmen).

**Strecken**
1. Nasse Straße auch auf „medium“: Lampen- und Neonspiegelungen billig im Fahrbahn-Shader.
2. Gescannte Modelle und Texturen (Poly Haven, CC0) statt Grundkörpern; nahe Flächen 2048 px mit Detail-Normalmap.
3. Ferne als hochaufgelöstes Panorama statt Low-Poly-Bergen.
4. Hochwertige Texturkompression (ASTC) für Fahrbahn und nahe Flächen.

**Autos**
1. Zuerst PR #9 auf `main`.
2. Lack mit Metallic-Flocken und Klarlack, Reifenflanken und Profil, Bremsscheiben, Scheinwerfer mit Tiefe, Innenraum.

**UX-Prüfung**
- Bewerten in Stufe „Hoch“, Forward+, 2400×1080, direkt neben einem Vorbildbild; zusätzlich Stufe „Mittel“, weil die meisten Handys so starten. `BOMBE.md` nachführen.

## Regeln

- Vorher-/Nachher-Bild in jedem Grafik-PR.
- Was auf echten Geräten nicht gemessen ist, im PR so benennen. Die Bildrate ist bisher nirgends auf einem Handy gemessen.
