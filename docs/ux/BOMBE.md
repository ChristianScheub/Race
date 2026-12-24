# Was bis „Bombe“ noch fehlt

Stand: 24.12.2026, 21:00 UTC. Neu priorisiert nach dem Urteil „Auflösung und Effekte noch ultra unrealistisch“ (`docs/GRAFIKOFFENSIVE.md`). Gepflegt von der UX-Session.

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

Auftraggeber: Autos ok, Strecke „verwaschen, unsauber, ungenau, unscharf“; Ziel beinahe Real Racing 3. Stand PR #48, Referenz ist ein kleines Real-Racing-3-Bild von Wikipedia (416×239, ältere Version, nicht für Schärfe geeignet).

| Rang | Punkt | Note 1–5 | Nächster Schritt | Paket |
|---|---|---|---|---|
| 1 | Zuschauer sehen wie Spielfiguren aus | 1 | fotobasierte, gedeckte Menschenkarten | Strecken |
| 2 | Auto fast schwarz, ohne Spiegelung | 1 | Sonde mit HDRI, Licht aufs Heck, Klarlack | Fahren |
| 3 | Auto nur 17 % breit (Ziel 28–40 %) | 2 | Kamera näher und tiefer | Strecken, Fahren |
| 4 | Hänge glatt, Felszacken, kahle Tribünen | 2 | Wald, Fels, Gliederung | Strecken |
| 5 | Bonbonfarben | 2 | Sättigung senken | Fahren, Strecken |
| 6 | Kaum Schattenwurf und Verdeckung | 2 | tiefere Sonne, gebacken | Strecken |
| 7 | Randlinie zerfranst, kein Kiesbett | 3 | Linie, Kies, hohes Gras | Strecken |
| 8 | Blasses Mittelfeld vor den Bergen | 3 | ins Panorama einarbeiten | Strecken |

Schwarz/Weiß-Umfang ist jetzt in Ordnung (nicht mehr verwaschen). Bewegungsunschärfe im Rennbild ist noch ungeprüft.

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
