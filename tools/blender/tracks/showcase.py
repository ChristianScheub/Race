"""The start area and first corner of the alpine pass, dressed for close inspection: walls of firs
behind catch fences, kerbs, a few banners, dense meadow grass and baked ambient occlusion."""
import json
import os

import bpy
import numpy as np

from scene import B, Mesh, add

GRASS_END = 430.0          # distance along the track that gets the dense grass
KERBS = ((232.0, 350.0),)  # the first corner
def kerbs(t):
    from alpine import HALF
    red, white = (0.62, 0.025, 0.02), (0.9, 0.9, 0.86)
    profile = ((HALF - 0.12, 0.006), (HALF + 0.3, 0.055), (HALF + 0.75, 0.045), (HALF + 0.95, -0.03))
    for s0, s1 in KERBS:
        for k, s in enumerate(np.arange(s0, s1, 1.5)):
            m = t.chunk("Kerb", t.at(s))
            for side in (-1, 1):
                for (l0, h0), (l1, h1) in zip(profile, profile[1:]):
                    q = [t.at(s, side * l0, h0), t.at(s, side * l1, h1), t.at(s + 1.5, side * l1, h1), t.at(s + 1.5, side * l0, h0)]
                    if side < 0:
                        q = q[::-1]
                    m.face(q, "kerb", colour=red if k % 2 else white)


def banners(t):
    """Advertising along the guardrails of the start straight and around the first corner."""
    from alpine import WALL
    last = 0
    for k, s in enumerate(np.arange(214.0, 344.0, 6.2)):
        for side in (-1, 1):
            if (k // 3 + (side > 0)) % 2:
                continue
            row = 1 + (k // 3 + side) % 6
            a = t.at(s, side * (WALL - 0.16), 0.08)
            b = t.at(s + 6.0, side * (WALL - 0.16), 0.08)
            if side > 0:
                a, b = b, a
            m = t.chunk("Signs", a)
            t.board(m, row if row != last else 1 + row % 6, a, b, 0.78)
            # a real panel: frame, back and two posts
            out = t.frame(s + 3.0)[2] * side * 0.05
            up = np.array([0, 0.78, 0])
            m.face([b + out, a + out, a + out + up, b + out + up], "steel", colour=(0.35, 0.36, 0.38))
            for v0, v1 in ((a + up, b + up), (a, b)):
                m.tube("steel", v0 + out * 0.5, v1 + out * 0.5, 0.028, sides=6, colour=(0.55, 0.56, 0.58))
            for f in (0.12, 0.88):
                foot = a + (b - a) * f + out * 1.6
                m.tube("steel", foot - [0, 0.5, 0], foot + up, 0.035, sides=6, colour=(0.5, 0.5, 0.52))
            last = row


def fences(t):
    """Catch fences: posts with a bent top and wire mesh, just behind the guardrail."""
    from alpine import WALL
    step, steel = 3.0, (0.55, 0.57, 0.6)
    for s in np.arange(0.0, GRASS_END, step):
        for side in (-1, 1):
            m = t.chunk("Fence", t.at(s))
            off = side * (WALL + 0.9)
            a, b = t.at(s, off, -0.2), t.at(s + step, off, -0.2)
            top_a, top_b = t.at(s, off - side * 0.55, 3.45), t.at(s + step, off - side * 0.55, 3.45)
            up = np.array([0, 2.9, 0])
            m.tube("steel", a, a + up, 0.045, sides=6, colour=steel)
            m.tube("steel", a + up, top_a, 0.035, sides=5, colour=steel)
            for v0, v1 in ((a + up, b + up), (top_a, top_b)):
                m.tube("steel", v0, v1, 0.012, sides=3, colour=steel)
            u = step / 2.0
            m.face([a, b, b + up, a + up], "fence", [(0, 0), (u, 0), (u, 1.5), (0, 1.5)])
            m.face([a + up, b + up, top_b, top_a], "fence", [(0, 0), (u, 0), (u, 0.4), (0, 0.4)])


def tree_walls(t):
    """Three staggered ranks of mixed trees on both sides: a broken skyline instead of bare slopes."""
    from alpine import WALL
    t.card("TreeC", "leaf_a")
    t.card("TreeD", "pine_a")
    ranks = ((4.5, 11.0, 5.0, 11.0, 4.0), (11.0, 22.0, 9.0, 17.0, 4.5), (22.0, 45.0, 12.0, 21.0, 4.0))
    for near, far, low, high, step in ranks:
        for s in np.arange(0.0, GRASS_END + 40, step):
            for side in (-1, 1):
                # clumps with gaps between them, so the photo's forest and sky show through
                if np.sin(s / 17.0 + side * 2.0 + near) + 0.5 * np.sin(s / 7.3 + near * 3.0) < -0.35:
                    continue
                q = t.at(s + t.rng.uniform(-2.0, 2.0), side * (WALL + t.rng.uniform(near, far)))
                if t.track.nearest([(q[0], q[2])])[0][0] < WALL + near - 0.5:
                    continue
                if any((q[0] - a) ** 2 + (q[2] - b) ** 2 < min(r, 8.0) ** 2 for a, b, r in t.taken):
                    continue
                # firs, pines and broadleaved trees, each in its own range of heights
                draw = t.rng.random()
                name, size = (("TreeA", 1.0), ("TreeB", 0.9), ("TreeC", 0.65), ("TreeD", 0.75))[int(np.searchsorted((0.3, 0.5, 0.82), draw))]
                t.scaled(name, (q[0], t.height(q[0], q[2]) - 0.4, q[2]), t.rng.uniform(0, 6.3), size * t.rng.uniform(low, high))


def grass(t):
    from alpine import WALL
    tree_walls(t)
    t.cards["meadow"] = (1.4, 0.6)
    t.card("Meadow", "meadow")
    for _ in range(6000):
        s = t.rng.uniform(0.0, GRASS_END)
        side = 1 if t.rng.random() < 0.5 else -1
        # thickest just behind the rail
        off = WALL + 0.25 + 15.0 * t.rng.random() ** 1.6
        q = t.at(s, side * off)
        if t.track.nearest([(q[0], q[2])])[0][0] < WALL + 0.2:
            continue
        if any((q[0] - a) ** 2 + (q[2] - b) ** 2 < min(r, 9.0) ** 2 for a, b, r in t.taken):
            continue
        t.scaled("Meadow", (q[0], t.height(q[0], q[2]) - 0.05, q[2]), t.rng.uniform(0, 6.3), t.rng.uniform(0.34, 0.66))


def dress(t):
    kerbs(t)
    banners(t)
    fences(t)


def bake_occlusion(t, folder, size=2048):
    """Cycles ambient occlusion of everything solid, seen on a plain copy of the ground. The road
    and terrain shaders multiply it in by world position."""
    from alpine import WALL
    pts = np.array([t.at(s) for s in np.arange(0.0, GRASS_END + 1, 5.0)])
    x0, z0 = pts[:, 0].min() - 32, pts[:, 2].min() - 32
    w, d = pts[:, 0].max() + 32 - x0, pts[:, 2].max() + 32 - z0
    nx, nz = int(w) + 1, int(d) + 1
    gx, gz = np.meshgrid(np.linspace(x0, x0 + w, nx), np.linspace(z0, z0 + d, nz))
    near, index = t.track.nearest(np.stack([gx.ravel(), gz.ravel()], 1))
    heights = np.array([t.track.p[i, 1] if dist < WALL + 0.4 else t.height(x, z)
                        for x, z, dist, i in zip(gx.ravel(), gz.ravel(), near, index)]) + 0.04
    verts = [B((x, y, z)) for x, y, z in zip(gx.ravel(), heights, gz.ravel())]
    faces = [[j * nx + i, (j + 1) * nx + i, (j + 1) * nx + i + 1, j * nx + i + 1]
             for j in range(nz - 1) for i in range(nx - 1)]
    me = bpy.data.meshes.new("occlusion")
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    flat = np.stack([(gx.ravel() - x0) / w, (gz.ravel() - z0) / d], 1)
    corners = np.array(faces).ravel()
    uv.data.foreach_set("uv", flat[corners].astype(np.float32).ravel())
    me.update()
    image = bpy.data.images.new("occlusion", size, size)
    mat = bpy.data.materials.new("occlusion")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    mat.node_tree.nodes.active = node
    me.materials.append(mat)
    receiver = bpy.data.objects.new("occlusion", me)
    scene = bpy.context.scene
    scene.collection.objects.link(receiver)
    hidden = []
    for ob in scene.collection.objects:
        flat_or_leaf = ob.name.startswith(("Ground", "Terrain", "Road", "TreeA", "TreeB", "TreeC", "TreeD", "Shrub", "Tuft", "Meadow", "Barrier", "Kerb", "Fence"))
        if ob is not receiver and flat_or_leaf and not ob.hide_render:
            ob.hide_render = True
            hidden.append(ob)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    if scene.world is None:
        scene.world = bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 7.0
    bpy.ops.object.select_all(action="DESELECT")
    receiver.select_set(True)
    bpy.context.view_layer.objects.active = receiver
    bpy.ops.object.bake(type="AO", margin=4)
    image.filepath_raw = os.path.join(folder, "tex", "occlusion.png")
    image.file_format = "PNG"
    image.save()
    with open(os.path.join(folder, "occlusion.json"), "w") as f:
        json.dump({"rect": [round(float(v), 2) for v in (x0, z0, w, d)]}, f)
    bpy.data.objects.remove(receiver)
    for ob in hidden:
        ob.hide_render = False
