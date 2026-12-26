# Konzept (Arbeitstitel „Race“)

Stand: 24.12.2026. Alle Entscheidungen trifft die koordinierende Session, der Auftraggeber hat das so festgelegt.

## Rahmenbedingungen

- Nichts, was Geld kostet: keine gekauften Assets, keine bezahlten Lizenzen oder Dienste.
- Automodelle und Strecken werden mit Blender gebaut, auch auf Basis freier Modelle und Materialien (Quellen in `docs/ASSET_QUELLEN.md`).
- Builds (APK und IPA) laufen automatisch über GitHub Actions.
- Ein eigenes Spiel: eigener Name, erfundene Marken, eigene Strecken. Keine echten Marken, Logos oder nachgebauten Fahrzeuge. Exception: public roads generated from open geodata, see `docs/TRACKS_FROM_DATA.md`.
- Der Auftraggeber arbeitet selbst nicht mit.

## Engine: Godot 4.8

| Kriterium | Godot 4.7 | Unity 6.7 | Unreal 5.8 |
|---|---|---|---|
| Kosten und Konto | frei, kein Konto | Personal gratis, braucht Lizenzaktivierung mit Konto | frei bis 1 Mio. $, braucht Epic-Konto |
| CI ohne Zutun | einfach | Aktivierung umständlich | sehr schwer (Größe, Bauzeit) |
| Arbeit in Cloud-Sessions | Text-Dateien, läuft hier | Download gesperrt | unpraktisch |
| Grafikobergrenze auf dem Handy | gut | sehr gut | sehr gut |

Godot gewinnt, weil alles ohne Konto, ohne Kosten und vollautomatisch geht. Der Preis dafür: die Grafikobergrenze liegt unter Unity und Unreal.

- Renderer: auf Handys `mobile`, am Rechner Forward+, OpenGL (`gl_compatibility`) als Rückfall
- Sprache: GDScript mit statischen Typen
- Physik: Jolt (in Godot enthalten)
- Querformat; Bildraten siehe Grafikziel

## Grafikziel: maximaler Fotorealismus

Kein stilisierter oder Low-Poly-Look. Ein Bildschirmfoto soll auf den ersten Blick wie ein Foto bzw. wie Need for Speed wirken.

- hochwertige freie Modelle (CC0, CC-BY) als Basis, in Blender angepasst; Fotomaterialien und Foto-HDRIs
- Klarlack-Lack mit Flocken, Reflexionen, gebackenes Licht, nasse Straße, Glow, Farbkorrektur, Bewegungsunschärfe, Partikel
- Handys: `mobile`-Renderer (godot#123060 ist in 4.8 behoben), OpenGL als Rückfall
- Grafik hat Vorrang: Mittelklasse mindestens 30 fps, Topgeräte 60 fps

Jedes UI- und Blender-Asset braucht die Freigabe der UX-Session.

## Inhalt Version 1

- **6 Autos** in 3 Klassen: Lumo S, Tarva GT (C), Strix RS, Korvid V8 (B), Zephra X, Axon One (A)
- **3 Strecken:** Hafen bei Nacht (Rundkurs), Alpenpass (Sprint), Wüstenring (schneller Rundkurs, Sonnenuntergang)
- **Modi:** Rundkurs, Sprint, Zeitfahren mit Geist, Eliminierung, Drift
- **Karriere:** Serien je Klasse, Spielwährung nur durch Fahren, Upgrades (Motor, Reifen, Bremsen, Nitro), Lackfarben
- **Steuerung:** Tasten oder Neigen, Lenkhilfe, optional automatisches Gas
- **Offline:** kein Server, kein Konto, keine Werbung, keine Käufe

Später möglich: Drag-Rennen, mehr Autos und Strecken. Kein Echtzeit-Multiplayer.

## Was ohne Geld nicht geht

- **iPhone:** Die Pipeline erzeugt eine **unsignierte** IPA. Zum Installieren muss sie signiert werden: mit kostenloser Apple-ID über Werkzeuge wie Sideloadly oder AltStore (läuft 7 Tage) oder mit dem Apple Developer Program (99 $ pro Jahr).
- **Stores:** App Store und Play Store kosten Gebühren, also vorerst keine Veröffentlichung dort.
- **Android:** Die APK ist mit einem Test-Schlüssel signiert und direkt installierbar.

## Ungeprüft, solange niemand ein Handy nimmt

Leistung, Hitzeentwicklung und Fahrgefühl lassen sich nur auf echten Geräten beurteilen. Die Pipeline prüft Tests, Builds und Bildschirmfotos.
