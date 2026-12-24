"""Harbor Night: wet city-port circuit with containers, cranes and neon."""
import numpy as np

import props
import textures as tx
from common import Builder
from path import Track, yaw_deg
from scene import Mesh, Prefab, grid_surface

VERTS = [(0, 330, 60), (0, -420, 60), (250, -420, 55), (250, -240, 40), (430, -240, 40),
         (430, 100, 85), (270, 200, 45), (320, 420, 45), (40, 420, 55)]


def build():
    # start the lap near the southern end of the long quay straight
    probe = Track(VERTS, True, [(0, 0), (1, 0)])
    south = probe.nearest([(0, 210)])[1][0]
    track = Track(VERTS, True, [(0, 0), (1, 0)], start_offset=probe.s[south])
    b = Builder("harbor_night", track, 14.0, seed=101)
    quay = -(b.barrier + 16.0)
    tone, bumps = tx.detail(9, 0.4, 0.45)
    concrete = b.mats.make("Verge", albedo=tone, normal=bumps, rough=0.55, vertex=True)
    b.road(tx.road("#24262c", centre="#e8c040", wet=True, seed=2), tx.curb("#e0214e", "#e9e9f0"),
           "#5a5e68", concrete, "#474b55")

    mottle = props.rand_noise(12, 300)

    def natural(x, z, d):
        return np.where(x < quay, -7.0, -0.12)

    def colour(x, z, h, slope, d):
        base = tx.rgb("#383c45") * (0.75 + 0.5 * mottle(x, z))[..., None]
        return np.clip(np.where((x < quay)[..., None], tx.rgb("#14161b"), base), 0, 1)

    b.terrain(natural, colour, cell=8.0, margin=260.0, blend=12.0, mat=concrete, drop=0.1)
    b.barrier_collision()
    b.concrete_wall(body="grey", cap_a="cyan", cap_b="white", sign_every=3, neon_every=2)
    b.corner_arrows()

    lo, hi = track.p[:, 2].min() - 250, track.p[:, 2].max() + 250
    water = b.mats.make("Water", color="#06101c", rough=0.12, metal=0.3)
    wm = b.mesh("Water")
    wm.poly([(quay - 700, -1.8, hi), (quay + 2, -1.8, hi), (quay + 2, -1.8, lo), (quay - 700, -1.8, lo)], water)
    qm = b.mesh("Quay")
    for z in np.arange(lo, hi, 40.0):
        qm.box(b.props, "asphalt", (quay, -2.0, z + 20), (1.2, 4.1, 40), top="yellow", bottom=False)
    bollard = Mesh()
    bollard.frustum(b.props, "dark", (0, 0, 0), 0.3, 0.22, 0.6, sides=7)
    bollard.frustum(b.props, "yellow", (0, 0.6, 0), 0.34, 0.34, 0.18, sides=7)
    bollard = Prefab("Bollard", bollard)
    for z in np.arange(lo + 10, hi, 12.0):
        bollard.place((quay + 1.6, 0, z))

    # street lights with their pools and the long smeared reflection on the wet road
    lamp = props.street_lamp(b)
    for n, i in enumerate(range(6, track.n, 15)):
        side = 1 if n % 2 else -1
        p = track.offset(i, side * (b.barrier + 1.1))
        inward = -track.right[i] * side
        lamp.place(p, np.radians(yaw_deg(inward)))
        yaw = np.radians(yaw_deg(track.t[i]))
        hit = track.offset(i, side * (b.half - 3.0), 0.05)
        b.pool(hit, 7.5, 9.0, yaw, "#6a4f2a")
        b.pool(track.offset(i, side * (b.half - 4.2), 0.07), 0.8, 11.0, yaw, "#c49a55")

    # neon billboards on posts, with coloured reflections
    lit = b.mats.make("SignsLit", color="#000000", emission=tx.signs(), emission_strength=1.5, rough=0.4)
    glow_col = ["#1f8fb0", "#a0283a", "#a02a90", "#a07808", "#108a68", "#908020"]
    boards = []
    for n, i in enumerate(range(20, track.n - 10, 34)):
        side = -1 if n % 3 else 1
        sid = n % 6
        o = side * (b.barrier + 5.5)
        a, c = track.offset(i - 3, o), track.offset(i + 3, o)
        if not (b.free(a[0], a[2], 1) and b.free(c[0], c[2], 1)) or min(a[0], c[0]) < quay + 2:
            continue
        if side > 0:
            a, c = c, a
        m = b.chunk("Board", a)
        for q in (a, c):
            m.box(b.props, "dark", (q[0], 4.0, q[2]), (0.35, 8.0, 0.35), bottom=False)
        b.sign_quad(m, sid, a, c, float(np.linalg.norm(c - a)) / 8, lift=6.0, mat=lit)
        boards.append(track.offset(i, o))
        yaw = np.radians(yaw_deg(track.t[i]))
        for k in (-1.2, 1.4):
            b.pool(track.offset(i, side * (b.half - 3.5) + k, 0.06), 1.0, 10.0, yaw, glow_col[sid])

    taken = [(p[0], p[2], 9.0) for p in boards]

    def room(x, z, r):
        if any((x - px) ** 2 + (z - pz) ** 2 < (r + pr) ** 2 for px, pz, pr in taken):
            return False
        taken.append((x, z, r))
        return True

    def clear_box(x, z, half_len, yaw):
        ax, az = np.cos(yaw) * half_len, -np.sin(yaw) * half_len
        return all(b.free(x + ax * k, z + az * k, 2.0) and x + ax * k > quay + 3 for k in (-1, -0.5, 0, 0.5, 1))

    cranes = props.crane(b)
    for z in (-340, -170, 30, 190, 380):
        cranes.place((quay + 7, 0, z))
        taken.append((quay + 7, z, 16.0))

    # container stacks in rows that follow the road
    colours = ["red", "blue", "green", "orange", "teal", "white", "plum"]
    boxes = [props.container(b, c) for c in colours]
    stacks = 0
    for off in (b.barrier + 7.0, b.barrier + 10.0, b.barrier + 24.0):
        for i in range(0, track.n, 6):
            for side in (-1, 1):
                p = track.offset(i, side * off)
                yaw = np.radians(yaw_deg(track.t[i])) + np.pi / 2
                if b.rng.random() > 0.55 or not clear_box(p[0], p[2], 6.3, yaw) or not room(p[0], p[2], 4.0):
                    continue
                for level in range(int(b.rng.integers(1, 4 if off < b.barrier + 9 else 5))):
                    boxes[int(b.rng.integers(len(boxes)))].place((p[0], level * 2.62, p[2]), yaw)
                stacks += 1

    halls = [props.gable_house(b, "HallA", 30, 8, 14, 3.5, "slate", "dark", "cyan"),
             props.gable_house(b, "HallB", 22, 6, 12, 3.0, "brick", "black", "warm")]
    bounds = (quay + 25, track.p[:, 0].max() + 90, track.p[:, 2].min() - 90, track.p[:, 2].max() + 90)
    for n, (x, z) in enumerate(b.scatter(150, bounds, 18.0, dmax=130)):
        if room(x, z, 16.0):
            halls[n % 2].place((x, 0, z), np.pi / 2 * int(b.rng.integers(2)))

    # skyline: east of the port and beyond both ends
    wall, lights, recess = tx.facade()
    facade = b.mats.make("Facade", albedo=wall, emission=lights, normal=recess,
                         emission_strength=1.6, rough=0.35)
    towers = [props.tower(b, facade, f"Tower{k}", w, h, w * 0.85, crown)
              for k, (w, h, crown) in enumerate(((22, 70, "cyan"), (28, 46, None), (18, 96, "magenta"),
                                                 (34, 32, None), (20, 58, "warm")))]
    east = track.p[:, 0].max()
    spots = b.scatter(400, (quay + 60, east + 320, lo - 60, hi + 60), 24.0, dmin=75)
    for n, (x, z) in enumerate(spots):
        if (x > east + 30 or z < track.p[:, 2].min() - 60 or z > track.p[:, 2].max() + 60
                or n % 7 == 0) and room(x, z, 22.0):
            towers[int(b.rng.integers(len(towers)))].place((x, -0.2, z), np.pi / 2 * int(b.rng.integers(4)))

    # moored freighter and a far shore across the basin
    ship = b.mesh("Ship")
    sx = quay - 34.0
    ship.box(b.props, "brick", (sx, -0.2, -60), (26, 4.0, 150), bottom=False)
    ship.box(b.props, "black", (sx, 3.6, -60), (27, 3.6, 154), bottom=False)
    for k in range(9):
        for j in range(-1, 2):
            ship.box(b.props, colours[(k * 3 + j) % len(colours)], (sx + j * 7.5, 7.0 + ((k + j) % 2) * 1.3, -118 + k * 13),
                     (6.6, 3.2 + ((k + j) % 2) * 2.6, 12), bottom=False)
    ship.box(b.props, "white", (sx, 12, 2), (20, 14, 12), bottom=False)
    for y in (10.5, 14.0, 17.5):
        ship.box(b.neon, "warm", (sx, y, -4.05), (17, 0.7, 0.1))
    for n, z in enumerate(np.arange(lo, hi, 55.0)):
        towers[n % len(towers)].place((quay - 420 - (n % 3) * 60, -2.0, z), np.pi / 2 * (n % 4))

    s_start = 0.0
    b.start_line(s_start)
    slots = b.grid_slots(s_start)
    b.save("Hafen bei Nacht", "circuit", "night", s_start, slots)
