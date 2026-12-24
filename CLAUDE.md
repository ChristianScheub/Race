# Regeln für alle Sessions in diesem Repo

Lies zuerst `docs/KONZEPT.md`, `docs/ARCHITEKTUR.md` und dein Paket in `docs/ARBEITSPAKETE.md`.

## Verbindlich

- **Nie auf den Auftraggeber warten.** Keine Rückfragen an ihn (auch kein `AskUserQuestion`), selbst entscheiden und die Entscheidung festhalten. Bei Sperren einen anderen Weg nehmen und der Koordination melden.
- Nichts Kostenpflichtiges. Modelle, Töne und Code selbst erzeugen, keine fremden Add-ons. Einzige Ausnahme: CC0-Texturen und -HDRIs von Poly Haven, falls erreichbar; Quelle in `docs/ASSET_QUELLEN.md` notieren.
- Grafik so gut wie möglich, siehe `docs/KONZEPT.md`.
- Keine echten Automarken, Logos oder nachgebauten Fahrzeuge und Strecken.
- Das Repo ist öffentlich: keine Schlüssel, Token oder persönlichen Daten.
- Nur in den Verzeichnissen deines Pakets arbeiten. Schnittstellen nicht ohne Absprache ändern.
- Kein Git LFS. Binärdateien klein halten (Budgets in `ARCHITEKTUR.md`).

## Werkzeuge

- Godot 4.7.2: `https://github.com/godotengine/godot-builds/releases/download/4.7.2-stable/`
- Blender: `pip install bpy` (Python 3.13) oder `apt-get install blender`
- Tests (sobald vorhanden): `godot --headless --path . --script res://tests/run_tests.gd`

## UX-Freigabe (Pflicht für alle UI- und Blender-Assets)

1. Vorschaubilder bzw. Bildschirmfotos in den eigenen Branch unter `docs/previews/<bereich>/` legen und pushen.
2. Der UX-Session per `send_message` Branch und Dateipfade schicken.
3. Nachbessern, bis `UX-Freigabe: JA` vorliegt. Das Urteil steht auch als Kommentar im Pull Request.
4. Ohne Freigabe wird nicht zusammengeführt.

## Ablauf

- Eigener Branch `claude/<thema>`, Pull Request gegen `main`. Nicht selbst zusammenführen: die Koordination führt per Squash zusammen.
- Große Binärdateien erst im fertigen Stand committen, nicht jede Zwischenfassung.
- Commits und Code auf Englisch, Dokumente für den Auftraggeber auf Deutsch.
- Vor dem Pull Request selbst prüfen: Tests laufen, Bildschirmfotos oder Vorschauen angesehen.
- Im Pull Request ehrlich nennen, was nicht geprüft ist.
