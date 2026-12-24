"""Desert Loop: fast sweepers between mesas at sunset."""
import numpy as np

import props
import textures as tx
from common import Builder, smoothstep
from path import Track, yaw_deg
from scene import Mesh

VERTS = [(0, 420, 130), (0, -430, 150), (260, -620, 140), (560, -500, 110), (470, -260, 90),
         (660, -60, 110), (640, 300, 140), (430, 420, 70), (330, 270, 60), (200, 560, 100)]
HEIGHTS = [(0, 0), (0.12, 0), (0.3, 9), (0.45, 3), (0.6, 12), (0.78, 4), (0.9, 0), (1, 0)]


def build():
    probe = Track(VERTS, True, [(0, 0), (1, 0)])
    south = probe.nearest([(0, 150)])[1][0]
    track = Track(VERTS, True, HEIGHTS, start_offset=probe.s[south], smooth_m=120)
    b = Builder("desert_loop", track, 15.0, seed=303)
    tone, bumps = tx.detail(9, 0.3, 0.35)
    sand = b.mats.make("Verge", albedo=tone, normal=bumps, rough=0.95, vertex=True)
    b.road(tx.road("#453f3d", width_m=15.0, centre="#f2b23a", seed=6), tx.curb("#d8561b", "#f4ead2"),
           "#b58a5a", sand, "#c9935a")

    dune = props.rand_noise(61, 380)
    ripple = props.rand_noise(62, 90)

    def natural(x, z, d):
        base = 3.0 + 26 * np.clip(dune(x, z) - 0.45, 0, 1) * smoothstep((d - 30) / 160)
        return base - 3.0 + 3.0 * (ripple(x, z) - 0.5) * smoothstep((d - 25) / 40)

    def colour(x, z, h, slope, d):
        p = smoothstep((dune(x * 1.7, z * 1.7) - 0.35) / 0.3)[..., None]
        col = tx.rgb("#c08552") * (1 - p) + tx.rgb("#dcab6c") * p
        col = col * (0.85 + 0.3 * ripple(x, z))[..., None]
        k = smoothstep((slope - 0.35) / 0.3)[..., None]
        return np.clip(col * (1 - k) + tx.rgb("#9a5a3c") * k, 0, 1)

    b.terrain(natural, colour, cell=9.0, margin=380.0, blend=40.0, near=55.0)
    b.barrier_collision()
    b.concrete_wall(body="sand", cap_a="orange", cap_b="white", sign_every=5)
    b.corner_arrows(1 / 165)

    tyres = props.tyre_stack(b)
    for i in range(0, track.n, 2):
        if abs(track.curv[i]) > 1 / 125:
            side = -1 if track.curv[i] > 0 else 1
            for k in (0.0, 1.25):
                tyres.place(track.offset(int(i + k), side * (b.barrier + 0.1)))

    lo, hi = track.p[:, [0, 2]].min(0), track.p[:, [0, 2]].max(0)
    area = (lo[0] - 260, hi[0] + 260, lo[1] - 260, hi[1] + 260)
    mesas = [props.mesa(b, "MesaA", 1, 34, 52), props.mesa(b, "MesaB", 2, 22, 70), props.mesa(b, "MesaC", 3, 55, 34)]
    placed = []
    for x, z in b.scatter(500, area, 100.0, dmin=120):
        if all((x - px) ** 2 + (z - pz) ** 2 > 150 ** 2 for px, pz in placed):
            mesas[len(placed) % 3].place((x, b.height(x, z), z), b.rng.uniform(0, 6.28), b.rng.uniform(0.8, 1.3))
            placed.append((x, z))
    centre = (lo + hi) / 2
    for k in range(18):  # far ring on the horizon
        a = k * 2 * np.pi / 18
        r = np.array([(hi[0] - lo[0]) / 2 + 800, (hi[1] - lo[1]) / 2 + 700]) * b.rng.uniform(0.9, 1.15)
        x, z = centre + r * [np.cos(a), np.sin(a)]
        mesas[k % 3].place((x, -6, z), b.rng.uniform(0, 6.28), b.rng.uniform(2.0, 3.4))

    cactus = props.cactus(b)
    for x, z in b.scatter(420, area, 2.0, dmax=200):
        cactus.place((x, b.height(x, z), z), b.rng.uniform(0, 6.28), b.rng.uniform(0.7, 1.4))
    dry = [props.bush(b, "DryA", "straw", 1), props.bush(b, "DryB", "olive", 2)]
    for n, (x, z) in enumerate(b.scatter(1100, area, 2.0, dmax=130)):
        dry[n % 2].place((x, b.height(x, z), z), b.rng.uniform(0, 6.28), b.rng.uniform(0.6, 1.3))
    blades = [props.grass(b, "GrassA", "straw", 3), props.grass(b, "GrassB", "sand", 4)]
    for n, (x, z) in enumerate(b.scatter(2600, area, 0.3, dmax=30)):
        blades[n % 2].place((x, b.height(x, z) + 0.05, z), b.rng.uniform(0, 6.28), b.rng.uniform(0.6, 1.4))
    rocks = [props.rock(b, "RockA", "rust", 3), props.rock(b, "RockB", "brick", 4)]
    for n, (x, z) in enumerate(b.scatter(450, area, 4.0, dmax=150)):
        rocks[n % 2].place((x, b.height(x, z), z), b.rng.uniform(0, 6.28), b.rng.uniform(0.5, 2.6))

    s_start = 0.0
    stand = props.grandstand(b)
    for k, s in enumerate((-45, -18, 9, 36)):
        p, fwd, right = track.at(s % track.length)
        q = p + right * (b.barrier + 8.0)
        stand.place((q[0], q[1] - 0.2, q[2]), np.radians(yaw_deg(fwd)) + np.pi / 2)
    hut = props.gable_house(b, "Pit", 14, 4.5, 8, 1.2, "white", "red", "cyan")
    for s in (-40, -20, 0, 20, 40):
        p, fwd, right = track.at(s % track.length)
        q = p - right * (b.barrier + 9)
        hut.place((q[0], q[1] - 0.2, q[2]), np.radians(yaw_deg(fwd)) - np.pi / 2)
    palm = props.palm(b)
    for x, z in b.scatter(70, (-90, 90, -330, -120), 3.0):
        palm.place((x, b.height(x, z), z), b.rng.uniform(0, 6.28), b.rng.uniform(0.8, 1.25))
    mill = props.windmill(b)
    for k in range(7):
        x, z = hi[0] + 130 + (k % 2) * 60, lo[1] + 120 + k * 130
        mill.place((x, b.height(x, z), z), np.pi / 2)
    for n, i in enumerate(range(40, track.n, 70)):
        side = 1 if n % 2 else -1
        o = side * (b.barrier + 7)
        a, c = track.offset(i - 2, o), track.offset(i + 2, o)
        if not (b.free(a[0], a[2], 2) and b.free(c[0], c[2], 2)):
            continue
        if side > 0:
            a, c = c, a
        m = b.chunk("Board", a)
        for q in (a, c):
            m.box(b.props, "brown", (q[0], q[1] + 1.8, q[2]), (0.35, 5.0, 0.35), bottom=False)
        b.sign_quad(m, n % 6, a, c, float(np.linalg.norm(c - a)) / 8, lift=3.6)

    b.start_line(s_start, body="rust")
    slots = b.grid_slots(s_start)
    b.save("Wüstenring", "circuit", "sunset", s_start, slots)
