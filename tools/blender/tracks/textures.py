"""All textures are generated here; nothing is downloaded."""
import numpy as np


def noise(h, w, cells, seed, octaves=4):
    """Tileable value noise in 0..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        c = cells * 2 ** o
        g = rng.random((c, c))
        y = np.arange(h) / h * c
        x = np.arange(w) / w * c
        yi, xi = y.astype(int), x.astype(int)
        fy, fx = y - yi, x - xi
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a = g[yi % c][:, xi % c]
        b = g[yi % c][:, (xi + 1) % c]
        cc = g[(yi + 1) % c][:, xi % c]
        d = g[(yi + 1) % c][:, (xi + 1) % c]
        top = a + (b - a) * fx
        bot = cc + (d - cc) * fx
        out += amp * (top + (bot - top) * fy[:, None])
        total += amp
        amp *= 0.55
    return out / total


def rgb(hexcol):
    h = hexcol.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0


def normals(height, strength):
    """Tangent space normal map (OpenGL / glTF convention) from a tileable height field."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.stack([-dx, dy, np.ones_like(height)], axis=2)
    n /= np.linalg.norm(n, axis=2)[..., None]
    return n * 0.5 + 0.5


def road(base, edge="#e8e6df", centre="#e8e6df", width_m=14.0, seed=1, wet=False):
    """One tile covers the road width and 28 m of length. Returns (albedo, metal-rough, normal)."""
    w, h = 1024, 2048
    grain = noise(h, w, 256, seed, 3) - 0.5
    patch = noise(h, w, 4, seed + 1) - 0.5
    img = rgb(base) * (1 + grain[..., None] * 0.55 + patch[..., None] * 0.25)
    u = (np.arange(w) + 0.5) / w * width_m
    v = (np.arange(h) + 0.5) / h * 28.0
    # darker rubbered-in driving lanes
    lanes = sum(np.exp(-((u - c) / 0.45) ** 2) for c in (width_m * 0.22, width_m * 0.36,
                                                         width_m * 0.64, width_m * 0.78))
    img *= (1 - 0.16 * lanes)[None, :, None]
    wear = 0.80 + 0.2 * noise(h, w, 64, seed + 2, 2)

    def paint(mask, colour):
        a = (mask * wear)[..., None]
        img[:] = img * (1 - a) + rgb(colour) * a

    edges = ((np.abs(u - 0.45) < 0.11) | (np.abs(u - (width_m - 0.45)) < 0.11))
    paint(np.broadcast_to(edges[None, :], (h, w)).astype(float), edge)
    dash = (np.abs(u - width_m / 2) < 0.09)[None, :] & ((v % 9.333) < 4.0)[:, None]
    paint(dash.astype(float), centre)
    rough = 0.82 + grain * 0.2
    # aggregate stones, a few repair seams and hairline cracks
    stones = noise(h, w, 256, seed + 7, 2)
    crack = np.clip(1 - np.abs(noise(h, w, 6, seed + 8, 5) - 0.5) * 140, 0, 1) * (noise(h, w, 3, seed + 9) > 0.68)
    img *= (1 - 0.18 * crack)[..., None]
    relief = stones - 0.3 * crack
    puddle = np.zeros((h, w))
    if wet:
        pool = noise(h, w, 5, seed + 3)
        puddle = np.clip((pool - 0.48) * 7, 0, 1)
        rough = 0.38 + grain * 0.12 - puddle * 0.24
        img *= (1 - 0.35 * puddle)[..., None]
    mr = np.zeros((h, w, 3))
    mr[..., 1] = np.clip(rough, 0.03, 1)
    return np.clip(img, 0, 1), mr, normals(relief * (1 - puddle), 0.8)


def curb(a="#c81e24", b="#f0eee8", seed=5):
    h, w = 128, 32
    img = np.where((np.arange(h) < h // 2)[:, None, None], rgb(a), rgb(b))
    img = np.broadcast_to(img, (h, w, 3)).copy()
    img *= (0.82 + 0.3 * noise(h, w, 16, seed, 2))[..., None]
    return np.clip(img, 0, 1)


def detail(seed=7, contrast=0.55, speck=0.3):
    """Near-white grain that is multiplied with vertex colours."""
    s = 1024
    n = noise(s, s, 8, seed, 6) - 0.5
    f = noise(s, s, 256, seed + 1, 2) - 0.5
    v = np.clip(0.86 + n * contrast + f * speck, 0, 1)
    return np.repeat(v[..., None], 3, axis=2), normals(n * 14 + f * 1.5, 0.8)


def facade(wall="#1b2130", lit=("#ffd58a", "#9fd8ff", "#ffe9c4"), density=0.38, seed=11):
    """8 x 8 windows; returns (albedo, emission)."""
    s, c = 256, 32
    rng = np.random.default_rng(seed)
    alb = np.ones((s, s, 3)) * rgb(wall)
    alb *= (0.85 + 0.3 * noise(s, s, 32, seed, 2))[..., None]
    emi = np.zeros((s, s, 3))
    for j in range(8):
        for i in range(8):
            y0, x0 = j * c + 8, i * c + 5
            alb[y0:y0 + 17, x0:x0 + 22] = rgb("#0d1420")
            if rng.random() < density:
                col = rgb(lit[rng.integers(len(lit))]) * rng.uniform(0.45, 1.0)
                emi[y0:y0 + 17, x0:x0 + 22] = col
                emi[y0:y0 + 17, x0 + 10:x0 + 12] *= 0.3
    height = np.zeros((s, s))
    for j in range(8):
        for i in range(8):
            height[j * c + 8:j * c + 25, i * c + 5:i * c + 27] = -1
    return np.clip(alb, 0, 1), emi, normals(height, 1.5)


def radial_glow(size=128):
    y, x = (np.mgrid[0:size, 0:size] + 0.5) / size * 2 - 1
    v = np.clip(1 - np.sqrt(x * x + y * y), 0, 1) ** 2
    return np.repeat(v[..., None], 3, axis=2)


_FONT = {
    "A": "01110,10001,10001,11111,10001,10001,10001", "B": "11110,10001,11110,10001,10001,10001,11110",
    "C": "01111,10000,10000,10000,10000,10000,01111", "D": "11110,10001,10001,10001,10001,10001,11110",
    "E": "11111,10000,10000,11110,10000,10000,11111", "F": "11111,10000,10000,11110,10000,10000,10000",
    "G": "01111,10000,10000,10011,10001,10001,01111", "H": "10001,10001,10001,11111,10001,10001,10001",
    "I": "11111,00100,00100,00100,00100,00100,11111", "J": "00111,00010,00010,00010,00010,10010,01100",
    "K": "10001,10010,10100,11000,10100,10010,10001", "L": "10000,10000,10000,10000,10000,10000,11111",
    "M": "10001,11011,10101,10101,10001,10001,10001", "N": "10001,11001,10101,10011,10001,10001,10001",
    "O": "01110,10001,10001,10001,10001,10001,01110", "P": "11110,10001,10001,11110,10000,10000,10000",
    "Q": "01110,10001,10001,10001,10101,10010,01101", "R": "11110,10001,10001,11110,10100,10010,10001",
    "S": "01111,10000,10000,01110,00001,00001,11110", "T": "11111,00100,00100,00100,00100,00100,00100",
    "U": "10001,10001,10001,10001,10001,10001,01110", "V": "10001,10001,10001,10001,10001,01010,00100",
    "W": "10001,10001,10001,10101,10101,11011,10001", "X": "10001,10001,01010,00100,01010,10001,10001",
    "Y": "10001,10001,01010,00100,00100,00100,00100", "Z": "11111,00001,00010,00100,01000,10000,11111",
    ">": "10000,01000,00100,00010,00100,01000,10000", " ": "00000,00000,00000,00000,00000,00000,00000",
}


def text_mask(text, h, w):
    bits = np.zeros((7, len(text) * 6 - 1))
    for k, ch in enumerate(text):
        bits[:, k * 6:k * 6 + 5] = [[int(c) for c in row] for row in _FONT[ch].split(",")]
    scale = max(1, min((w - 16) // bits.shape[1], (h - 12) // 7))
    big = np.kron(bits, np.ones((scale, scale)))
    out = np.zeros((h, w))
    y0, x0 = (h - big.shape[0]) // 2, (w - big.shape[1]) // 2
    out[y0:y0 + big.shape[0], x0:x0 + big.shape[1]] = big
    return out


# Invented sponsors only.
SIGNS = [("VOLTARA", "#0b1026", "#35e0ff"), ("KAIJU COLA", "#b3122b", "#ffffff"),
         ("NEONBYTE", "#17062b", "#ff3fd0"), ("ORBIT OIL", "#f2b705", "#14161c"),
         ("MAREA LINE", "#06423f", "#8dffd2"), ("PICCO TYRES", "#101010", "#ffd21f"),
         ("START ZIEL", "#e9e9e9", "#111111"), (">>>>>", "#d81e1e", "#ffffff")]


def signs():
    """Atlas with one 512x64 row per sign."""
    atlas = np.zeros((64 * len(SIGNS), 512, 3))
    for k, (label, bg, fg) in enumerate(SIGNS):
        tile = np.ones((64, 512, 3)) * rgb(bg)
        m = text_mask(label, 64, 512)[..., None]
        tile = tile * (1 - m) + rgb(fg) * m
        tile[:3] = tile[-3:] = rgb(fg)
        atlas[k * 64:(k + 1) * 64] = tile
    return atlas


def sky(top, horizon, ground, sun_dir=None, sun_col="#ffffff", halo="#000000",
        stars=0, clouds=0.0, cloud_col="#ffffff", seed=21, sun_size=0.028):
    """Equirectangular panorama matching Godot's PanoramaSkyMaterial."""
    h, w = 512, 1024
    v = (np.arange(h) + 0.5) / h
    u = (np.arange(w) + 0.5) / w
    theta = v * np.pi
    phi = u * 2 * np.pi
    dy = np.cos(theta)[:, None] * np.ones(w)
    dx = np.sin(theta)[:, None] * np.sin(phi)[None, :]
    dz = -np.sin(theta)[:, None] * np.cos(phi)[None, :]
    el = np.clip(dy, 0, 1)[..., None] ** 0.55
    img = rgb(horizon) * (1 - el) + rgb(top) * el
    below = np.clip(-dy * 8, 0, 1)[..., None]
    img = img * (1 - below) + rgb(ground) * below
    if clouds:
        n = noise(h, w, 6, seed, 5)
        band = np.clip((n - 0.5) * 3.5, 0, 1) * np.clip(dy * 6, 0, 1) * np.clip(1 - dy * 1.8, 0, 1)
        a = (band * clouds)[..., None]
        img = img * (1 - a) + rgb(cloud_col) * a
    if stars:
        rng = np.random.default_rng(seed)
        ys = rng.integers(0, int(h * 0.42), stars)
        xs = rng.integers(0, w, stars)
        img[ys, xs] += rng.uniform(0.25, 0.9, stars)[:, None]
    if sun_dir is not None:
        s = np.array(sun_dir, float)
        s /= np.linalg.norm(s)
        ang = np.arccos(np.clip(dx * s[0] + dy * s[1] + dz * s[2], -1, 1))
        img = img + rgb(halo) * (np.exp(-ang / 0.28) * 0.75)[..., None]
        disc = np.clip((sun_size - ang) / 0.004, 0, 1)[..., None]
        img = img * (1 - disc) + rgb(sun_col) * disc
    return np.clip(img, 0, 1)
