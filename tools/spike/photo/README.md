# Foto-Versuch: wie nah kommt die Engine an ein Foto?

Eigenständige Testszene, nicht im Spielablauf und nicht im Export (`tools/*` ist ausgeschlossen). Waldstraße aus dem HDRI „Tief Etz“, gescannter Asphalt, Axon One in Verfolgerperspektive, 2400×1080.

```sh
tools/spike/photo/fetch.sh                       # lädt HDRI und Asphalt (CC0) nach cache/
cd tools/spike/photo
python3 blender_target.py bake                   # Lichtkarte des Bodens (ground_light.png)
python3 blender_target.py target                 # Zielbild in Blender Cycles (cache/cycles.png)
cd ../../..
godot --path . --rendering-method forward_plus --resolution 2400x1080 \
  --script res://tools/spike/photo/photo.gd -- max
godot --path . --rendering-method forward_plus --resolution 2400x1080 \
  --script res://tools/spike/photo/photo.gd -- phone
```

Ergebnisse: `docs/previews/photo/` (`cycles.jpg`, `godot_max.jpg`, `godot_phone.jpg`).

## Rezept

1. **Ein Foto trägt das Bild.** Ein HDRI, das auf einer Straße aufgenommen wurde, ist Himmel, Ferne, Licht und Spiegelung zugleich. Keine modellierten Bäume, keine Skybox-Tricks.
2. **Bodenprojektion.** Die untere Hälfte des Panoramas wird aus Sicht der Spielkamera flach auf den Boden gelegt (`sky.gdshader`). So stehen Auto und Straße auf derselben Ebene.
3. **Die fotografierte Straße wird zur Fläche.** Farbe aus dem Foto, geteilt durch die Beleuchtungsstärke des HDRI (`irradiance_over_pi`); dadurch passt sie ohne Nacharbeit zum Hintergrund. Körnung, Relief und Glanz kommen aus einem 4k-Scan (nur auf Asphalt, nicht auf Grün), weich ausgeblendet ab 6 m (`road.gdshader`).
4. **Gebackener Kontaktschatten.** Eine Draufsicht in Cycles, mit und ohne Auto, ergibt die Lichtkarte des Bodens. Das ist der größte einzelne Gewinn: das Auto steht, statt zu schweben.
5. **Keine zusätzliche Sonne.** Das HDRI beleuchtet allein. Eine nachgesetzte Richtungslampe spiegelt sich im Klarlack als weißer Fleck, den `light_specular` nicht abstellt.
6. **AgX** mit gleicher Belichtung in Blender und Godot; in Godot zusätzlich Kontrast 1,45.

Desktop-Maximum: MSAA 4× und TAA, 8k-Panorama, Spiegelungs-Cubemap 1024, SSAO, SSIL, SSR.
Handy-Stand (wie die Stufe „Mittel“ im Spiel): Forward+, MSAA 2×, 4k-Panorama, Cubemap 256, kein SSAO/SSIL/SSR. Der Mobile-Renderer selbst bleibt in Godot 4.7.2 beim Laden der Automodelle hängen (godot#123060), auch hier reproduziert.

## Grenzen dieses Versuchs

- Die Kamera darf sich nur wenige Meter vom Aufnahmepunkt entfernen. Danach zerfällt die Bodenprojektion: stehende Pflanzen und Leitplanken werden flach verschmiert (am Rand schon sichtbar). Für eine fahrbare Strecke taugt das HDRI als Himmel, Licht und Ferne; die nahen Ränder müssen echte Geometrie sein.
- Ein Standbild: keine Bewegungsunschärfe, keine drehenden Räder, kein Flimmern geprüft.
- Gerendert mit Software-Vulkan (llvmpipe). Bildrate und Speicherbedarf auf einem Handy sind nicht gemessen; das 4k-Panorama allein belegt rund 32 MB Grafikspeicher.
