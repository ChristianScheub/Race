"""The six cars: game data and how each one differs from the base car.

Shapes are given relative to the base car (see variants.Warp): overhang factors,
wheelbase change in metres, roof/hood keys as (source y, raise in metres).
"""

import variants as v


def _korvid_extras(kit):
    v.scoop(kit, 1.55, 0.24, 0.72, 0.075)
    v.stripes(kit, (-0.36, 0.36), 0.13, [(1.02, 2.30), (-0.35, 0.30)])
    v.wing(kit, 0.10, 0.74, 0.20, y_offset=0.10, legs=0.6)


def _strix_extras(kit):
    v.wing(kit, 0.24, 0.80, 0.26, mat="paint")
    v.scoop(kit, 1.50, 0.20, 0.42, 0.055)
    v.round_lamps(kit, [(0.16, 0.42), (0.31, 0.425)], 0.052)


def _zephra_extras(kit):
    v.wing(kit, 0.17, 0.92, 0.30, mat="carbon", legs=0.42)
    v.stripes(kit, (-0.17, 0.17), 0.05, [(1.0, 2.25)])


def _tarva_extras(kit):
    v.wing(kit, 0.085, 0.62, 0.20, y_offset=0.12, mat="paint", legs=0.7)


def _lumo_extras(kit):
    v.roof_spoiler(kit, 0.46)


CARS = {
    "lumo": {
        "name": "Lumo S", "class": "C", "price": 0, "color": "#f2b705",
        "stats": {"mass_kg": 1150, "top_speed_kmh": 205, "accel_0_100_s": 7.4,
                  "handling": 0.62, "braking": 0.58, "nitro": 0.4},
        "shape": {"size": 0.91, "wheelbase": -0.36, "front_overhang": 0.55,
                  "rear_overhang": 0.6, "width": 0.92,
                  "roof": [(-1.97, 2.0), (-1.45, 2.2), (-0.6, 1.8), (0.1, 1.5), (0.9, 1.2), (1.6, 1.0)],
                  "hood": [(-2.0, 0.0), (0.8, 0.0), (1.8, 0.08), (2.3, 0.07)]},
        "paint_roof": True,
        "style": {"exhaust": (0.42,), "exhaust_r": 0.05, "squash": 1.0, "vents": False,
                  "fins": (-0.3, 0.3)},
        "rim": ("twin", ((0.55, 0.57, 0.6), 1.0, 0.28), 0.03),
        "extras": _lumo_extras,
    },
    "tarva": {
        "name": "Tarva GT", "class": "C", "price": 12000, "color": "#1456c8",
        "stats": {"mass_kg": 1280, "top_speed_kmh": 235, "accel_0_100_s": 6.0,
                  "handling": 0.68, "braking": 0.64, "nitro": 0.45},
        "shape": {"size": 0.96, "wheelbase": -0.14, "front_overhang": 1.08,
                  "rear_overhang": 2.2, "width": 0.94, "cabin": -0.12,
                  "roof": [(-1.97, 1.25), (-1.2, 1.45), (0.0, 1.3), (1.0, 1.05), (1.9, 1.0)]},
        "style": {"exhaust": (-0.46, 0.46), "exhaust_r": 0.07, "squash": 0.75, "vents": False,
                  "fins": (-0.2, 0.0, 0.2)},
        "rim": ("slim", ((0.62, 0.64, 0.68), 1.0, 0.22), 0.045),
        "extras": _tarva_extras,
    },
    "strix": {
        "name": "Strix RS", "class": "B", "price": 32000, "color": "#f0640c",
        "stats": {"mass_kg": 1420, "top_speed_kmh": 258, "accel_0_100_s": 4.6,
                  "handling": 0.82, "braking": 0.74, "nitro": 0.55},
        "shape": {"size": 0.97, "wheelbase": -0.16, "front_overhang": 0.8, "rear_overhang": 2.5,
                  "width": 0.95, "flare": 0.08, "cabin": 0.08,
                  "roof": [(-1.97, 1.3), (-1.45, 1.25), (-0.7, 1.8), (0.0, 1.65), (0.9, 1.25), (1.6, 1.0)],
                  "hood": [(-2.0, 0.0), (0.8, 0.0), (1.8, 0.06), (2.3, 0.07)]},
        "paint_roof": True,
        "style": {"exhaust": (-0.44, 0.44), "exhaust_r": 0.078, "squash": 1.0, "vents": False,
                  "fins": (-0.56, -0.28, 0.0, 0.28, 0.56)},
        "rim": ("mesh", ((0.45, 0.28, 0.07), 1.0, 0.32), 0.035),
        "extras": _strix_extras,
    },
    "korvid": {
        "name": "Korvid V8", "class": "B", "price": 38000, "color": "#46207c",
        "stats": {"mass_kg": 1680, "top_speed_kmh": 275, "accel_0_100_s": 4.4,
                  "handling": 0.64, "braking": 0.66, "nitro": 0.7},
        "shape": {"size": 1.03, "wheelbase": 0.18, "front_overhang": 1.25, "rear_overhang": 2.4,
                  "width": 1.0, "cabin": -0.55,
                  "roof": [(-1.97, 1.55), (-1.2, 1.3), (0.0, 1.35), (1.0, 1.1), (1.9, 1.0)],
                  "hood": [(-2.0, 0.0), (0.4, 0.0), (1.2, 0.09), (2.3, 0.13)]},
        "paint_roof": True,
        "style": {"exhaust": (-0.54, -0.39, 0.39, 0.54), "exhaust_r": 0.062, "squash": 1.0,
                  "vents": False, "fins": (-0.2, 0.0, 0.2)},
        "rim": ("chunk", ((0.10, 0.11, 0.125), 0.9, 0.22), 0.085),
        "extras": _korvid_extras,
    },
    "zephra": {
        "name": "Zephra X", "class": "A", "price": 85000, "color": "#8fd000",
        "stats": {"mass_kg": 1380, "top_speed_kmh": 322, "accel_0_100_s": 3.1,
                  "handling": 0.86, "braking": 0.86, "nitro": 0.75},
        "shape": {"size": 1.0, "wheelbase": 0.02, "front_overhang": 0.85, "rear_overhang": 1.2,
                  "width": 1.07, "cabin": 0.48, "flare": 0.03,
                  "roof": [(-1.97, 1.3), (-1.0, 0.95), (0.0, 0.75), (1.0, 0.82), (1.9, 1.0)],
                  "hood": [(-2.0, 0.0), (0.6, 0.0), (1.8, -0.09), (2.3, -0.07)]},
        "style": {"exhaust": (-0.56, 0.56), "exhaust_r": 0.066, "squash": 0.6},
        "rim": ("blade", ((0.045, 0.048, 0.055), 0.9, 0.2), 0.05),
        "extras": _zephra_extras,
    },
    "axon": {
        "name": "Axon One", "class": "A", "price": 120000, "color": "#d40000",
        "stats": {"mass_kg": 1500, "top_speed_kmh": 345, "accel_0_100_s": 2.7,
                  "handling": 0.9, "braking": 0.9, "nitro": 0.85},
    },
}
