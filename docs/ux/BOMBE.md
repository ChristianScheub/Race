# Was bis „Bombe“ noch fehlt

Stand: 24.12.2026, 17:25 UTC. Gepflegt von der UX-Session, wird bei jeder Lieferung aktualisiert.

**Grundlage:** Rennbilder (`claude/race-ui`: `docs/previews/ui/race_*.jpg`), Fahrbilder (`claude/driving`: `docs/previews/driving/`), Hafen auf `main` (`docs/previews/tracks/`, `mobile`-Renderer), Auto (`claude/cars`) und Play-Store-Bilder von NFS No Limits, Asphalt Legends und CarX Street (Werbematerial, also eher geschönt).

**Nicht beurteilt:** Bildrate, Fahrgefühl, Ton, Touch auf echtem Gerät. Tuning lag noch in keinem Bild vor.

Die Rennbilder zeigen noch den alten Low-Poly-Hafen; sie zählen hier nur für HUD und Gegner.

## Priorisierte Liste

| Rang | Was fehlt (Vorbild → wir) | Paket | Stand |
|---|---|---|---|
| 1 | Gegner sind richtige Autos. Bei uns fahren **Quaderautos** mit; im Vorbild hat jedes Feld verschiedene, detaillierte Wagen. Erst ein Auto von sechs ist da. | Autos, Menüs | offen |
| 2 | Nasse Nachtstraße mit Spiegelungen von Neon und Lampen. Auf `main` liegen **zwei gerade helle Streifen** auf jeder Ansicht, ohne Quelle; Nässe und Spiegelungen aus dem Muster sind kaum noch da. | Strecken | offen |
| 3 | Das Auto ist der Star: Lack spiegelt Lichtbänder, leuchtet an den Kanten, Flocken, satter Kontaktschatten. Bei uns nachts stumpf, Schatten schwach. | Fahren, Autos | offen |
| 4 | Nitro mit langen Flammen, Licht auf der Straße, Blickwinkelstoß, Randeffekt. Bei uns zwei kleine Kegel; Bild fast wie ohne Nitro. | Fahren | offen |
| 5 | Drift mit dicken Rauchwolken und schwarzen Spuren. Bei uns ein blasser Schleier, keine Spuren sichtbar. | Fahren | offen |
| 6 | Kulisse ohne Grundkörper: Hochhäuser sind schwarze Klötze mit Fensterpunkten, das Schiff ein schwarzer Balken, die Brücke eine glatte weiße Platte, Kräne dünne gelbe Drähte. | Strecken | offen |
| 7 | Farbe und Kontrast: Vorbilder sind satt mit warm-kalt-Kontrast; unser Bild ist grau-braun und flau. | Strecken, Fahren | offen |
| 8 | Containerwände mit Tiefe: gebackene Verdeckung, Rost, Dellen, versetzte Stapel statt identischer Blöcke mit riesiger Schrift. | Strecken | offen |
| 9 | Leben am Rand und Wahrzeichen: Fahnen, Bögen, Kurvenpfeile, Funken, Dampf, Lichtmasten in dichter Folge. | Strecken | offen |
| 10 | Unschärfe nur am Rand: bei uns verschmiert bei 220 km/h und Nitro auch das Heck des eigenen Autos. | Fahren | offen |
| 11 | Touch-Knöpfe im Spielstil statt großer dünner Kreise; Bremse und Handbremse sind als Symbol nicht erkennbar. | Fahren | offen |
| 12 | Heck und Innenraum: weißer Überrollkäfig zieht den Blick, Heckanbauten wirken angeklebt. | Autos | offen |
| 13 | Menüs mit Auto in beleuchteter Halle. Geprüft (PR #20): Oberflächen gut; die Studioszene ist überstrahlt, spiegelt falsch und hat keinen Raum. Tuning noch ungesehen. | Menüs | offen |
| 14 | Rennmomente: Ereignisse („Drift +125“, Überholen, Zieleinlauf), Countdown, der keine Gegner verdeckt. | Menüs | offen |
| 15 | Alpenpass und Wüstenring im Foto-Look (die Kampagne braucht beide). Alpenpass knapp vor der Freigabe (Felsanschnitte, helle Büschel, Häuser); Wüste geliefert, noch deutlich offen (Felsen, Kacheln, Gebäude, Boden, Sonnenuntergang). | Strecken | in Arbeit |

## Schon gut

- HUD-Anordnung und Lesbarkeit entsprechen den Vorbildern.
- Verfolgerkamera: Auto etwa 29 % der Bildbreite, Sichtweite passt.
- Tempo 220 ist im Standbild klar von 50 zu unterscheiden.
- Axon One besteht in den Blender-Bildern den Foto-Test.
- Die Fahrbahntextur ist echter Asphalt.
