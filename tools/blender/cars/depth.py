"""Parts that give the cars depth: recessed openings, lamp glass, a driver."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from kit import material


def _inside(x, z, outline):
    hit = False
    for i in range(len(outline)):
        (ax, az), (bx, bz) = outline[i - 1], outline[i]
        if (az > z) != (bz > z) and x < ax + (z - az) / (bz - az) * (bx - ax):
            hit = not hit
    return hit


def recess(body, outline, side, depth, lining, axis="y", beyond=1.2):
    """Cut ``outline`` (x, z) out of the nose (side=1) or tail (-1) and give the
    opening walls and a floor ``depth`` metres further in. With axis="x" the outline is (y, z)
    on a flank instead."""
    u, v_, d = (0, 2, 1) if axis == "y" else (1, 2, 0)

    def vec(a, b, c=0.0):
        out = Vector((0.0, 0.0, 0.0))
        out[u], out[v_], out[d] = a, b, c
        return out
    slots = [s.material.name for s in body.material_slots]
    if lining.name not in slots:
        body.data.materials.append(lining)
        slots.append(lining.name)
    dark = slots.index(lining.name)
    xs, zs = [p[0] for p in outline], [p[1] for p in outline]
    bm = bmesh.new()
    bm.from_mesh(body.data)

    def near():
        out = []
        for f in bm.faces:
            c = f.calc_center_median()
            if c[d] * side > beyond and any(
                    min(xs) - 0.12 < v.co[u] < max(xs) + 0.12
                    and min(zs) - 0.12 < v.co[v_] < max(zs) + 0.12 for v in f.verts):
                out.append(f)
        return out

    for (ax, az), (bx, bz) in zip(outline, outline[1:] + outline[:1]):
        faces = near()
        geom = list(faces) + list({e for f in faces for e in f.edges}) \
            + list({v for f in faces for v in f.verts})
        normal = vec(bz - az, ax - bx).normalized()
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=vec(ax, az), plane_no=normal)
    bm.faces.ensure_lookup_table()
    inside = [f for f in near()
              if _inside(f.calc_center_median()[u], f.calc_center_median()[v_], outline)]
    # only the outer skin: the faces closest to the viewer
    front = max(f.calc_center_median()[d] * side for f in inside)
    inside = [f for f in inside if f.calc_center_median()[d] * side > front - 0.16]
    edges = {e for f in inside for e in f.edges}
    rim = [e for e in edges if sum(1 for f in e.link_faces if f in inside) == 1]
    bmesh.ops.delete(bm, geom=inside, context="FACES_ONLY")
    rim = [e for e in rim if e.is_valid]
    walls = bmesh.ops.extrude_edge_only(bm, edges=rim)["geom"]
    moved = [g for g in walls if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=moved, vec=vec(0.0, 0.0, -side * depth))
    for f in {f for v in moved for f in v.link_faces}:
        f.material_index = dark
        f.smooth = False
    bottom = [g for g in walls if isinstance(g, bmesh.types.BMEdge)]
    for f in bmesh.ops.holes_fill(bm, edges=bottom, sides=0)["faces"]:
        f.material_index = dark
        f.smooth = False
    # Godot culls back faces: walls must look into the opening, the floor out of it
    bm.normal_update()
    mid = vec(sum(xs) / len(xs), sum(zs) / len(zs))
    for f in {f for v in moved if v.is_valid for f in v.link_faces}:
        c = f.calc_center_median()
        want = vec(0.0, 0.0, side) if all(v in moved for v in f.verts) \
            else vec(mid[u] - c[u], mid[v_] - c[v_])
        if f.normal.dot(want) < 0:
            f.normal_flip()
    loose = [e for e in bm.edges if not e.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="EDGES")
    bm.to_mesh(body.data)
    bm.free()
    body.data.update()


def glass_material(name, color, alpha):
    mat = material(name, color, 0.0, 0.03, 1.0)
    mat.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    mat.surface_render_method = "BLENDED"
    return mat


def lamp_glass(kit, housing, cover, lift=0.024):
    """A clear cover in front of the lamp housing gives the lamps depth."""
    body = kit.body
    index = [s.material.name for s in body.material_slots].index(housing)
    verts, faces, ids = [], [], {}
    normals = body.data.vertex_normals
    for poly in body.data.polygons:
        if poly.material_index != index:
            continue
        face = []
        for i in poly.vertices:
            if i not in ids:
                ids[i] = len(verts)
                verts.append(body.data.vertices[i].co + normals[i].vector * lift)
            face.append(ids[i])
        faces.append(face)
    kit.add(verts, faces, cover)


def driver(kit):
    """Seated figure with helmet, seen through the windows from the chase camera."""
    suit = material("trim_driver_suit", (0.02, 0.022, 0.03), 0.0, 0.7)
    shell = material("trim_driver_helmet", (0.75, 0.76, 0.78), 0.1, 0.18, 1.0)
    stripe = material("trim_driver_stripe", (0.75, 0.18, 0.01), 0.1, 0.25, 1.0)
    visor = material("trim_driver_visor", (0.01, 0.012, 0.016), 0.6, 0.05, 1.0)

    def ball(center, size, mat, n=20, rings=12):
        verts = []
        for j in range(rings + 1):
            a = -math.pi / 2 + math.pi * j / rings
            verts += [Vector(center) + Vector((size[0] * math.cos(a) * math.cos(i / n * math.tau),
                                               size[1] * math.cos(a) * math.sin(i / n * math.tau),
                                               size[2] * math.sin(a))) for i in range(n)]
        faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
                 for j in range(rings) for i in range(n)]
        kit.add(verts, faces, mat)

    head = Vector((0.0, 0.17, 0.925))
    ball(head, (0.122, 0.135, 0.125), shell)
    ball(head + Vector((0.0, 0.052, 0.005)), (0.108, 0.097, 0.062), visor)
    ball(head + Vector((0.0, -0.008, 0.012)), (0.030, 0.137, 0.118), stripe, 16, 14)
    ball((0.0, 0.15, 0.70), (0.215, 0.14, 0.135), suit)          # shoulders
    ball((0.0, 0.16, 0.55), (0.165, 0.13, 0.19), suit)           # chest
    ball((0.0, 0.17, 0.80), (0.062, 0.062, 0.06), suit, 16, 10)  # neck
    for sign in (1, -1):
        kit.sweep([Vector((sign * 0.19, 0.17, 0.70)), Vector((sign * 0.23, 0.36, 0.58)),
                   Vector((sign * 0.19, 0.55, 0.60)), Vector((sign * 0.15, 0.76, 0.66))],
                  suit, 0.052, 10)
        ball((sign * 0.145, 0.78, 0.665), (0.043, 0.048, 0.043), visor, 14, 10)  # gloves
