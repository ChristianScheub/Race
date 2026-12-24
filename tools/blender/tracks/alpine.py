"""Alpine Pass: a climbing sprint with switchbacks."""
import numpy as np

import props
import textures as tx
from common import Builder, smoothstep
from path import Track, yaw_deg
from scene import Mesh

VERTS = [(-60, 430, 0), (-60, 230, 60), (210, 130, 32), (210, 45, 32), (-190, -5, 32), (-190, -90, 32),
         (180, -150, 32), (180, -235, 32), (-120, -290, 45), (-230, -470, 80), (-60, -620, 80),
         (150, -680, 90), (170, -880, 60), (-20, -1040, 0)]
HEIGHTS = [(0, 0), (0.08, 1), (0.2, 14), (0.45, 56), (0.68, 100), (0.82, 118), (0.9, 116), (1, 104)]


def build():
    track = Track(VERTS, False, HEIGHTS, smooth_m=90)
    b = Builder("alpine_pass", track, 11.0, seed=202)
    tone, bumps = tx.detail(9, 0.5, 0.5)
    grass = b.mats.make("Verge", albedo=tone, normal=bumps, rough=0.95, vertex=True)
    b.road(tx.road("#4a4b4f", width_m=11.0, centre="#f0c530", seed=4), tx.curb("#c81e24", "#f0eee8"),
           "#8d8577", grass, "#5f7d32")

    big = props.rand_noise(31, 900)
    mid = props.rand_noise(32, 260)
    patch = props.rand_noise(33, 120)
    zs = track.p[::-1, 2]
    order = np.argsort(track.p[:, 2])

    def natural(x, z, d):
        base = np.interp(z, track.p[order, 2], track.p[order, 1]) - 1.0
        rise = smoothstep((d - 25) / 260) * (40 + 230 * np.clip(big(x, z) - 0.25, 0, 1))
        valley = -smoothstep((d - 30) / 200) * 70 * smoothstep((x - 260) / 180)
        rough = smoothstep((d - 15) / 60) * (mid(x, z) - 0.5) * 30
        return base + rise * (1 - smoothstep((x - 230) / 150)) + valley + rough

    def colour(x, z, h, slope, d):
        p = patch(x, z)[..., None]
        col = tx.rgb("#4d6f2a") * (1 - p) + tx.rgb("#83923f") * p
        rock = tx.rgb("#7c746b") * (0.8 + 0.45 * mid(x, z))[..., None]
        k = smoothstep((slope - 0.62) / 0.35)[..., None] * smoothstep((d - 16) / 12)[..., None]
        col = col * (1 - k) + rock * k
        s = smoothstep((h - 175 - 40 * (patch(x, z) - 0.5)) / 30)[..., None]
        return np.clip(col * (1 - s) + tx.rgb("#eef3fa") * s, 0, 1)

    b.terrain(natural, colour, cell=8.0, margin=380.0, blend=42.0, near=45.0)
    b.barrier_collision()
    b.guardrail()
    b.corner_arrows(1 / 70)

    lo, hi = track.p[:, [0, 2]].min(0), track.p[:, [0, 2]].max(0)
    pines = [props.pine(b, "PineA", "pine", 1.0), props.pine(b, "PineB", "olive", 0.8),
             props.pine(b, "PineC", "pine", 1.35)]
    wood = props.rand_noise(41, 210)
    area = (lo[0] - 220, hi[0] + 220, lo[1] - 180, hi[1] + 120)
    for n, (x, z) in enumerate(b.scatter(3600, area, 3.5, dmax=240,
                                         accept=lambda x, z: wood(x, z) > 0.5 and b.height(x, z) < 165)):
        pines[n % 3].place((x, b.height(x, z) - 0.2, z), b.rng.uniform(0, 6.28), b.rng.uniform(0.75, 1.25))
    rocks = [props.rock(b, "RockA", "grey", 1), props.rock(b, "RockB", "taupe", 2)]
    for n, (x, z) in enumerate(b.scatter(420, area, 4.0, dmax=90)):
        rocks[n % 2].place((x, b.height(x, z), z), b.rng.uniform(0, 6.28), b.rng.uniform(0.6, 2.4))
    tuft = props.bush(b, "Tuft", "leaf", 5)
    for x, z in b.scatter(900, area, 1.5, dmax=28):
        tuft.place((x, b.height(x, z), z), b.rng.uniform(0, 6.28), b.rng.uniform(0.6, 1.2))

    blades = [props.grass(b, "GrassA", "grass", 1), props.grass(b, "GrassB", "olive", 2)]
    for n, (x, z) in enumerate(b.scatter(5000, area, 0.3, dmax=24)):
        blades[n % 2].place((x, b.height(x, z) + 0.05, z), b.rng.uniform(0, 6.28), b.rng.uniform(0.7, 1.5))

    chalets = [props.gable_house(b, "ChaletA", 10, 4.5, 8, 3.2, "brown", "dark"),
               props.gable_house(b, "ChaletB", 7, 3.5, 6, 2.6, "white", "brick")]
    # a village at the start and single huts along the way
    for k, i in enumerate((8, 16, 24, 34, 120, 420, 700, track.n - 30, track.n - 16, track.n - 6)):
        side = 1 if k % 2 else -1
        p = track.offset(i, side * (b.barrier + 13))
        if b.free(p[0], p[2], 8):
            facing = -track.right[i] * side
            chalets[k % 2].place((p[0], b.height(p[0], p[2]) - 0.2, p[2]),
                                 np.radians(yaw_deg(facing)) + np.pi)

    centre = (lo + hi) / 2
    peaks = [props.peak(b, f"Peak{k}", 50 + k, 330, 300 + 55 * k) for k in range(3)]
    for k in range(26):
        a = k * 2 * np.pi / 26
        r = np.array([(hi[0] - lo[0]) / 2 + 760, (hi[1] - lo[1]) / 2 + 700]) * b.rng.uniform(0.95, 1.2)
        x, z = centre + r * [np.cos(a), np.sin(a)]
        if x > hi[0] + 200 and abs(z - centre[1]) < 300:
            peaks[0].place((x + 420, -110, z), b.rng.uniform(0, 6.28), 0.8)
        else:
            peaks[k % 3].place((x, -10, z), b.rng.uniform(0, 6.28), b.rng.uniform(0.85, 1.2))

    s_start = 70.0
    s_finish = track.length - 80.0
    b.start_line(s_start, body="brown")
    b.start_line(s_finish, body="brown")
    slots = b.grid_slots(s_start)
    b.save("Alpenpass", "sprint", "day", s_start, slots, s_finish=s_finish)
