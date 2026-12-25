# Was bis „Bombe“ noch fehlt

Stand: 24.12.2026, 21:45 UTC. Gepflegt von der UX-Session. Auftraggeber: „in allem deutlich schlechter“ als Real Racing 3. Das stimmt für das Bild im Rennen.

## Grundlage und Grenzen

- Referenz: fünf Real-Racing-3-Bilder vom Auftraggeber (Werbe- bzw. Fotomodus, ohne HUD und Menüs). Sie liegen nicht im Repo.
- **HUD und Menüs kann man damit nicht vergleichen.** Deren Listen stützen sich auf NFS No Limits, CarX Street und Asphalt.
- Unser Stand: Schaubild `f5a58ac`, Fahr-Bilder `716c396`/`7b957ce`, Auto-Renderbilder. Nichts auf einem Handy gemessen.
- Sortiert nach Wirkung aufs Bild. Jeder Punkt hat eine Prüfung.

## Erster Test auf einem echten Handy (25.12.2026, Video; Befunde laut Koordination)

Das Video lag der UX-Session nicht vor.

| Befund | Stelle (Anteil der Strecke) |
|---|---|
| 16–23 Bilder pro Sekunde (Ziel: mindestens 30) | ganze Fahrt |
| Zacken im Gelände | 70–75 % |
| Hintergrundfoto scheint durch, schwarze Ferne | 72–90 % |
| Galerie fast schwarz | 31–34 % |
| Straße endet direkt hinter dem Ziel | Ziel |

**Ab jetzt:** Eine Streckenfreigabe braucht Bilder aus dem Spiel entlang der ganzen Strecke (mindestens alle 10 % und an jeder gemeldeten Stelle), mit Bildrate vom Gerät, soweit vorhanden. Bisherige Schaubild-Urteile galten nur für Start und erste Kurve.

**Prüfbedingungen ab Merge von PR #83** (Godot 4.8, Koordination): Handys nutzen den Renderer `mobile` in Stufe „Mittel“, höchstens 1080 Zeilen. Dann werden Bilder unter genau diesen Bedingungen bewertet, nicht in Forward+ „Hoch“.

## Strengerer Maßstab (Auftraggeber, 25.12.2026)

Autos müssen wie echte Serienwagen wirken (Niveau Daimler/BMW, ohne Nachbau); Strecke ohne Löcher auf allen Stufen; Auflösung fotorealistisch.

**Maßstab Autos (Koordination nach Vorgabe des Auftraggebers):** wie in GTA 5/6: erfundene Marken, deutlich an echte Serienwagen angelehnt, aber kein einzelnes Modell nachgebaut, keine Markenzeichen und keine Erkennungsformen (z. B. markentypischer Grill oder Leuchtensignatur). Prüfung je Auto: Ein Betrachter erkennt sofort die Fahrzeugklasse, kann aber keine Marke und kein Modell benennen.

**Die Freigaben der sechs Automodelle (PR #58, #65, #73) ziehe ich zurück.** Sie galten gegen „kein Spielzeug“, nicht gegen Serienwagen. Vergleich mit Serienwagen aus den Real-Racing-3-Bildern (Spiel-Renderings, keine Fotos) und Fachwissen.

| Autos: die drei größten Mängel | Prüfung |
|---|---|
| 1. Alle sechs sind derselbe flache Konzept-Sportwagen | verschiedene Bauformen (Kompakt, Limousine, Coupé, Sportwagen) mit Säulen, Fensterlinie, Bodenfreiheit; Umrisse klar verschieden |
| 2. Serienmerkmale fehlen | Fugen von Türen, Hauben, Tankklappe; Türgriffe; Fensterrahmen; Blinker; Kennzeichenmulde; eigenes erfundenes Emblem |
| 3. Leuchten sind dünne Striche bzw. flache Flächen | Gehäuse mit Glas, Projektoren, Reflektor; Rücklicht mit Volumen |

| Strecke: die drei größten Mängel | Prüfung |
|---|---|
| 1. Löcher in der Welt, durchscheinendes Foto, Straßenende (Gerätetest) | Bilder alle 10 % auf jeder Grafikstufe ohne Loch |
| 2. Bildrate 16–23 fps; alles, was sie mit Auflösung erkauft, macht unscharf | ≥ 30 fps bei voller Auflösung auf dem Testgerät |
| 3. Wiederholung (Baum, Rissmuster) | auf 200 m kein erkennbares Muster |

Für die ganze Strecke und alle Stufen lagen noch keine Bilder vor.

## Korrektur: Spielbilder statt Vorschauskript

„Auto fast schwarz“ und „nur 17 % breit“ stammten aus `tools/blender/tracks/preview.gd` (eigene Kamera, eigener Lack). In den Spielbildern (`claude/driving`, `alpenpass_spiel_*`) ist der Lack rot mit Glanz und das Auto rund 29 % breit: beide Punkte sind dort erfüllt. **Kamera und Lack werden nur noch an Spielbildern bewertet.**

Offen aus den Spielbildern, nach Wirkung: (1) bei 229 km/h kein Tempogefühl, das Bild wirkt wie im Stand (T1 nicht erfüllt, Fahren); (2) der Hang füllt das Bild als Sandwand, kaum Himmel (Strecken); (3) flaches Licht ohne tiefe Sonne (Strecken); (4) Lack spiegelt noch keine erkennbare Umgebung (Fahren).

**T1 (Tempogefühl): Randunschärfe freigegeben** (PR #64). Rest: Stufen und Doppelbilder am Rand (Fahren). Wirkung in Bewegung ungeprüft. Die Farbkorrektur ist ebenfalls in Ordnung.

## 0. Die Straße (Auftraggeber: „Welten“ bei Auflösung und Schärfe)

**Stand PR #48: Schärfe am Alpenpass freigegeben** (100-%-Ausschnitt aus dem Spiel). Offen: neutraleres Grau; Flimmern in Fahrt und Stufe „Mittel“ ungeprüft. Punkt 3 traf den Alpenpass nicht (keine Lightmap). Die Tabelle zeigt den Ausgangsbefund.

Befunde aus `assets/tracks/_import/shaders/road.gdshader` und den Import-Dateien auf `main`. Die Wirkung der Änderungen ist noch nicht erprobt.

| Rang | Befund | Änderung | Paket |
|---|---|---|---|
| 1 | Zu 40 % wird eine zweite, auf 17 m gestreckte Kopie der Textur eingemischt: verwischt das Korn | entfernen oder höchstens 10 %; Variation über Helligkeit | Strecken |
| 2 | Normalmap wird auch trocken zu 45 % plattgedrückt, sie und die Rauheit haben nur 1024 px | volle Stärke, 2048 px | Strecken |
| 3 | Gebackenes Licht kommt als Leuchtfarbe hinzu und ignoriert die Normalmap (Vermutung: deshalb ohne Relief) | Sonnenanteil von der Normalen abhängig machen | Strecken |
| 4 | Fahrbahntextur ohne hohe Qualität importiert (`high_quality=false`, auf Handys ETC2 statt ASTC) | ASTC für Albedo und Normal | Strecken |
| 5 | Trocken wird die Farbe mit 2,3 multipliziert: hell und sandig | dunkler, grauer Asphalt | Strecken |
| 6 | Markierungen werden mit Rauschen zerfressen | scharfe Kante, Abnutzung nur in der Fläche | Strecken |

**Prüfung:** verlustfreier 100-%-Ausschnitt (PNG) der Fahrbahn neben dem Vorbild; einzelne Körner zeigen eine helle und eine dunkle Seite, die Linienkante ist glatt. Vorschaubilder als JPG unter 300 KB taugen nicht zum Schärfeurteil.

## 1. Strecke, Licht und Schatten (Schaubild)

Motiv: später Nachmittag, keine Zuschauer (Koordination). Empfehlung: flache, baumgesäumte Gerade.

| Rang | Was | Prüfung | Paket |
|---|---|---|---|
| 1 | Wolkenhimmel mit tiefer Sonne, passend ausgerichtet | Himmel hat Wolkenstruktur auf ≥ 2/3; Sonne unter 25° | Strecken |
| 2 | Lange Schatten über die Fahrbahn | ≥ 3 erkennbare Schattenformen auf der Straße im Bild | Strecken, Fahren |
| 3 | Dunkles Grün, ein Farbklang | Helligkeit (HSV-V, Median) von Gras und Laub ≤ 40 %; wir 55–58 %, Vorbild 18–35 % (zwei Bilder gemessen) | Fahren, Strecken |
| 4 | Baumwände mit durchbrochener Silhouette, Fangzaun | kein kahler Hang und keine gerade Baumkante im Blickfeld; ≥ 3 Baumarten | Strecken |
| 5 | Luftperspektive | fernste Baumreihe sichtbar heller und bläulicher als die nahe | Strecken |
| 6 | Fahrbahn gealtert | Randlinie ausgeblichen, durchgehend, nicht zerfranst; Gummispuren | Strecken |

## 2. Auto

Modellfreigaben zurückgezogen, siehe „Strengerer Maßstab“.

| Rang | Was | Prüfung | Paket |
|---|---|---|---|
| 1 | Lack spiegelt Himmel und Umgebung | im 100-%-Ausschnitt Horizontlinie an Seite und Heck erkennbar; nie als schwarze Silhouette | Fahren |
| 2 | Größe im Bild | 28–40 % der Bildbreite in Geradeausfahrt | Fahren, Strecken |
| 3 | Fahrer mit Helm, sichtbarer Innenraum | aus der Verfolgerkamera ist ein Kopf im Cockpit zu sehen | Autos |
| 4 | Leuchten mit Tiefe | Ausschnitt zeigt Glas über mindestens einer inneren Ebene | Autos |
| 5 | Saubere Fugen, eingelassene Lüftungen und Diffusor, keine Dellen | 100 % von hinten: nichts wirkt aufgesetzt, keine Knicke im Glanzlicht | Autos |
| 6 | Lackierungen, Startnummern, erfundene Sponsoren | je Auto ≥ 2 wählbare Designs | Autos, Menüs |

## 3. Effekte

Stand `716c396`: Nitroflammen mit Licht auf der Straße und Reifenspuren sind deutlich besser. Die Referenz hat kein Nitro; Maßstab dafür bleibt NFS.

| Rang | Was | Prüfung | Paket |
|---|---|---|---|
| 1 | Sonnenblendung, Linsenreflex, Bloom bei tiefer Sonne | sichtbar, ohne die Fahrbahn zu verdecken | Fahren |
| 2 | Fahrtunschärfe nur am Rand | Aufnahme aus dem Spiel bei 200 km/h: Auto und Fahrbahnmitte scharf | Fahren |
| 3 | Rauch dichter und beleuchtet | Drift: Wolke mindestens so hoch wie das Rad, noch als zwei blasse Büschel | Fahren |
| 4 | Nitroflamme lebendiger | zwei Bilder zeigen verschiedene Form, kein gerader Zylinder | Fahren |

## 4. HUD und Touch

Verglichen mit einem Real-Racing-3-Rennbild.

| Rang | Was | Prüfung | Paket |
|---|---|---|---|
| 1 | Kamera dicht am Auto | Auto 27–35 % der Bildbreite | Fahren |
| 2 | Leichteres HUD | dunkle Kästen weg bzw. stark zurückgenommen, Lesbarkeit über Schatten | Menüs |
| 3 | Knöpfe leiser | Straße scheint durch, keine Gegner verdeckt | Fahren |
| 4 | Name über Gegnern, Rennmomente | Bild je Ereignis | Menüs |

## 5. Menüs und Garage

**Meine Freigaben aus PR #20 und #34 galten für Bedienbarkeit, nicht für diesen Maßstab.** Für Hauptmenü, Serien, Kampagne, schnelles Rennen und Tuning ziehe ich sie als „fertig“ zurück (U10, U11).

| Rang | Was | Prüfung | Paket |
|---|---|---|---|
| 1 | ~~Serien, Kapitel und Rennen als Bildkarten~~ freigegeben (PR #63). Rest: engere Ausschnitte, mehr Bildvielfalt, später Streckenbilder aus dem Spiel | – | Menüs |
| 2 | ~~Hauptmenü als Übersicht~~ freigegeben (PR #59) | – | – |
| 3 | ~~Tuningteile als Bildkarten~~ freigegeben (PR #66) | – | – |
| 4 | ~~Fortschritt und Medaillen auf den Karten~~ erledigt (PR #63) | – | – |
| 5 | Feste Kopfleiste mit Guthaben, unscharfe 3D-Szene als Hintergrund | alle Menüseiten | Menüs |

## Zurückgestellt, bis das Schaubild überzeugt

Hafen (Skyline, Schiff, Brücke, Neon-Spiegelung), Wüste, übriger Alpenpass, Compatibility-Renderer.
