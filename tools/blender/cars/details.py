"""Nose, tail and lamp details added on top of the base model."""

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import showcase
from kit import Kit, Surface


def mirrored(points):
    return [(-x, z) for x, z in points]


def vent(kit, outline, slats, side, surround="carbon"):
    """Dark opening with raised frame and slats, or a real recess."""
    if kit.showcase:
        hits = [[kit.surface.end(x, z, side)[0] for x, z in (line[0], line[-1])] for line in slats]
        showcase.recess(kit.body, list(outline), side, 0.055, kit.mats["black"])
        kit.bead(outline, side, kit.mats[surround], 0.014, 0.006, offset=0.0, closed=True)
        for line, ends in zip(slats, hits):
            if all(ends):
                a, b = (h + Vector((0.0, -side * 0.024, 0.0)) for h in ends)
                kit.sweep([a.lerp(b, k / 8) for k in range(9)], kit.mats["carbon"], 0.006)
        return
    half = len(outline) // 2
    bottom, top = outline[:half], outline[half:][::-1]
    kit.panel(bottom, top, side, kit.mats["black"], offset=0.004)
    kit.bead(outline, side, kit.mats[surround], 0.026, 0.020, offset=0.002, closed=True)
    for line in slats:
        kit.bead(line, side, kit.mats["carbon"], 0.014, 0.014, offset=0.005)


def front(kit):
    m = kit.mats
    for sign in (1, -1):
        def s(pts):
            return [(sign * x, z) for x, z in pts]

        # side intakes: bottom edge (inner -> outer), then top edge (outer -> inner)
        outline = s([(0.46, 0.245), (0.60, 0.235), (0.76, 0.25),
                     (0.80, 0.47), (0.66, 0.445), (0.54, 0.38)])
        vent(kit, outline, [s([(0.49, 0.29), (0.775, 0.305)]), s([(0.53, 0.34), (0.785, 0.365)]),
                            s([(0.60, 0.39), (0.79, 0.42)])], 1)
    outline = [(-0.36, 0.215), (0.0, 0.21), (0.36, 0.215), (0.40, 0.33), (0.0, 0.325),
               (-0.40, 0.33)]
    lines = [[(-0.37, z), (0.37, z)] for z in (0.245, 0.27, 0.295)]
    lines += [[(x, 0.22), (x * 1.04, 0.322)] for x in (-0.24, -0.12, 0.0, 0.12, 0.24)]
    vent(kit, outline, lines, 1)

    # splitter following the lower edge of the nose
    rows = []
    for i in range(33):
        x = -0.86 + 1.72 * i / 32
        hit = None
        z = 0.165
        while hit is None and z < 0.3:
            hit, _ = kit.surface.end(x, z, 1)
            z += 0.01
        if hit is not None and hit.y > 1.4:
            rows.append((x, hit.y))
    outline = [(x, y + 0.055) for x, y in rows] + [(x, y - 0.16) for x, y in reversed(rows)]
    kit.prism(outline, 0.022, "z", 0.135, m["carbon"], bevel=0.007)
    for x in (-0.86, 0.86):
        y = rows[0][1]
        kit.prism([(y - 0.20, 0.135), (y + 0.05, 0.135), (y - 0.04, 0.22), (y - 0.16, 0.23)],
                  0.016, "x", x, m["carbon"], bevel=0.005)


STYLE = {"exhaust": (-0.50, -0.365, 0.365, 0.50), "exhaust_r": 0.056, "squash": 0.86,
         "fins": (-0.52, -0.31, -0.105, 0.105, 0.31, 0.52), "vents": True, "lid": True}


def rear(kit, style):
    m = kit.mats
    # diffuser: floor plate and curved fins below the lower panel
    hit, _ = kit.surface.end(0.0, 0.27, -1)
    tail = hit.y
    kit.prism([(-0.66, tail - 0.015), (0.66, tail - 0.015), (0.58, tail + 0.42),
               (-0.58, tail + 0.42)], 0.018, "z", 0.205, m["carbon"], bevel=0.005)
    if kit.showcase:    # a closed tub: short fins between floor, lid and side walls
        kit.prism([(-0.67, tail - 0.02), (0.67, tail - 0.02), (0.59, tail + 0.42),
                   (-0.59, tail + 0.42)], 0.016, "z", 0.135, m["carbon"], bevel=0.005)
    for x in style["fins"]:
        outline = [(tail - 0.075, 0.095), (tail + 0.10, 0.10), (tail + 0.40, 0.175),
                   (tail + 0.40, 0.22), (tail - 0.03, 0.235), (tail - 0.08, 0.165)]
        if kit.showcase:
            outline = [(tail + 0.02, 0.14), (tail + 0.40, 0.14), (tail + 0.40, 0.20),
                       (tail + 0.02, 0.20)]
        kit.prism(outline, 0.017, "x", x, m["carbon"], bevel=0.005)

    # two exhaust tips per side with real depth
    r, squash = style["exhaust_r"], style["squash"]
    if kit.showcase:    # the tips sit in openings instead of sticking on
        for sign in (1, -1):
            outline = [(sign * x, z) for x, z in ((0.29, 0.262), (0.33, 0.238), (0.55, 0.238),
                                                  (0.59, 0.262), (0.57, 0.362), (0.31, 0.362))]
            if sign < 0:
                outline.reverse()
            showcase.recess(kit.body, outline, -1, 0.07, kit.mats["black"])
            kit.bead(outline, -1, kit.mats["carbon"], 0.016, 0.006, closed=True)
            kit.surface = Surface(kit.body)
        for x in (-0.66, 0.66):    # side walls close the diffuser
            kit.prism([(tail - 0.02, 0.128), (tail + 0.42, 0.128), (tail + 0.42, 0.25),
                       (tail + 0.02, 0.27)], 0.024, "x", x, m["carbon"], bevel=0.008)
    for x in style["exhaust"]:
        hit, _ = kit.surface.end(x, 0.375 if kit.showcase else 0.305, -1)
        base = Vector((x, hit.y + (0.055 if kit.showcase else 0.0), 0.305))
        kit.lathe(base, (0, -1, 0), [(-0.06, r), (0.042, r + 0.006), (0.052, r + 0.002),
                                     (0.052, r - 0.006), (0.040, r - 0.009)], m["chrome"],
                  squash=squash)
        kit.lathe(base, (0, -1, 0), [(0.040, r - 0.009), (-0.045, r - 0.016), (-0.046, 0.0)],
                  m["black"], squash=squash)

    # outlet grilles under the lamps
    for sign in (1, -1) if style["vents"] else ():
        def s(pts):
            return [(sign * x, z) for x, z in pts]

        outline = s([(0.34, 0.625), (0.55, 0.625), (0.78, 0.64),
                     (0.80, 0.745), (0.56, 0.735), (0.40, 0.72)])
        vent(kit, outline, [s([(0.37, z), (0.79, z + 0.008)]) for z in (0.648, 0.675, 0.702)], -1,
             surround="carbon")

    # engine lid shut lines, centre brake light, chrome strip above the plate
    if style["lid"]:    # thin lines only survive on the unwarped body
        kit.bead([(-0.86, 0.80), (-0.70, 0.815), (0.70, 0.815), (0.86, 0.80)], -1, m["black"],
                 0.009, 0.0035)
        for sign in (1, -1):
            kit.bead([(sign * 0.265, 0.815), (sign * 0.285, 0.93)], -1, m["black"], 0.009,
                     0.0035)
    kit.bead([(-0.17, 0.865), (0.17, 0.865)], -1, m["black"], 0.05, 0.014)
    light_rear = bpy.data.materials["light_rear"]
    for k in range(8):
        x = -0.14 + k * 0.04
        hit, normal = kit.surface.end(x, 0.865, -1)
        kit.box(hit + normal * 0.016, (0.030, 0.008, 0.017), light_rear, bevel=0.003)
    kit.bead([(-0.30, 0.47), (0.30, 0.47)], -1, m["chrome"], 0.012, 0.008)


def lamp_insides(kit, lamp_name, housing, light, side):
    """Turn the flat lamp strip into a dark reflector with light guides."""
    body = kit.body
    slots = [s.material.name for s in body.material_slots]
    index = slots.index(lamp_name)
    points = [body.data.vertices[i].co.copy() for p in body.data.polygons
              if p.material_index == index for i in p.vertices]
    if kit.mats[housing].name not in slots:
        body.data.materials.append(kit.mats[housing])
    new_index = [s.material.name for s in body.material_slots].index(kit.mats[housing].name)
    for p in body.data.polygons:
        if p.material_index == index:
            p.material_index = new_index

    mat = bpy.data.materials[light]
    for sign in (1, -1):
        own = [p for p in points if p.x * sign > 0]
        lo, hi = min(p.x * sign for p in own), max(p.x * sign for p in own)
        # fit smooth edge curves through the slanted, pointed lamp outline
        bins = [[p for p in own if abs((p.x * sign - lo) / (hi - lo) * 11 - k) <= 0.7]
                for k in range(12)]
        bins = [(k, b) for k, b in enumerate(bins) if b]
        xs = [lo + (hi - lo) * k / 11 for k, _ in bins]
        top = np.polyfit(xs, [max(p.z for p in b) for _, b in bins], 2)
        bottom = np.polyfit(xs, [min(p.z for p in b) for _, b in bins], 2)
        depth = np.polyfit(xs, [max(p.y * side for p in b) * side for _, b in bins], 3)
        upper, lower = [], []
        for t in np.linspace(lo + (hi - lo) * 0.05, hi - (hi - lo) * 0.05, 18):
            t = float(t)
            z1, z0 = float(np.polyval(top, t)), float(np.polyval(bottom, t))
            y = float(np.polyval(depth, t)) + side * (0.017 if kit.showcase and side < 0 else 0.008)
            upper.append(Vector((sign * t, y, z1 - (z1 - z0) * 0.2)))
            lower.append(Vector((sign * t, y, z0 + (z1 - z0) * 0.22)))
        if light == "light_front":
            kit.sweep(upper, mat, 0.0065)
            kit.sweep(lower, kit.mats["chrome"], 0.003)
            for k in (5, 9, 13):
                c = upper[k].lerp(lower[k], 0.62)
                kit.lathe(c, (0, side, 0), [(-0.02, 0.019), (0.006, 0.019), (0.009, 0.014),
                                             (0.002, 0.013)], kit.mats["chrome"], n=20)
                kit.lathe(c, (0, side, 0), [(0.002, 0.013), (0.008, 0.009), (0.010, 0.0)],
                          kit.mats["lens"], n=20)
                kit.lathe(c, (0, side, 0), [(0.0105, 0.0045), (0.012, 0.0)], mat, n=12)
        else:
            kit.sweep(upper, mat, 0.014 if kit.showcase else 0.0075)
            kit.sweep(lower[1:-1], mat, 0.009 if kit.showcase else 0.0045)


def apply(body, style=None):
    kit = Kit(body)
    kit.showcase = bool(style and style.get("showcase"))
    lamp_insides(kit, "light_front", "lens", "light_front", 1)
    lamp_insides(kit, "light_rear", "lens_red", "light_rear", -1)
    if kit.showcase:
        kit.surface = Surface(body)
        # thin red strips vanish in daylight from the chase camera
        glow = bpy.data.materials["light_rear"].node_tree.nodes["Principled BSDF"]
        glow.inputs["Emission Strength"].default_value = 4.0
    front(kit)
    rear(kit, {**STYLE, **(style or {})})
    if kit.showcase:
        showcase.lamp_glass(kit, "trim_lamp", showcase.glass_material(
            "trim_lens", (0.55, 0.62, 0.70), 0.16))
        showcase.lamp_glass(kit, "trim_lamp_red", showcase.glass_material(
            "trim_lens_red", (0.35, 0.01, 0.01), 0.22))
        showcase.driver(kit)
    kit.finish()
