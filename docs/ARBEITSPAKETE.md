# Arbeitspakete

Höchstens 5 Cloud-Sessions. Die koordinierende Session plant, prüft und führt zusammen; sie programmiert nicht.

## Welle 1 (parallel)

### 1. Grundgerüst und Pipeline
- Godot-4.7.2-Projekt laut `ARCHITEKTUR.md` (Renderer, Jolt, Autoloads, Eingaben, Querformat) mit einer kleinen Startszene.
- Test-Läufer `tests/run_tests.gd` mit Basisklasse, ohne fremde Add-ons.
- Bildschirmfoto-Werkzeug (Software-Rendering unter Xvfb).
- GitHub Actions bei Pull Request, Push auf `main` und von Hand: Tests, APK, **unsignierte IPA** (macOS-Runner), Artefakte. Auf `main` zusätzlich ein fortlaufendes Vorab-Release `latest` mit beiden Dateien.
- Keine Schlüssel oder Geheimnisse ins Repo. Der Android-Test-Schlüssel entsteht in der Pipeline und bleibt im Actions-Cache.
- Wenn stabil machbar: Start-Test der APK im Android-Emulator mit Bildschirmfoto.
- `README.md`: wie man APK und IPA lädt und installiert.

**Fertig, wenn:** die Pipeline im Pull Request grün ist und APK und IPA als Artefakte vorliegen.

### 2. Autos
6 Autos per Blender-Python (`pip install bpy` oder `apt-get install blender`), reproduzierbar, mit `data/cars/*.json` und je einem gerenderten Vorschaubild (PNG, höchstens 300 KB).

**Fertig, wenn:** alle 6 den Vertrag erfüllen (per Skript geprüft) und die Vorschaubilder klar unterscheidbare, gut aussehende Autos zeigen.

### 3. Strecken
3 Strecken per Blender-Python mit Fahrbahn, Banden, Kulisse, `data/tracks/*.json` und Vorschaubildern.

**Fertig, wenn:** alle 3 den Vertrag erfüllen (per Skript geprüft: Mittellinie auf der Fahrbahn, keine Überschneidungen, Startplätze frei).

## Welle 2 (nach dem Zusammenführen des Grundgerüsts)

### 4. Fahren
Arcade-Fahrphysik (Raycast-Räder), Touch-, Neige- und Tastatursteuerung, Verfolgerkamera, Effekte (Rauch, Funken, Tempo), erzeugter Motor-Sound, Lackmaterial.

**Fertig, wenn:** Tests belegen, dass Beschleunigung und Höchstgeschwindigkeit zu den Auto-Daten passen und das Auto in Kurven beherrschbar bleibt.

### 5. Rennen und Menüs
Rennablauf für alle 5 Modi, KI-Gegner auf der Ideallinie, HUD, Hauptmenü, Garage, Karriere, Upgrades, Speichern, Einstellungen.

**Fertig, wenn:** ein kompletter Durchlauf (Menü → Rennen → Belohnung → Garage) automatisiert durchläuft und die KI jede Strecke beendet.
