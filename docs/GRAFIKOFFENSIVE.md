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

## Runde 2: erst ein Schaubild, dann die Breite

Auftraggeber: Ziel ist beinahe Real Racing 3, davon sind wir weit weg.

Die Arbeit war bisher über drei Strecken und sechs Autos verteilt. Jetzt gilt: **ein Bild** muss überzeugen, erst dann wird übertragen.

**Das Schaubild:** Alpenpass am späten Nachmittag (noch Tageslicht), Start/Ziel und die erste Kurve, ein Auto (Axon One) in der Verfolgerkamera, Stufe Hoch, Forward+, 2400×1080. Die UX-Prüfung legt es direkt neben ein Bild aus Real Racing 3 und urteilt je Punkt.

| Punkt | Maßstab | Paket |
|---|---|---|
| Himmel und Umgebungslicht | Foto-HDRI mit Wolken und tiefer Sonne (Poly Haven), lange Schatten | Strecken |
| Lack | Himmel und Umgebung spiegeln scharf, Klarlack, Flocken; kein mattes oder schwarzes Auto | Fahren, Autos |
| Schatten | weicher, dichter Kontaktschatten, Schattenwurf von Bäumen und Häusern | Fahren, Strecken |
| Licht gebacken | mit Blender Cycles: indirektes Licht und Verdeckung auf Gelände, Bauten, Leitplanken | Strecken |
| Fahrbahn und Rand | Gummispuren, Flicken, Randsteine, Kies, dichtes Gras als Karten | Strecken |
| Bäume, Felsen, Bauten | gescannte Modelle und Fotomaterial, keine selbstgebauten Grundformen im Blickfeld | Strecken |
| Streckenrand | dichte Baumwände beiderseits, Fangzaun, wenige matte Banden; **keine Zuschauer** | Strecken |
| Karosserie | keine Dellen, saubere Fugen, Leuchten mit Tiefe | Autos |
| Farbe | ein gedeckter Farbklang wie bei einem Foto, dunkles Grün, keine Bonbonfarben | Fahren, Strecken |

Reihenfolge: Zuerst der Deadlock (Autos, Fahren), das Schaubild läuft parallel (Strecken). Nachtstrecken folgen danach; bei Tageslicht ist Fotorealismus am besten erreichbar.

Stand nach dem Vergleich mit fünf Real-Racing-3-Bildern (`docs/ux/BOMBE.md`): Die Wirkung kommt aus Himmel, Licht, Farbklang, Baumwänden und spiegelndem Lack, nicht aus mehr Geometrie. Keine weiteren Objekte und Bauten. Die Start-Gerade wird dafür flach und dicht von Bäumen gesäumt, kahle Hänge sind nicht im Bild. Bis das Schaubild überzeugt, keine neuen Funktionen und keine Arbeit in die Breite. Ausnahme: Die Menüs werden parallel auf Bildkarten mit eigenen Renderbildern umgebaut („Rennen und Menüs“).

## Runde 3: Foto statt Modell

Auftraggeber zum Spielbild 0.1.174: besser, aber noch Meilen von realistischer Grafik entfernt. Kleine Schritte an modellierter Landschaft reichen nicht.

- **Ferne ist ein Foto:** ab etwa 60 m HDRI eines echten Orts, Sonne passend, keine modellierten glatten Hügel im Bild. (Strecken)
- **Vordergrund in Fototreue:** Streckenrand-Modelle unter `assets/props/` mit gebackener Verdeckung: Leitplanke, Fangzaun, Reifenstapel, Masten, Grasbüschel, Bäume. (Autos, für Strecken)
- **Licht:** Tonemapping, SSAO und Kontaktschatten ab „Hoch“, bessere Sonnenschatten, Luftperspektive, Spiegelung aus dem HDRI. (Fahren)
- **Versuch:** eigenständige Foto-Testszene, um das Erreichbare in der Engine zu messen. (Rennen und Menüs)
- **Gebackenes Licht** mit Blender Cycles auch am Alpenpass (wie Unreals Lightmaps). (Strecken)
- Zurückgestellt: eigene Silhouetten je Auto.

Maßstab des Auftraggebers: „wie man es mit Unreal hinbekommt“. Entscheidung: Die Engine bleibt Godot. Unreal braucht ein Epic-Konto des Auftraggebers und eigene, starke Build-Rechner (die kostenlosen GitHub-Runner sind zu klein), und der Wechsel wäre ein Neuanfang. Ob Material oder Engine die Grenze ist, zeigt die Foto-Testszene: dieselbe Szene in Cycles, in Godot voll und in Godot mit Handy-Einstellungen.

Grenze: Real Racing 3 entsteht mit großem Team und jahrelang gebauten Daten. Ziel ist, so nah wie mit freien Scans und Fotos möglich heranzukommen; Bildrate und Größe der App bleiben zu messen.

