# Regeln für alle Sessions in diesem Repo

Lies zuerst `docs/KONZEPT.md`, `docs/ARCHITEKTUR.md` und dein Paket in `docs/ARBEITSPAKETE.md`.

## Verbindlich

- Nichts Kostenpflichtiges. Keine heruntergeladenen Modelle, Texturen, Töne oder Add-ons; alles selbst erzeugen.
- Keine echten Automarken, Logos oder nachgebauten Fahrzeuge und Strecken.
- Das Repo ist öffentlich: keine Schlüssel, Token oder persönlichen Daten.
- Nur in den Verzeichnissen deines Pakets arbeiten. Schnittstellen nicht ohne Absprache ändern.
- Kein Git LFS. Binärdateien klein halten (Budgets in `ARCHITEKTUR.md`).

## Werkzeuge

- Godot 4.7.2: `https://github.com/godotengine/godot-builds/releases/download/4.7.2-stable/`
- Blender: `pip install bpy` (Python 3.13) oder `apt-get install blender`
- Tests (sobald vorhanden): `godot --headless --path . --script res://tests/run_tests.gd`

## Ablauf

- Eigener Branch `claude/<thema>`, Pull Request gegen `main`. Nicht selbst zusammenführen.
- Commits und Code auf Englisch, Dokumente für den Auftraggeber auf Deutsch.
- Vor dem Pull Request selbst prüfen: Tests laufen, Bildschirmfotos oder Vorschauen angesehen.
- Im Pull Request ehrlich nennen, was nicht geprüft ist.
