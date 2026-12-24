# Was bis „Bombe“ noch fehlt

Stand: 24.12.2026, 21:45 UTC. Gepflegt von der UX-Session. Auftraggeber: „in allem deutlich schlechter“ als Real Racing 3. Das stimmt für das Bild im Rennen.

## Grundlage und Grenzen

- Referenz: fünf Real-Racing-3-Bilder vom Auftraggeber (Werbe- bzw. Fotomodus, ohne HUD und Menüs). Sie liegen nicht im Repo.
- **HUD und Menüs kann man damit nicht vergleichen.** Deren Listen stützen sich auf NFS No Limits, CarX Street und Asphalt.
- Unser Stand: Schaubild `f5a58ac`, Fahr-Bilder `716c396`/`7b957ce`, Auto-Renderbilder. Nichts auf einem Handy gemessen.
- Sortiert nach Wirkung aufs Bild. Jeder Punkt hat eine Prüfung.

## 0. Die Straße (Auftraggeber: „Welten“ bei Auflösung und Schärfe)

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

Freigegeben; Knöpfe jetzt mit „BREMSE“ und „GAS“. Kein Vergleich mit den neuen Bildern möglich.

| Rang | Was | Prüfung | Paket |
|---|---|---|---|
| 1 | Knöpfe leiser | verdecken keine Gegner; Ruhe-Deckkraft so, dass die Straße durchscheint | Fahren |
| 2 | Rennmomente (Überholen, Drift-Punkte, Zieleinlauf) | Bild je Ereignis | Menüs |

## 5. Menüs und Garage

Freigegeben (PR #34). Kein Vergleich mit den neuen Bildern möglich.

| Rang | Was | Prüfung | Paket |
|---|---|---|---|
| 1 | Axon-Heck nicht unter der Werte-Tafel bei 1280 | Bildschirmfoto | Menüs |
| 2 | Gelb als Lack statt Chromgold | Bildschirmfoto | Menüs, Fahren |
| 3 | Gestrichelte Kanten am Auto | 100-%-Ausschnitt | Fahren, Autos |

## Zurückgestellt, bis das Schaubild überzeugt

Hafen (Skyline, Schiff, Brücke, Neon-Spiegelung), Wüste, übriger Alpenpass, Compatibility-Renderer.
