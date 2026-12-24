# Race (Arbeitstitel)

Eigenes 3D-Rennspiel für Android und iOS, gebaut mit Godot 4.7. Im Aufbau.

- [Konzept](docs/KONZEPT.md)
- [Architektur und Schnittstellen](docs/ARCHITEKTUR.md)
- [Arbeitspakete](docs/ARBEITSPAKETE.md)
- [Messlatte Grafik und Bedienung](docs/ux/MESSLATTE.md)

## App herunterladen

Es gibt zwei Quellen:

- **[Releases → `latest`](https://github.com/ChristianScheub/Race/releases/tag/latest):** der letzte Stand von `main`, mit `race.apk` und `race-unsigned.ipa`. Entsteht automatisch nach jedem Zusammenführen.
- **Actions → Lauf „Build“ → Artifacts:** Stände einzelner Pull Requests (`race-android-apk`, `race-ios-unsigned-ipa`). Dafür muss man bei GitHub angemeldet sein; die Datei kommt als ZIP.

## Android installieren

Nötig: ein Gerät mit 64-Bit-ARM (arm64).

1. `race.apk` auf das Handy laden und öffnen.
2. Android fragt nach „Installation aus unbekannten Quellen“: für den Browser bzw. Dateimanager erlauben.
3. Falls Play Protect warnt: „Trotzdem installieren“.

Die APK ist mit einem Test-Schlüssel signiert, den die Pipeline selbst erzeugt und im Actions-Cache aufbewahrt. Geht er verloren, oder stammt die neue APK aus einem anderen Cache (z. B. Pull Request vor dem ersten Lauf auf `main`), meldet Android „App nicht installiert“. Dann die alte Version deinstallieren (der Spielstand geht dabei verloren).

## iPhone installieren

Die IPA ist **unsigniert** und lässt sich so nicht installieren. Kostenlos geht es mit einer Apple-ID und einem Computer:

1. [Sideloadly](https://sideloadly.io) (Windows/macOS) oder [AltStore](https://altstore.io) einrichten.
2. `race-unsigned.ipa` auswählen, mit der eigenen Apple-ID signieren und installieren.
3. Auf dem iPhone unter *Einstellungen → Allgemein → VPN & Geräteverwaltung* dem Entwicklerprofil vertrauen; ab iOS 16 zusätzlich den *Entwicklermodus* einschalten.

Mit kostenloser Apple-ID läuft die App 7 Tage, dann neu signieren. Mit dem Apple Developer Program (99 $/Jahr) ein Jahr.

## Probefahrt

Auf dem Startbildschirm „Probefahrt“ antippen (bis die Menüs fertig sind). Fährt die Strecke „Hafen bei Nacht“, solange sie fehlt eine Teststrecke.

| | Touch | Tastatur | Gamepad |
|---|---|---|---|
| Lenken | Pfeile links unten (oder Neigen) | Pfeile / A, D | linker Stick |
| Gas, Bremse/Rückwärts | rechts unten | ↑, ↓ / W, S | Trigger |
| Nitro | Blitz | Umschalt | X |
| Driften (Handbremse) | Reifenspuren | Leertaste | A |

## Entwickeln

Godot 4.7.2, keine Add-ons.

```bash
godot --headless --path . --import                          # einmal nach dem Klonen und bei neuen Dateien
godot --headless --path . --script res://tests/run_tests.gd  # Tests (-- <Filter> für einzelne Dateien)
tools/ci/screenshot.sh res://src/core/boot.tscn build/shot.png 45
```

**Tests:** Datei `tests/<bereich>/test_*.gd`, `extends TestCase`, Methoden `test_*`. Ein Test schlägt auch fehl, wenn er nichts prüft oder wenn ein Skript- oder Engine-Fehler auftritt, den er nicht mit `expect_errors(n)` angekündigt hat.

**Bildschirmfotos:** brauchen `xvfb` und `mesa-vulkan-drivers` (Software-Rendering).

## Pipeline

`.github/workflows/build.yml` läuft bei Pull Requests, Pushes auf `main` und von Hand: Tests und Bildschirmfoto, APK, Start-Test im Android-Emulator, unsignierte IPA auf einem macOS-Runner; auf `main` zusätzlich das Vorab-Release `latest`. Es braucht keine Konten, Secrets oder bezahlten Dienste.
