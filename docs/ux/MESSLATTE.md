# Messlatte Grafik und Bedienung

Stand: 24.12.2026. Gilt für jedes UI- und Blender-Asset. Gepflegt von der UX-Session.

## Oberstes Muss: der Foto-Test (P0)

Der Auftraggeber hat die bisherige Grafik am 24.12.2026 als „Roblox“ abgelehnt und verlangt maximalen Fotorealismus. **Jedes Bild mit 3D-Inhalt wird zuerst so geprüft, und wer durchfällt, bekommt ohne Ausnahme `UX-Freigabe: NEIN`**, egal wie viele andere Kriterien erfüllt sind.

Prüfung: Das Bild liegt in voller Größe neben Referenzbildern (Foto, NFS, Real Racing 3, für Autos das CarConcept). Auf den ersten Blick darf **nichts** nach Low-Poly, Spielzeug oder Plastik aussehen.

Jeder dieser Punkte lässt durchfallen:

- sichtbare Ecken in Umrissen oder Facetten auf Rundungen (Räder, Felsen, Berge, Bäume, Karosserie)
- große einfarbige Flächen ohne Texturvariation, Schmutz oder Fugen
- überall gleicher Glanz; Material (Lack, Metall, Gummi, Beton, Stein, Laub) ist nicht am Licht erkennbar
- fehlende Kontaktschatten und Umgebungsverdeckung, Objekte wirken aufgesetzt oder schweben
- Kegelbäume, Klumpenfelsen, Würfelmenschen, Kastengebäude ohne Tiefe
- Pixelschrift, leere Schilder, kachelndes Rauschen als Asphalt oder Boden
- glatter Verlauf oder Punkte als Himmel statt Foto-HDRI

**Mindestniveau für Autos:** der [Screenshot des Khronos CarConcept](https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/CarConcept/screenshot/screenshot_Large.jpg). Darauf gesehen (B): durchgehend glatte Flächen, sichtbare Metallic-Flocken unter Klarlack, Umgebung spiegelt in Lack und Dach, vollständiger Innenraum (Sitze mit Nähten bzw. Rippen, Lenkrad) hinter durchsichtigem Glas, Scheibenwischer, Spiegel, Reifenprofil als Geometrie, feine LED-Leuchtenlinien.

**Erlaubte Quellen** (`CLAUDE.md`): Modelle, Texturen, HDRIs und Töne unter CC0 oder CC-BY, mit Quelle, Autor und Lizenz in `docs/ASSET_QUELLEN.md`; CC-BY auch in den Credits.

## 0. Woher die Angaben stammen

| Kürzel | Bedeutung |
|---|---|
| **B** | auf Bildern selbst gesehen |
| **T** | aus Textquellen (Testberichte, Richtlinien, Suchtreffer) |
| **E** | eigene Festlegung aus Fachwissen; Zahlen sind Zielwerte, keine Messungen an den Vorbildern |

**Gesehen (B)** am 24.12.2026: Werbebilder aus dem Play Store von NFS No Limits (6, alle aus dem Rennen), Asphalt Legends (6: 1 Garage, 5 Rennen) und zusätzlich CarX Street (9: Menü, Tuning, Rennen mit Touch-Knöpfen, Renderbilder). Werbebilder sind geschönt: Bildausschnitte und Effekte können besser sein als im Spiel, Bedienknöpfe fehlen oft.

**Real Racing 3 (B):** fünf große Werbe- bzw. Fotomodus-Bilder, vom Auftraggeber am 24.12.2026 geschickt (Befunde unten). **Nicht gesehen:** NFS Heat und Unbound (nur Text). Die Screenshots liegen nur lokal und nicht im Repo.

Stufen: **M** = Muss (sonst keine Freigabe), **S** = Soll (Abweichung braucht Begründung), **K** = Kann.

## 1. Was die Vorbilder ausmacht (T)

- Real Racing 3: gelobt werden Spiegelungen im Lack, Umgebung und andere Autos im Lack, detaillierte Innenräume; sieben Steuerungsarten, jede mit abschaltbaren Lenk-, Brems- und Traktionshilfen; Stoßstangen-, Hauben-, Cockpit- und Verfolgerkamera. Kritik: schwache Fernkulisse, Treppchen an Banden.
- NFS No Limits: Spiegelungen, nasser Asphalt, Funken, gute Automodelle, flüssiges Tempogefühl, große Anpassungstiefe in der Garage, fehlerverzeihendes Driften, das Nitro lädt.
- NFS Heat: Nachtlicht, Volumenlicht, nasse Straßen; die Tagesszenen wurden schwächer bewertet.
- NFS Unbound: indirektes Licht, Scheinwerfer werfen Schatten, hochwertige Bewegungsunschärfe; HUD bewusst schlicht, bis etwas passiert (Boost, Schaden), Tacho wechselt die Farbe bei vollem Boost.
- Asphalt Legends: Nitro mit Stufen (zweites Tippen im richtigen Moment, Doppeltipp für Schockwelle), TouchDrive als Einsteigersteuerung, wenige große Knöpfe, Spiegelungen auf der Straße.

### Real Racing 3 (B)

Fünf Bilder mit Logo, ohne HUD, komponiert: Das laufende Rennen sieht vermutlich schlichter aus.

- **Der Himmel macht die Stimmung:** große, strukturierte Wolken, tiefe Sonne (Morgen, Abend, Dämmerung), teils Linsenreflexe.
- **Ein Farbklang je Bild:** alles ist auf dieselbe Stimmung abgestimmt; Grün ist dunkel und gedeckt, nichts wirkt bunt.
- **Baumwände** beiderseits mit unregelmäßiger, durchbrochener Silhouette, dahinter keine kahlen Flächen.
- **Rand:** hohe Leitplanken, Fangzaun mit Pfosten, schmaler dunkler Grasstreifen.
- **Lack** spiegelt Himmel und Umgebung über das ganze Auto; Leuchtkanten und Kontaktschatten.
- **Fahrbahn:** feines Korn, Gummispuren, ausgeblichene Linien.
- **Sparsam bei Geometrie:** Gebäude sind einfach, Zuschauermengen sind auf keinem der Bilder zu sehen.

### Real Racing 3: Rennbild und Menüs (B)

Acht Bilder vom Auftraggeber (ein Rennbild, sieben Menüs; teils ältere Spielversionen). Marken und Logos darin übernehmen wir nicht.

- **Rennbild:** Die Szenerie ist schlichter als auf den Werbebildern (kahle Hügel, einfache Bauten) und damit ein erreichbarer Maßstab. Stark sind Lack, grauer Asphalt mit dunkler Ideallinie, Brücke mit großen Bannern, Kamera dicht am Auto (ca. 27 % Breite).
- **HUD:** keine Kästen; Runde und Zeit unten links neben der Streckenlinie, Platz und Tempo unten rechts, Name mit Flagge über Gegnern, keine sichtbaren Bedienknöpfe.
- **Menüs sind Bilderkarten:** jede Serie, jedes Rennen und jedes Tuningteil zeigt ein großes Bild (Auto in Fahrt, Detailfoto des Teils), nicht nur Text.
- **Fortschritt sichtbar:** Prozentband, „12/12 Autos“, Stufenleiste mit Medaillen, Belohnung als Karte.
- **Aufbau:** feste Kopfleiste mit Zurück bzw. Start und Guthaben, unscharfe 3D-Szene als Hintergrund, eine klare Hauptaktion.

### Auf den Bildern gesehen (B)

- **Kamera:** Verfolger tief hinter dem Auto; das eigene Auto steht in der unteren Bildhälfte und nimmt grob 30–45 % der Breite ein. Der Horizont liegt bei etwa 35–45 % von oben.
- **Tempo:** Fahrbahn und Ränder sind radial verwischt, das eigene Auto bleibt scharf. Gelbe und weiße Mittellinien führen den Blick.
- **Autos:** glänzender Lack mit hellen Lichtkanten auf jeder Oberseite, leuchtende Rücklichter mit Innenstruktur, tiefe Lufteinlässe, Spoiler und Diffusor, dunkle Scheiben mit Spiegelung, Kontaktschatten.
- **Effekte:** blaue Nitroflammen bzw. gelbrote Auspufffeuer, Reifenrauch in Wolken, Staub, Funken, Spiegelungen auf nasser Nachtstraße, Unterbodenlicht.
- **Kulisse:** jede Szene hat ein Wahrzeichen (Mammutbäume, Felsschlucht, Sphinx und Pyramide, Zeppelin, verschneites Gebäude mit Christbaum), dazu Kurvenpfeile, Fahnen und Zäune am Rand. Kräftige Farben, Himmel mit Wolken und Sonne.
- **HUD No Limits:** Fortschritt in Prozent oben links, Platz und Zeit oben rechts, Nitro als breiter Bogen oben Mitte, darunter kurz „DRIFT +125“, Drehzahlmesser mit großer Tempozahl unten rechts, Platzschild über den Gegnern; halbdurchsichtige dunkle Kästen unter den Zahlen.
- **HUD Asphalt:** Pause, Platz und Strecke in % oben links, darunter Streckenlinie, Nitro oben Mitte, Tempo und Zeit oben rechts. Sonst nichts.
- **HUD CarX:** runde Minikarte oben links, Tacho oben rechts, große halbdurchsichtige Knöpfe in beiden unteren Ecken, Entfernung zum Checkpoint im Bild.
- **Menüs CarX:** dunkle Flächen, eine Akzentfarbe, Kopfzeile mit Zurück, Erfahrung und Währungen; Gesperrtes ausgegraut; Tuning mit Werten als Balken rechts und Preiskarten unten.
- **Garage Asphalt:** Autos in einer Halle mit Lichtbändern, Spiegelung im Lack und Kontaktschatten, niedrige Kamera.

## 2. Technischer Rahmen (Godot 4.7)

Laut `KONZEPT.md` läuft auf starken Geräten Forward+, sonst `mobile` als Rückfall (noch zu prüfen). **Beide Wege müssen den Foto-Test bestehen.** Die folgenden Grenzen gelten für `mobile`:

Laut Suchtreffern aus der Godot-Doku (T): **kein SSR, kein SSAO, kein SDFGI/VoxelGI**; Glow und LightmapGI gehen; höchstens 8 Reflection Probes und 8 Decals je Mesh. Aus Fachwissen, hier nicht nachgeprüft (E): Klarlack im StandardMaterial3D geht, Bewegungsunschärfe gibt es nicht fertig.

Folgerung: Umgebungsverdeckung wird in Blender gebacken, Lack-Spiegelungen kommen aus Reflection Probes bzw. Cubemaps, nasse Straße aus Rauheitsmaske plus Probes oder gespiegelten Lichtkarten, Tempo-Unschärfe aus eigenem Shader. **Wird ein Effekt nur in Blender gezeigt, zählt er nicht:** Die Freigabe gilt für das Bild in Godot.

## 3. Auto-Modelle

| Nr. | Stufe | Kriterium |
|---|---|---|
| A1 | M | Silhouette: Die 6 Autos sind als schwarze Umrisse in der Seitenansicht sicher unterscheidbar (Radstand, Dachlinie, Überhänge, Heck). |
| A2 | M | Proportionen glaubwürdig: Räder füllen die Radhäuser (Spalt höchstens ca. 15 % des Reifenradius), Räder bündig mit der Karosserie, kein Schweben, kein Durchdringen. |
| A3 | M | Flächen sauber: keine sichtbaren Facetten an Rundungen in 1080p, keine Schattierungsfehler, Lichtkanten laufen ununterbrochen über die Seite. |
| A4 | M | Kanten mit Fase; keine messerscharfen Würfelkanten. |
| A5 | M | Erkennbare Bauteile: Front- und Heckleuchten mit Innenleben (nicht nur Farbfläche), Scheiben mit Rahmen, Außenspiegel, Fugen für Türen und Hauben, Kühlergrill bzw. Lufteinlässe mit Tiefe, Diffusor/Auspuff (E-Auto: ohne Auspuff), Kennzeichenfläche ohne echtes Kennzeichen. |
| A6 | M | Innenraum angedeutet: Sitze, Lenkrad, Armaturenbrett hinter halbtransparentem Glas. |
| A7 | M | Unterboden und Radhäuser geschlossen und dunkel; kein Durchblick durch das Auto. |
| A8 | M | Keine Anlehnung an ein bestimmtes echtes Modell (auch keine typischen Markenzeichen wie Grillform oder Leuchtensignatur), keine Logos. |
| A9 | M | Heckansicht besonders sorgfältig: Sie ist im Rennen dauernd zu sehen. |
| A10 | S | Gebackene Umgebungsverdeckung in Fugen, Radhäusern, unter Spoiler und Spiegeln. |
| A11 | S | Detailverteilung nach Sichtbarkeit; Dreiecke im Budget (≤ 250.000, ≤ 25 MB), LODs ohne sichtbares Zusammenfallen in 20 m. |

## 4. Lack

| Nr. | Stufe | Kriterium |
|---|---|---|
| L1 | M | Zwei Schichten sichtbar: farbige, leicht metallische Basis und scharfer Klarlack-Glanz. |
| L2 | M | Umgebung spiegelt sich: Horizontlinie bzw. Lichtbänder wandern beim Drehen über die Flächen. Ein gleichmäßig matter Farbkörper fällt durch. |
| L3 | M | Alle Lackfarben funktionieren, auch Schwarz (Form bleibt lesbar) und Weiß (nicht ausgebrannt). |
| L4 | S | Metallic-Flocken nur aus der Nähe sichtbar, kein Flimmern in Fahrt. |
| L5 | S | Fresnel: flache Blickwinkel spiegeln stärker. |

## 5. Felgen und Reifen

| Nr. | Stufe | Kriterium |
|---|---|---|
| F1 | M | Felge mit echter Tiefe (Speichen, Felgenbett, Nabe), keine aufgemalte Scheibe. |
| F2 | M | Je Auto ein eigenes Design. |
| F3 | M | Reifen matt und dunkel, deutlich von Felge und Radhaus getrennt, gerundete Schulter. |
| F4 | S | Bremsscheibe und farbiger Sattel hinter den Speichen (Sattel dreht nicht mit, wenn es der Knotenvertrag zulässt). |
| F5 | S | Reifenprofil bzw. Flankendetail als Normalmap. |
| F6 | S | Kein sichtbares Rückwärtsdrehen bei hohem Tempo (weiche Ersatztextur). |

## 6. Licht und Bildstil

| Nr. | Stufe | Kriterium |
|---|---|---|
| Li1 | M | Jedes Auto hat einen Kontaktschatten; nichts wirkt aufgeklebt. |
| Li2 | M | Filmisches Tonemapping; keine großflächig ausgebrannten oder abgesoffenen Bereiche. |
| Li3 | M | Klare Stimmung je Strecke: Nacht (dunkel mit farbigen Lichtinseln), Tag (tiefe Luft, klare Schatten), Sonnenuntergang (warm, lange Schatten). |
| Li4 | M | Fahrbahn und Kurvenverlauf sind in jeder Stimmung sofort erkennbar, auch bei halber Displayhelligkeit. |
| Li5 | M | Leuchtquellen leuchten: Rücklichter (heller beim Bremsen), Scheinwerfer, Laternen, Neon mit Glow, ohne alles zu verschleiern. |
| Li6 | S | Statisches Licht und Verdeckung gebacken; Farbkorrektur je Strecke. |
| Li7 | S | Nachts und bei Sonnenuntergang: Dunst bzw. Lichtkegel als günstige Geometrie. |

## 7. Strecken und Kulisse

| Nr. | Stufe | Kriterium |
|---|---|---|
| S1 | M | Asphalt mit PBR-Textur und Variation (Flicken, Gummispur, Markierungen); keine erkennbare Kachelung auf 100 m. |
| S2 | M | Fahrbahnrand klar: Randstreifen, Randsteine in Kurven, Banden. |
| S3 | M | Kurven sind rechtzeitig angekündigt (Schilder, Pfeile, Lichter), mindestens ca. 2 s vorher sichtbar. |
| S4 | M | Drei Tiefenebenen: nah (Pfosten, Leitplanken), mittel (Gebäude, Felsen, Bäume), fern (Silhouette und Himmel). Kein leerer Horizont, kein sichtbares Weltende, keine schwebenden Objekte. |
| S5 | M | Je Strecke mindestens 3 Landmarken, an denen man den Abschnitt erkennt (z. B. Kräne, Brücke, Tunnel, Felstor). |
| S6 | M | Kein Aufploppen in Sichtweite; LOD-Wechsel unauffällig. |
| S7 | M | Kein Z-Fighting, keine Lücken in Fahrbahn oder Banden. |
| S8 | S | Wiederholung bricht: Instanzen in Größe, Drehung, Abstand variiert. |
| S9 | S | Hafen: nasse Stellen mit Lichtspiegelungen. Alpen: Höhenwirkung, Schnee in der Ferne. Wüste: Hitzedunst, Staub. |

Budget: ≤ 1 Mio. Dreiecke, sichtbar ca. 300.000, ≤ 60 MB.

## 8. Effekte und Tempogefühl

| Nr. | Stufe | Kriterium |
|---|---|---|
| T1 | M | Standbild-Probe: Ein Bildschirmfoto bei 250 km/h ist klar von einem bei 50 km/h zu unterscheiden, ohne den Tacho zu lesen. |
| T2 | M | Blickwinkel weitet sich mit Tempo und Nitro (Richtwert 65° → 80°, weich). |
| T3 | M | Nahe Objekte am Rand in dichter Folge (Pfosten, Laternen, Markierungen), Abstand ≤ 25 m auf Geraden. |
| T4 | M | Nitro ist unverkennbar: Flammen/Strahl, Blickwinkelstoß, Randeffekt, Ton. |
| T5 | M | Reifenrauch und Reifenspuren beim Driften, Funken bei Bandenkontakt. |
| T6 | S | Unschärfe nur an den Bildrändern; Auto, Fahrbahnmitte und HUD bleiben scharf. |
| T7 | S | Leichtes Kamerawackeln, abschaltbar. Gischt auf nasser Fahrbahn. |
| T8 | M | Grafik hat Vorrang: Mittelklasse mindestens 30 fps, Topgeräte 60 fps; teure Effekte sind in den Stufen Niedrig bis Ultra geregelt. |
| T9 | M | Rauch und Gischt verdecken nie mehr als kurz die Sicht auf die Kurve. |
| T10 | M | Verfolgerkamera (B): eigenes Auto 28–40 % der Bildbreite in Geradeausfahrt, unteres Bilddrittel bis -hälfte, Fahrbahn mindestens 2 s voraus sichtbar. |

Zur Wirkung von Bewegungsunschärfe sind die Studien uneinig (T), daher nur S und abschaltbar.

## 9. HUD

Maße in logischen Pixeln der Grundauflösung **1280 × 720** (`project.godot`); auf üblichen Handys im Querformat gilt grob 2 px ≈ 1 dp (E).

| Nr. | Stufe | Kriterium |
|---|---|---|
| H1 | M | Inhalt: Platz, Runde bzw. Fortschritt, Zeit, Tempo, Nitro-Balken, Minikarte, Pause. Anordnung wie bei den Vorbildern (B): Pause, Platz und Fortschritt oben links, Zeit und Tempo oben rechts, Nitro als breiter Balken oben Mitte (≥ 25 % der Breite). Je Modus ergänzt: Geist-Abstand, Ausscheide-Countdown, Drift-Punkte. |
| H2 | M | Mittleres Drittel und Fahrbahn bleiben frei (Ausnahme: kurze Meldungen oben). |
| H3 | M | Informationen oben, Bedienung in den unteren Ecken; nichts Wichtiges liegt unter den Daumen. Ein Tacho unten rechts nur, wenn dort kein Knopf liegt. |
| H4 | M | Tempozahl ≥ 64 px, Platz/Runde ≥ 40 px, übrige Texte ≥ 24 px. Ziffern mit fester Breite. |
| H5 | M | Lesbar über hellem und dunklem Hintergrund (Kontur, Schatten oder dunkle Unterlage). |
| H6 | M | Nitro „bereit“ ist ohne Hinsehen erkennbar (Farbe **und** Form oder Pulsieren). |
| H7 | S | Ein einheitlicher Stil (Schrift, Winkel, Akzentfarbe); in Ruhe zurückhaltend, bei Ereignissen auffällig. |
| H8 | S | Platzschild über Gegnern in Sichtweite; Ereignisse („DRIFT +125“) kurz unter dem Nitro-Balken (B). |

## 10. Touch-Steuerung

| Nr. | Stufe | Kriterium |
|---|---|---|
| C1 | M | Mindestziel 96 × 96 px (≈ 48 dp) für alles; Fahrknöpfe (Gas, Bremse, Lenken, Nitro) ≥ 160 × 160 px; Abstand ≥ 16 px. |
| C2 | M | Sichtbarer Druckzustand für jeden Knopf; die Trefferfläche darf größer sein als die Grafik. |
| C3 | M | Lenken links, Gas/Bremse/Nitro rechts; Mehrfingerbedienung gleichzeitig; Daumen darf von Knopf zu Knopf gleiten. |
| C4 | M | Zwei Schemata (Knöpfe, Neigen), Auto-Gas, Lenkhilfe in Stufen; Neigen mit Empfindlichkeit und Nullstellung. |
| C5 | S | Knöpfe in Größe und Deckkraft einstellbar, Seiten spiegelbar. |
| C6 | S | Vibration bei Aufprall und Nitro, abschaltbar. |

Die Werte 44 pt bzw. 48 dp und „häufige Knöpfe nahe am Daumen, Menüs oben“ stammen aus Apple- und Android-Richtlinien (T).

## 11. Menüs und Garage

| Nr. | Stufe | Kriterium |
|---|---|---|
| U1 | M | Vom Start zum Rennen in höchstens 3 Tipps; Hauptaktion ist der größte, farbigste Knopf, unten rechts. |
| U2 | M | Zurück-Knopf immer an derselben Stelle; Android-Zurücktaste funktioniert. |
| U3 | M | Das 3D-Auto ist der Held: Menü und Garage zeigen es groß in einer beleuchteten Szene (Boden mit Spiegelung oder Kontaktschatten), nicht vor einer Farbfläche. |
| U4 | M | Garage: Auto drehen per Wischen, Werte als Balken mit Vorher/Nachher beim Upgrade, Preis und Kontostand sichtbar, Farbwahl wirkt sofort. |
| U5 | M | Gesperrtes ist als solches erkennbar und sagt, was fehlt. Kein Kauf ohne ausreichend Geld, keine Sackgasse. |
| U6 | M | Einheitliches Gestaltungssystem (Schriften, Farben, Abstände im 8-px-Raster); kein Godot-Standard-Theme irgendwo. |
| U7 | M | Texte deutsch, nichts abgeschnitten, auch nicht bei 4:3 und 21:9. |
| U8 | S | Kurze Übergänge (150–300 ms), Knöpfe reagieren sofort; Ergebnisbildschirm zählt die Belohnung hoch und ist überspringbar. |
| U9 | S | Streckenwahl mit Bild und Streckenverlauf. |

| U10 | M | Serien, Rennen, Strecken, Autos und Tuningteile werden als Bildkarten mit eigenen Renderbildern gezeigt (Auto in Szene bzw. Detail des Teils), nicht als reine Textkacheln. |
| U11 | M | Fortschritt auf jeder Karte sichtbar (Prozent oder Medaillen, Anzahl Autos). |

## 12. Kleine Displays, Safe Areas, Barrierefreiheit

| Nr. | Stufe | Kriterium |
|---|---|---|
| D1 | M | Geprüft in 1280×720, 2340×1080 (19,5:9), 2400×1080 (20:9) und 2048×1536 (4:3). |
| D2 | M | Alle Bedienelemente und Texte liegen in `DisplayServer.get_display_safe_area()` (Notch, Dynamic Island, runde Ecken, Home-Balken); zusätzlich ≥ 24 px Rand. Hintergründe laufen bis zum Rand. |
| D3 | M | Verkleinert auf 640 px Breite bleibt jeder Text und jedes Symbol des HUD erkennbar. |
| D4 | M | Kontrast: Text ≥ 4,5:1, große Schrift und Bedienelemente ≥ 3:1. |
| D5 | M | Nichts nur über Farbe (Gegner auf der Karte, Nitro, gesperrt/frei, bessere/schlechtere Werte). |
| D6 | M | Abschaltbar: Kamerawackeln, Bewegungsunschärfe, Vibration. Keine Blitze über 3 pro Sekunde. |
| D7 | S | Ton getrennt regelbar (Motor, Effekte, Musik); HUD-Größe wählbar. |

## 13. Was eine Lieferung mitbringen muss

Bilder unter `docs/previews/<bereich>/` (PNG oder JPG, je ≤ 300 KB, möglichst 1920 × 1080), dazu die Einträge in `docs/ASSET_QUELLEN.md` für fremde Assets.

- **Autos:** je Auto ein Kontaktbogen ≥ 1920 px breit mit ¾ vorn, ¾ hinten, Seite, hinten, Felge nah; neutrales Studiolicht mit Umgebung zum Spiegeln. Dazu ein Umrissvergleich aller 6 in gleichem Maßstab. Für die Endfreigabe ein Bild **in Godot** mit dem Spiel-Lack.
- **Strecken:** je Strecke mindestens 4 Bilder aus Fahrerhöhe (ca. 2 m, Verfolgerblick) an verschiedenen Stellen, eine Draufsicht; Endfreigabe mit Bildern aus Godot.
- **UI:** echte Bildschirmfotos aus Godot in 1280×720 und 2340×1080, jeder Bildschirm und Zustand (gedrückt, gesperrt, leer).
- **Effekte, Kamera:** Bildfolgen bei 50 und 250 km/h, Nitro, Drift, Aufprall.

## 14. Urteil

- Zuerst der Foto-Test (P0). Durchgefallen heißt NEIN.
- **UX-Freigabe: JA**, wenn P0 bestanden ist, alle anwendbaren M erfüllt sind und fehlende S begründet oder unwesentlich sind.
- **UX-Freigabe: NEIN** mit Punkten nach Wichtigkeit, jeweils mit Kriteriennummer.
- Freigaben auf Blender-Rendern sind **vorläufig** („Modell“); endgültig erst mit Godot-Bildern.
- Nach 4 Runden ohne Freigabe geht es an die Koordination.
- Was Standbilder nicht zeigen (Bildrate, Hitze, Fahrgefühl, Touch-Gefühl), bleibt ausdrücklich ungeprüft.

## Quellen

- https://play.google.com/store/apps/details?id=com.ea.game.nfs14_row (Bilder)
- https://play.google.com/store/apps/details?id=com.gameloft.android.ANMP.GloftA9HM (Bilder)
- https://play.google.com/store/apps/details?id=com.carxtech.sr (Bilder)
- https://www.148apps.com/real-racing/real-racing-3-review/
- https://www.pocketgamer.com/real-racing-3/review/
- https://www.androidpolice.com/2013/03/06/real-racing-3-review-there-is-a-good-game-in-here-somewhere/
- https://www.androidauthority.com/need-for-speed-no-limits-review-648221/
- https://www.dsogaming.com/pc-performance-analyses/need-for-speed-heat-pc-performance-analysis/
- https://www.resetera.com/threads/digital-foundry-need-for-speed-unbound-the-df-tech-review-ps5-vs-xbox-series-x-s-criterion-is-back.660826/ (Nutzer-Mitschrift)
- https://saileshvaghela.com/nfsunbound
- https://mobilematters.gg/asphalt-9/asphalt-legends-unite-guide-to-nitro
- https://developer.apple.com/design/human-interface-guidelines/game-controls.md
- https://support.google.com/accessibility/android/answer/7101858
- https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/102 (nur Suchtreffer)
- https://docs.godotengine.org/en/4.7/tutorials/rendering/renderers.html (nur Suchtreffer)
