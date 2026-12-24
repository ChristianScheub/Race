"""The start area and first corner of the alpine pass, dressed for close inspection: grandstands
with spectators, kerbs, banners, flags, dense meadow grass and baked ambient occlusion."""
import json
import os

import bpy
import numpy as np

from scene import B, Mesh, add

GRASS_END = 430.0          # distance along the track that gets the dense grass
KERBS = ((232.0, 350.0),)  # the first corner
STANDS = ((44.0, 1), (86.0, 1), (40.0, -1))  # distance, side of the road


def stand(t, key, s, side):
    """Eight rows of concrete steps, seats, spectators and a roof on steel columns."""
    from alpine import WALL
    p, fwd, right, yaw = t.frame(s)
    m = t.mesh(f"Stand_{key}")
    out = right * side
    base = p + out * (WALL + 4.0)

    def at(x, h, z):
        return base + out * x + fwd * z + [0, h, 0]

    steel = (0.62, 0.64, 0.68)
    for row in range(8):
        h = 0.55 + row * 0.42
        m.box("concrete", at(row * 0.85, h / 2 - 0.4, 0), (0.86, h + 0.8, 26), yaw=yaw)
        # the people of this row, shifted so that no two rows repeat
        shift = float(t.rng.random())
        x = row * 0.85 - 0.12
        m.face([at(x, h, -12.9), at(x, h, 12.9), at(x, h + 1.3, 12.9), at(x, h + 1.3, -12.9)], "crowd",
               [(shift, 0), (shift + 3.9, 0), (shift + 3.9, 1), (shift, 1)])
    for z in np.arange(-12.9, 13.0, 6.45):
        m.tube("steel", at(7.1, -0.4, z), at(7.1, 8.0, z), 0.13, sides=10, colour=steel)
        t.lattice(m, at(7.1, 7.8, z), at(-0.7, 6.6, z), 0.3, steel, seg=0.9, chord=0.03, brace=0.016)
    q = [at(-1.1, 6.75, -13.3), at(7.4, 8.2, -13.3), at(7.4, 8.2, 13.3), at(-1.1, 6.75, 13.3)]
    m.face(q, "steel", colour=(0.82, 0.84, 0.88))
    m.face([v + [0, 0.1, 0] for v in q][::-1], "steel", colour=(0.82, 0.84, 0.88))
    t.board(m, 1 + key % 6, at(-1.12, 6.25, side * 8), at(-1.12, 6.25, -side * 8), 0.62)
    m.box("concrete", at(7.3, 2.0, 0), (0.22, 4.8, 26), yaw=yaw)
    for z in np.arange(-12.8, 13.0, 0.8):   # ribs of the sheet cladding at the back
        m.box("steel", at(7.45, 2.1, z), (0.08, 4.4, 0.12), yaw=yaw, colour=(0.3, 0.34, 0.4))
    for end in (-13.06, 13.06):
        # both ends closed by cladding that follows the steps
        for row in range(8):
            h = 0.55 + row * 0.42
            x = row * 0.85
            tone = (0.5, 0.6, 0.78) if row % 2 else (0.6, 0.72, 0.92)
            m.face([at(x - 0.43, -0.5, end), at(x + 0.43, -0.5, end), at(x + 0.43, h, end), at(x - 0.43, h, end)], "steel", colour=tone)
            m.tube("steel", at(x - 0.43, h + 0.06, end), at(x + 0.43, h + 0.06, end), 0.04, sides=6, colour=(0.7, 0.72, 0.75))
    for z in np.arange(-13.0, 13.1, 2.0):
        m.tube("steel", at(-0.75, -0.3, z), at(-0.75, 1.1, z), 0.03, sides=6, colour=steel)
    for h in (0.6, 1.1):
        m.tube("steel", at(-0.75, h, -13), at(-0.75, h, 13), 0.025, sides=6, colour=steel)
    for dz in (-9.0, 0.0, 9.0):
        c = at(3.5, 0, dz)
        t.taken.append((c[0], c[2], 9.0))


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
    for k, s in enumerate(np.arange(8.0, 360.0, 6.2)):
        for side in (-1, 1):
            if (k // 3 + (side > 0)) % 2 and s > 110:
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


def flags(t):
    from alpine import WALL
    tones = ((0.8, 0.07, 0.05), (0.95, 0.62, 0.03), (0.03, 0.2, 0.65), (0.9, 0.9, 0.88))
    for k, s in enumerate(np.arange(18.0, 130.0, 9.0)):
        for side in (-1, 1):
            m = t.chunk("Flags", t.at(s))
            foot = t.at(s, side * (WALL + 2.2), -0.6)
            m.tube("steel", foot, foot + [0, 6.4, 0], 0.05, sides=8, colour=(0.85, 0.86, 0.88))
            fwd = t.frame(s)[1]
            tone = tones[(k + (side > 0)) % 4]
            for j in range(6):
                a0, a1 = j * 0.24, (j + 1) * 0.24
                w0, w1 = 0.12 * np.sin(j * 1.4 + k), 0.12 * np.sin((j + 1) * 1.4 + k)
                right = t.frame(s)[2]
                q = [foot + fwd * a0 + right * w0 + [0, 4.9 - j * 0.05, 0], foot + fwd * a1 + right * w1 + [0, 4.85 - j * 0.05, 0],
                     foot + fwd * a1 + right * w1 + [0, 6.25 - j * 0.09, 0], foot + fwd * a0 + right * w0 + [0, 6.3 - j * 0.09, 0]]
                m.face(q, "flag", colour=tone)


def grass(t):
    from alpine import WALL
    t.cards["meadow"] = (1.4, 0.6)
    t.card("Meadow", "meadow")
    for _ in range(19000):
        s = t.rng.uniform(0.0, GRASS_END)
        side = 1 if t.rng.random() < 0.5 else -1
        # thickest just behind the rail
        off = WALL + 0.25 + 15.0 * t.rng.random() ** 1.6
        q = t.at(s, side * off)
        if t.track.nearest([(q[0], q[2])])[0][0] < WALL + 0.2:
            continue
        if any((q[0] - a) ** 2 + (q[2] - b) ** 2 < min(r, 9.0) ** 2 for a, b, r in t.taken):
            continue
        t.scaled("Meadow", (q[0], t.height(q[0], q[2]) - 0.05, q[2]), t.rng.uniform(0, 6.3), t.rng.uniform(0.28, 0.55))


def dress(t):
    for key, (s, side) in enumerate(STANDS):
        stand(t, key, s, side)
    kerbs(t)
    banners(t)
    flags(t)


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
        flat_or_leaf = ob.name.startswith(("Ground", "Terrain", "Road", "TreeA", "TreeB", "Shrub", "Tuft", "Meadow", "Barrier", "Kerb", "Flags"))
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
