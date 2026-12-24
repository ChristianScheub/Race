"""Scenery prefabs. Every function returns a Prefab whose local -Z is its front."""
import numpy as np

import textures as tx
from scene import Mesh, Prefab


def rand_noise(seed, scale):
    """Smooth world-space noise function (x, z) -> 0..1."""
    table = tx.noise(512, 512, 8, seed, 5)

    def f(x, z):
        u = (np.asarray(x) / scale * 512) % 512
        v = (np.asarray(z) / scale * 512) % 512
        i, j = u.astype(int), v.astype(int)
        a, b = u - i, v - j
        i1, j1 = (i + 1) % 512, (j + 1) % 512
        return ((table[j, i] * (1 - a) + table[j, i1] * a) * (1 - b)
                + (table[j1, i] * (1 - a) + table[j1, i1] * a) * b)

    return f


def container(b, colour):
    m = Mesh()
    m.box(b.props, colour, (0, 1.3, 0), (12.0, 2.6, 2.5), bottom=False)
    for x in np.linspace(-5.2, 5.2, 9):
        for z in (-1.27, 1.27):
            m.box(b.props, colour, (x, 1.3, z), (0.35, 2.3, 0.06), bottom=False)
    for x in (-6.01, 6.01):
        for z in (-0.6, 0.6):
            m.box(b.props, "silver", (x, 1.3, z), (0.04, 2.3, 0.08), bottom=False)
    return Prefab("Container_" + colour, m)


def crane(b):
    """Ship-to-shore gantry; the boom reaches towards -X (over the water)."""
    m = Mesh()
    for x in (-7, 7):
        for z in (-9, 9):
            m.box(b.props, "yellow", (x, 17, z), (1.4, 34, 1.4), bottom=False)
            m.box(b.props, "dark", (x, 0.8, z), (2.4, 1.6, 3.2))
        m.box(b.props, "yellow", (x, 33, 0), (1.2, 1.6, 19.4))
        m.box(b.props, "yellow", (x, 14, 0), (0.8, 0.9, 18))
    for z in (-4, 4):
        m.box(b.props, "yellow", (-12, 35.5, z), (58, 1.6, 0.9))
        m.box(b.props, "red", (-4, 46, z), (0.7, 20, 0.7), bottom=False)
        for k in range(9):
            m.box(b.props, "dark", (-38 + k * 6, 37.6, z), (0.25, 3.0, 0.25))
        m.box(b.props, "yellow", (-12, 39.2, z), (58, 0.5, 0.5))
    m.box(b.props, "white", (8, 38.5, 0), (8, 4.5, 9))
    m.box(b.props, "dark", (-22, 33.2, 0), (3, 2.6, 4))
    m.box(b.props, "orange", (-22, 24, 0), (10, 2.4, 2.4))
    for z in (-1, 1):
        m.box(b.props, "black", (-22, 28.5, z), (0.12, 7, 0.12))
    for p in ((-41, 37.2, -4), (-41, 37.2, 4), (-4, 56.5, -4), (-4, 56.5, 4)):
        m.box(b.neon, "flame", p, (0.7, 0.7, 0.7))
    for z in (-9.6, 9.6):
        m.box(b.neon, "warm", (0, 32.0, z), (12, 0.3, 0.3))
    return Prefab("Crane", m)


def tower(b, facade, name, w, h, d, crown):
    m = Mesh()
    hw, hd = w / 2, d / 2
    corners = [(-hw, hd), (hw, hd), (hw, -hd), (-hw, -hd)]
    for k in range(4):
        (ax, az), (cx, cz) = corners[k], corners[(k + 1) % 4]
        span = float(np.hypot(cx - ax, cz - az))
        u1, v1 = round(span / 3.0) / 8, round(h / 3.5) / 8
        m.poly([(ax, 0, az), (cx, 0, cz), (cx, h, cz), (ax, h, az)], facade,
               [(0, 0), (u1, 0), (u1, v1), (0, v1)])
    m.box(b.props, "black", (0, h + 0.4, 0), (w + 0.4, 0.8, d + 0.4), bottom=False)
    if crown:
        m.box(b.neon, crown, (0, h + 1.0, hd), (w, 0.35, 0.35))
        m.box(b.neon, crown, (0, h + 1.0, -hd), (w, 0.35, 0.35))
        m.box(b.neon, crown, (hw, h + 1.0, 0), (0.35, 0.35, d))
        m.box(b.neon, crown, (-hw, h + 1.0, 0), (0.35, 0.35, d))
    m.box(b.props, "grey", (w * 0.15, h + 2.0, 0), (w * 0.3, 3.0, d * 0.3), bottom=False)
    return Prefab(name, m)


def gable_house(b, name, w, wall_h, d, roof_h, wall, roof, window="warm", lit=True):
    """Warehouse or chalet: ridge along X, windows front and back."""
    m = Mesh()
    hw, hd = w / 2, d / 2
    m.box(b.props, wall, (0, wall_h / 2, 0), (w, wall_h, d), bottom=False)
    top = wall_h + roof_h
    o = 0.7
    front = [(-hw - o, wall_h - 0.2, hd + o), (hw + o, wall_h - 0.2, hd + o), (hw + o, top, 0), (-hw - o, top, 0)]
    back = [(hw + o, wall_h - 0.2, -hd - o), (-hw - o, wall_h - 0.2, -hd - o), (-hw - o, top, 0), (hw + o, top, 0)]
    m.solid(b.props, roof, [front, back, front[::-1], back[::-1]])
    m.solid(b.props, wall, [[(hw, wall_h, hd), (hw, wall_h, -hd), (hw, top - 0.1, 0)],
                            [(-hw, wall_h, -hd), (-hw, wall_h, hd), (-hw, top - 0.1, 0)]])
    count = max(int(w // 3.5), 1)
    for k in range(count):
        x = -hw + (k + 0.5) * w / count
        for z in (hd + 0.03, -hd - 0.03):
            on = lit and (k * 7 + (z > 0)) % 3 != 0
            m.box(b.neon if on else b.props, window if on else "black", (x, wall_h * 0.6, z), (1.4, 1.2, 0.06))
    m.box(b.props, "brown", (0, 1.2, hd + 0.05), (1.8, 2.4, 0.1))
    return Prefab(name, m)


def street_lamp(b, head="warm"):
    """Pole with an arm reaching towards -Z."""
    m = Mesh()
    m.frustum(b.props, "dark", (0, 0, 0), 0.18, 0.1, 8.5, sides=6, cap=False)
    m.box(b.props, "dark", (0, 8.5, -1.2), (0.14, 0.14, 2.6))
    m.box(b.props, "grey", (0, 8.45, -2.5), (0.55, 0.22, 1.0))
    m.box(b.neon, head, (0, 8.3, -2.5), (0.42, 0.08, 0.85))
    return Prefab("Lamp", m)


def pine(b, name, colour, scale):
    m = Mesh()
    m.frustum(b.props, "brown", (0, -0.5, 0), 0.25, 0.18, 2.0, sides=5, cap=False)
    rng = np.random.default_rng(int(scale * 100))
    for y, r, h in ((1.1, 2.4, 2.6), (2.2, 2.1, 2.4), (3.3, 1.75, 2.3), (4.4, 1.35, 2.1), (5.5, 0.9, 2.0)):
        m.frustum(b.props, colour, (0, y * scale, 0), r * scale, 0, h * scale, sides=9, jitter=0.22, rng=rng)
    return Prefab(name, m)


def rock(b, name, colour, seed):
    rng = np.random.default_rng(seed)
    m = Mesh()
    m.frustum(b.props, colour, (0, -0.6, 0), 1.3, 1.0, 1.4, sides=7, cap=False, jitter=0.3, rng=rng)
    ring = [(np.cos(a) * rng.uniform(0.8, 1.2), 0.8 + rng.uniform(-0.15, 0.15), -np.sin(a) * rng.uniform(0.8, 1.2))
            for a in np.arange(7) * 2 * np.pi / 7]
    top = (rng.uniform(-0.3, 0.3), 1.6, rng.uniform(-0.3, 0.3))
    m.solid(b.props, colour, [[ring[k], ring[(k + 1) % 7], top] for k in range(7)])
    return Prefab(name, m)


def mesa(b, name, seed, radius, height):
    """Layered butte with a talus foot."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    sides = 13
    wobble = rng.uniform(0.75, 1.25, sides)
    levels = [(0, 1.7), (0.22, 1.12), (0.45, 1.0), (0.5, 0.9), (0.72, 0.86), (0.76, 0.78), (1.0, 0.72)]
    colours = ["sand", "rust", "brick", "taupe", "rust", "brick"]
    rings = []
    for f, r in levels:
        a = np.arange(sides) * 2 * np.pi / sides
        rr = radius * r * wobble * rng.uniform(0.96, 1.04, sides)
        rings.append([(np.cos(a[k]) * rr[k], f * height - 3, -np.sin(a[k]) * rr[k]) for k in range(sides)])
    for n in range(len(levels) - 1):
        lo, hi = rings[n], rings[n + 1]
        m.solid(b.props, colours[n], [[lo[k], lo[(k + 1) % sides], hi[(k + 1) % sides], hi[k]]
                                      for k in range(sides)])
    m.solid(b.props, "sand", [rings[-1]])
    return Prefab(name, m)


def cactus(b):
    m = Mesh()
    m.frustum(b.props, "leaf", (0, -0.3, 0), 0.42, 0.36, 4.8, sides=7)
    m.box(b.props, "leaf", (0.7, 2.2, 0), (1.0, 0.45, 0.45))
    m.frustum(b.props, "leaf", (1.15, 2.0, 0), 0.27, 0.22, 1.9, sides=6)
    m.box(b.props, "leaf", (-0.6, 1.5, 0), (0.9, 0.4, 0.4))
    m.frustum(b.props, "leaf", (-0.95, 1.3, 0), 0.25, 0.2, 1.4, sides=6)
    return Prefab("Cactus", m)


def bush(b, name, colour, seed):
    rng = np.random.default_rng(seed)
    m = Mesh()
    for _ in range(4):
        x, z = rng.uniform(-0.7, 0.7, 2)
        m.frustum(b.props, colour, (x, -0.2, z), rng.uniform(0.5, 0.9), 0, rng.uniform(0.6, 1.3), sides=6)
    return Prefab(name, m)


def grass(b, name, colour, seed):
    """Clump of blades, seen from both sides."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    for _ in range(9):
        x, z = rng.uniform(-0.45, 0.45, 2)
        a = rng.uniform(0, np.pi)
        dx, dz = np.cos(a) * 0.09, np.sin(a) * 0.09
        tip = (x + rng.uniform(-0.2, 0.2), rng.uniform(0.3, 0.65), z + rng.uniform(-0.2, 0.2))
        blade = [(x - dx, -0.05, z - dz), (x + dx, -0.05, z + dz), tip]
        m.solid(b.props, colour, [blade, blade[::-1]])
    return Prefab(name, m)


def palm(b):
    m = Mesh()
    x = 0.0
    for k in range(5):
        m.frustum(b.props, "taupe", (x, k * 1.4, 0), 0.32 - k * 0.03, 0.27 - k * 0.03, 1.45, sides=6, cap=False)
        x += 0.07 * k
    top = np.array([x, 7.1, 0])
    for k in range(7):
        a = k * 2 * np.pi / 7
        d = np.array([np.cos(a), 0, -np.sin(a)])
        side = np.array([np.sin(a), 0, np.cos(a)]) * 0.55
        mid = top + d * 1.8 + [0, 0.45, 0]
        tip = top + d * 3.6 - [0, 0.8, 0]
        leaf = [[top, mid + side, mid - side], [mid - side, mid + side, tip]]
        m.solid(b.props, "olive", leaf + [f[::-1] for f in leaf])
    return Prefab("Palm", m)


def tyre_stack(b):
    m = Mesh()
    for k, col in enumerate(("black", "white", "black", "red")):
        m.frustum(b.props, col, (0, k * 0.28, 0), 0.45, 0.45, 0.27, sides=8)
    return Prefab("Tyres", m)


def grandstand(b):
    """24 m long, seats rise towards +Z, spectators are coloured blocks."""
    rng = np.random.default_rng(3)
    m = Mesh()
    for row in range(7):
        m.box(b.props, "lightgrey", (0, 0.35 + row * 0.35, row * 1.0), (24, 0.7 + row * 0.7, 1.0), bottom=False)
        for k in range(30):
            if rng.random() < 0.7:
                col = ("red", "blue", "white", "yellow", "teal", "orange")[rng.integers(6)]
                m.box(b.props, col, (-11.5 + k * 0.79, 1.05 + row * 0.7, row * 1.0), (0.45, 0.7, 0.35), bottom=False)
    for x in (-11.8, 0, 11.8):
        m.box(b.props, "dark", (x, 5.0, 6.8), (0.3, 10.0, 0.3), bottom=False)
    m.box(b.props, "red", (0, 10.2, 3.6), (25, 0.3, 8.0))
    return Prefab("Grandstand", m)


def windmill(b):
    m = Mesh()
    m.frustum(b.props, "white", (0, -2, 0), 1.6, 0.7, 48, sides=8)
    m.box(b.props, "white", (0, 46, -0.4), (1.8, 1.8, 3.4))
    hub = np.array([0, 46, -2.2])
    for k in range(3):
        a = k * 2 * np.pi / 3 + 0.3
        d = np.array([np.sin(a), np.cos(a), 0])
        side = np.array([np.cos(a), -np.sin(a), 0]) * 1.1
        blade = [hub, hub + d * 5 + side, hub + d * 23]
        m.solid(b.props, "white", [blade, blade[::-1]])
    return Prefab("Windmill", m)


def peak(b, name, seed, radius, height):
    """Craggy far mountain: rock in mixed greys, a ragged snow line near the top."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    sides, levels = 19, 8
    a = np.arange(sides) * 2 * np.pi / sides
    ridge = rng.uniform(0.7, 1.3, sides)
    rings = []
    for n in range(levels):
        f = n / levels
        rr = radius * (1 - f) ** 1.25 * ridge * rng.uniform(0.85, 1.15, sides) + radius * 0.02
        hh = height * f + (rng.uniform(-0.05, 0.05, sides) * height if n else np.zeros(sides))
        rings.append([(np.cos(a[k]) * rr[k], hh[k], -np.sin(a[k]) * rr[k]) for k in range(sides)])
    top = (rng.uniform(-0.05, 0.05) * radius, height, rng.uniform(-0.05, 0.05) * radius)
    rings.append([top] * sides)
    snow = rng.integers(4, 7, sides)
    for n in range(levels):
        lo, hi = rings[n], rings[n + 1]
        for k in range(sides):
            j = (k + 1) % sides
            for face in ([lo[k], lo[j], hi[j]], [lo[k], hi[j], hi[k]]):
                if n == levels - 1 and face[1] == face[2]:
                    continue
                colour = "snow" if n >= snow[k] else ("slate", "grey", "slate", "taupe")[rng.integers(4)]
                if n < 2:
                    colour = ("olive", "pine", "slate")[rng.integers(3)]
                m.solid(b.props, colour, [face])
    return Prefab(name, m)
