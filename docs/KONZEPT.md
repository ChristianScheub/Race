# Konzept (Arbeitstitel „Race“)

Stand: 24.12.2026. Alle Entscheidungen trifft die koordinierende Session, der Auftraggeber hat das so festgelegt.

## Rahmenbedingungen

- Nichts, was Geld kostet: keine gekauften Assets, keine bezahlten Lizenzen oder Dienste.
- Automodelle und Strecken entstehen selbst, mit Blender-Skripten.
- Builds (APK und IPA) laufen automatisch über GitHub Actions.
- Ein eigenes Spiel: eigener Name, erfundene Marken, eigene Strecken. Keine echten Marken, Logos oder nachgebauten Fahrzeuge.
- Der Auftraggeber arbeitet selbst nicht mit.

## Engine: Godot 4.7.2

| Kriterium | Godot 4.7 | Unity 6.7 | Unreal 5.8 |
|---|---|---|---|
| Kosten und Konto | frei, kein Konto | Personal gratis, braucht Lizenzaktivierung mit Konto | frei bis 1 Mio. $, braucht Epic-Konto |
| CI ohne Zutun | einfach | Aktivierung umständlich | sehr schwer (Größe, Bauzeit) |
| Arbeit in Cloud-Sessions | Text-Dateien, läuft hier | Download gesperrt | unpraktisch |
| Grafikobergrenze auf dem Handy | gut | sehr gut | sehr gut |

Godot gewinnt, weil alles ohne Konto, ohne Kosten und vollautomatisch geht. Der Preis dafür: die Grafikobergrenze liegt unter Unity und Unreal.

- Renderer: `mobile` (Vulkan bzw. Metal)
- Sprache: GDScript mit statischen Typen
- Physik: Jolt (in Godot enthalten)
- Querformat, Ziel 60 fps auf Mittelklasse-Handys ab etwa 2022

## Grafikziel: das Maximum

Messlatte sind Need for Speed und Real Racing 3. So nah heran, wie es mit selbst gebauten Modellen auf dem Handy geht:

- detaillierte Autos mit sauberen Flächen, Innenraum-Andeutung, Leuchten und Felgen
- PBR-Texturen (Farbe, Normalen, Rauheit) und in Blender vorberechnetes Licht bzw. Umgebungsverdeckung
- Lack-Shader mit Klarlack und Metallic-Flocken, Reflexionen, nasse Straße
- Glow, Farbkorrektur, Bewegungsunschärfe, Rauch, Funken, Reifenspuren, Gischt
- Qualitätsstufen Niedrig bis Ultra mit automatischer Wahl; 60 fps haben Vorrang vor Effekten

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
