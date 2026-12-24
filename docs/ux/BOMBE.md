# Was bis „Bombe“ noch fehlt

Stand: 24.12.2026, 21:30 UTC. Neu priorisiert nach dem Urteil „Auflösung und Effekte noch ultra unrealistisch“ (`docs/GRAFIKOFFENSIVE.md`). Gepflegt von der UX-Session.

## Wie belastbar das ist

**Bilder in Stufe „Hoch“, Forward+, 2400×1080 und in Stufe „Mittel“ lagen noch nicht vor.** Verglichen habe ich die neuesten Bilder (1920×1080 bis 2340×1080, Software-Rendering, Grafikstufe meist nicht angegeben) direkt neben Play-Store-Bildern von NFS No Limits (Werbematerial, eher geschönt). Die Noten sind deshalb vorläufig. Die Ursachen in der Spalte „Verdacht“ stammen aus `GRAFIKOFFENSIVE.md` bzw. sind Vermutungen; ich habe sie nicht nachgemessen.

## Schärfe und Effekte (1 = weit weg, 5 = auf Vorbildniveau)

| Merkmal | Note | Was man im Vergleich sieht |
|---|---|---|
| Schärfe, Kanten | 2 | Zäune, Gitter und ferne Kräne zerfallen in Flimmermuster, Fensterpunkte statt Fassaden, gestrichelte Kanten am Auto. |
| Nitro | 1 | Vorbild: breite blauviolette Flamme, die Heck und Straße einfärbt. Wir: zwei kleine weiße Kegel. |
| Reifenrauch | 1 | Vorbild: dichte, beleuchtete Staubwolke. Wir: grauer Schleier. |
| Reifenspuren | 1 | Vorbild: kräftige schwarze Bögen. Wir: in keinem Bild erkennbar. |
| Nässe, Spiegelungen auf der Straße | 3 | Im Hafen jetzt nass mit Lampenspiegelungen; Neon und Umgebung spiegeln noch nicht. |
| Lack und Spiegelung am Auto | 2 | Nachts stumpf und dunkel, keine wandernden Lichtbänder, keine Flocken. |
| Farbe, Bloom, Kamerabild | 2 | Vorbild: warm-kalt, leuchtende Himmel. Wir: grau-braun, flau. |
| Tempogefühl (Unschärfe) | 2 | Verschmiert grob, auch das Heck des eigenen Autos. |
| Funken, Gischt, Staub, Hitzeflimmern | 1 | In keinem Bild gesehen. |

## Zuerst: die Strecke (Schaubild Alpenpass)

Auftraggeber: Autos ok, Strecke „verwaschen, unsauber, ungenau, unscharf“; Ziel beinahe Real Racing 3. Verglichen: Stand der Vorschaubilder aus PR #48 (`f5a58ac`) mit fünf Real-Racing-3-Bildern vom Auftraggeber. Die neuere Änderung `578a664` hat noch keine neuen Bilder.

| Rang | Punkt | Note 1–5 | Nächster Schritt | Paket |
|---|---|---|---|---|
| 1 | Licht und Himmel ergeben keine Stimmung, hartes Mittagsblau | 2 | Foto-HDRI mit Wolken und tiefer Sonne (später Nachmittag), Licht und Dunst darauf abstimmen, lange Schatten über die Fahrbahn | Strecken |
| 2 | Bonbonfarben, kein gemeinsamer Farbklang | 1 | Farbkorrektur je Strecke, Grün dunkel und gedeckt | Fahren, Strecken |
| 3 | Kahle glatte Hänge statt Baumwänden | 1 | dichte, unregelmäßige Baumreihen beiderseits, Fangzaun | Strecken |
| 4 | Auto fast schwarz, ohne Spiegelung | 1 | Sonde mit HDRI, Licht aufs Heck, Klarlack | Fahren |
| 5 | Zuschauer sehen wie Spielfiguren aus | 1 | **ersatzlos entfernen** (Vorbild zeigt keine), Tribünen nur leer und fern | Strecken |
| 6 | Auto nur 17 % breit (Ziel 28–40 %) | 2 | Kamera näher und tiefer | Strecken, Fahren |
| 7 | Grellschwarze und knallige Banden, starre Fahnen | 2 | weniger, matter, verschmutzt; an Leitplanken montiert | Strecken |
| 8 | Fahrbahn: Randlinie zerfranst | 3 | ausgeblichene durchgehende Linie | Strecken |

Schwarz/Weiß-Umfang ist in Ordnung. Bewegungsunschärfe im Rennbild ist noch ungeprüft.

## Weitere Punkte (nach der Strecke)

| Rang | Was fehlt | Paket | Verdacht / erster Schritt |
|---|---|---|---|
| 1 | **Schärfe:** native Auflösung, saubere Kanten, keine vergröberten Modelle. | Fahren | 77 %/67 % Renderauflösung, MSAA 2x, LOD-Schwelle 2–4 |
| 2 | **Autos verbeult:** In Godot haben mehrere Karosserien Knitterfalten und gezackte Kanten an den Scheiben. | Autos, Fahren | vermutlich automatische LODs oder Normalen; auch Netz nach der Verformung prüfen |
| 3 | **Nitro** mit Bildfolge, Licht auf der Straße, Blickwinkelstoß, Hitzeflimmern. | Fahren | |
| 4 | **Drift:** beleuchteter Rauch (Flipbook), Reifenspuren. | Fahren | 36 Teilchen, Deckkraft 0,22, unbeleuchtet |
| 5 | **Nasse Straße:** im Hafen freigegeben (PR #38, „Hoch“ und „Mittel“). Rest: Neon und Farben mitspiegeln, Vordergrund aufhellen, Pfützen; Compatibility-Renderer noch zu dunkel. | Strecken | klein |
| 6 | **Lack:** Reflexionssonde ab „Mittel“, Flocken, Klarlack, Kontaktschatten. | Fahren, Autos | Sonde erst ab „Hoch“ |
| 7 | **Kamerabild:** Farbkorrektur je Strecke, Bloom, Vignette; Unschärfe ohne eigenes Auto. | Fahren | |
| 8 | **Kulisse:** Fernberge im Alpenpass mit Panorama deutlich besser (PR #42), blasse glatte Hänge darunter noch offen; Hochhäuser, Schiff, Brücke, Felswände weiter als Scan bzw. Panorama. | Strecken | in Arbeit |
| 9 | **Nahe Flächen** mit 2048 px und Detail-Normalmap, ASTC. | Strecken | |
| 10 | **Sechs Autos unterscheidbar:** gleiche Front, gleiche Leuchten, vier fast gleiche Umrisse. | Autos | |
| 11 | **Garage und Menü:** freigegeben (PR #34). Rest: Axon-Heck unter der Tafel bei 1280, Untertitel-Kontrast, Gelb wirkt wie Chrom. | Menüs | klein |
| 12 | **Leben am Rand:** Masten, Fahnen, Bögen, Dampf, Zuschauer. | Strecken | |
| 13 | **Touch-Knöpfe** im Spielstil statt großer dünner Kreise. | Fahren | |
| 14 | **Rennmomente:** Ereignisanzeigen, Überholen, Zieleinlauf. | Menüs | |

## Schon gut

- Alle bisher gezeigten Bildschirme freigegeben, inklusive Hauptmenü, Garage und Dialogkarten.
- Alle sechs Autos, alle drei Strecken sind geliefert.
- Kamera, HUD-Anordnung, echte Asphalttextur, Blender-Bilder der Autos.

## Nächste Lieferungen für die Prüfung

Je Grafik-PR Vorher/Nachher, jeweils **2400×1080 in „Hoch“ (Forward+) und in „Mittel“**, mit Angabe der Stufe im Dateinamen: Fahrt bei 220, Nitro, Drift, Hafen nass, ein Auto nah von hinten.

**Nicht beurteilt:** Bildrate (auf keinem Handy gemessen), Fahrgefühl, Ton.
