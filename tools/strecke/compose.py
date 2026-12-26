"""Final JPEGs: driver view, and the Mapillary photo next to the engine picture seen through the same lens."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

LGL = "© LGL, www.lgl-bw.de"
ASSETS = "Texturen/Himmel: Poly Haven (CC0)"


def font(size, bold=False):
    for name in ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def banner(images, titles, footer):
    w = sum(i.width for i in images) + 8 * (len(images) - 1)
    h = images[0].height
    out = Image.new("RGB", (w, h + 80), (18, 19, 22))
    d = ImageDraw.Draw(out)
    x = 0
    for im, title in zip(images, titles):
        out.paste(im, (x, 44))
        d.text((x + 10, 9), title, font=font(21, True), fill=(255, 255, 255))
        x += im.width + 8
    d.text((10, h + 52), footer, font=font(15), fill=(210, 210, 210))
    return out


def lens(render, cam, photo, width=900):
    """Resample the wide pinhole render into the photo's distorted image."""
    height = int(width * cam.h / cam.w)
    u, v = np.meshgrid((np.arange(width) + 0.5) / width - 0.5, ((np.arange(height) + 0.5) - height / 2) / width)
    xd, yd = u / cam.f, v / cam.f
    x, y = xd.copy(), yd.copy()
    for _ in range(12):
        r2 = np.minimum(x * x + y * y, 4.0)
        k = 1 + r2 * (cam.k1 + cam.k2 * r2)
        x, y = 0.5 * x + 0.5 * xd / k, 0.5 * y + 0.5 * yd / k
    half = photo["half"]
    H, W = render.shape[:2]
    f = W / 2 / half
    ix = np.clip(x * f + W / 2, 0, W - 1.001); iy = np.clip(y * f + H / 2, 0, H - 1.001)
    i, j = ix.astype(int), iy.astype(int)
    a, b = (ix - i)[..., None], (iy - j)[..., None]
    r = render.astype(float)
    res = r[j, i] * (1-a) * (1-b) + r[j, i+1] * a * (1-b) + r[j+1, i] * (1-a) * b + r[j+1, i+1] * a * b
    return Image.fromarray(res.astype(np.uint8))


def run(out, photo_path, cam, photo, creator):
    drv = Image.open(out + "/driver_raw.png").convert("RGB").resize((1800, 900), Image.LANCZOS)
    banner([drv], ["Fahrersicht in der Spiel-Engine – alles aus freien Daten erzeugt"],
           LGL + "  ·  " + ASSETS + "  ·  Fahrzeug: Spiel-Asset (Basis „Car Concept“, CC BY 4.0)").save(out + "/fahrt.jpg", quality=90)
    if photo_path:
        real = Image.open(photo_path).convert("RGB").resize((900, int(900 * cam.h / cam.w)), Image.LANCZOS)
        engine = lens(np.asarray(Image.open(out + "/photo_raw.png").convert("RGB")), cam, photo)
        crop = (0, int(real.height * 0.08), 900, int(real.height * 0.87))  # windscreen and bonnet of the camera car
        banner([real.crop(crop), engine.crop(crop)], ["Echtes Foto", "Aus Daten erzeugt, gleicher Standort und gleiche Linse"],
               "Foto: %s / Mapillary, CC BY-SA 4.0  ·  %s  ·  %s" % (creator, LGL, ASSETS)).save(out + "/vergleich.jpg", quality=90)
