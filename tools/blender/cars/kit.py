"""Beveled add-on parts that are fitted onto the body surface.

All parts are collected as separate objects and joined into Body at the end.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon


def material(name, color, metallic=0.0, roughness=0.5, coat=0.0):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat
    return mat


def library():
    return {
        "carbon": material("trim_carbon", (0.012, 0.012, 0.014), 0.2, 0.5),
        "black": material("trim_black", (0.003, 0.003, 0.004), 0.0, 0.8),
        "chrome": material("trim_chrome", (0.55, 0.57, 0.6), 1.0, 0.22),
        "lens": material("trim_lamp", (0.012, 0.014, 0.018), 0.0, 0.08, 1.0),
        "lens_red": material("trim_lamp_red", (0.05, 0.001, 0.002), 0.5, 0.2),
    }


class Surface:
    """Ray queries against the opaque body panels."""

    def __init__(self, body):
        skip = {i for i, m in enumerate(body.data.materials) if m.name == "glass"}
        verts = [v.co.copy() for v in body.data.vertices]
        polys = [list(p.vertices) for p in body.data.polygons if p.material_index not in skip]
        self.bvh = BVHTree.FromPolygons(verts, polys)

    def hit(self, origin, direction):
        point, normal, _, _ = self.bvh.ray_cast(Vector(origin), Vector(direction).normalized())
        if point is None:
            return None, None
        if normal.dot(Vector(direction)) > 0:
            normal = -normal
        return point, normal.normalized()

    def end(self, x, z, side):
        """Surface point seen from the nose (side=+1) or the tail (side=-1)."""
        return self.hit((x, side * 6, z), (0, -side, 0))


class Kit:
    def __init__(self, body):
        self.body = body
        self.surface = Surface(body)
        self.mats = library()
        self.objects = []

    def add(self, verts, faces, mat, bevel=0.0, smooth=True):
        bm = bmesh.new()
        ids = [bm.verts.new(v) for v in verts]
        for face in faces:
            try:
                bm.faces.new([ids[i] for i in face])
            except ValueError:
                pass
        bm.normal_update()
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel:
            edges = [e for e in bm.edges
                     if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(35)]
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, profile=0.6,
                            affect="EDGES", clamp_overlap=True)
        me = bpy.data.meshes.new("part")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        for poly in me.polygons:
            poly.use_smooth = smooth
        me.set_sharp_from_angle(angle=math.radians(40))
        ob = bpy.data.objects.new("part", me)
        bpy.context.scene.collection.objects.link(ob)
        self.objects.append(ob)
        return ob

    # -- free-standing solids ----------------------------------------------
    def box(self, center, size, mat, rot=Matrix.Identity(3), bevel=0.006):
        c = Vector(center)
        hx, hy, hz = (s / 2 for s in size)
        verts = [c + rot @ Vector((sx * hx, sy * hy, sz * hz))
                 for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4),
                 (1, 5, 7, 3)]
        return self.add(verts, faces, mat, bevel)

    def prism(self, outline, thickness, axis, at, mat, bevel=0.006):
        """Extrude a 2D outline; axis 'x' draws in (y, z), axis 'z' in (x, y)."""
        def p(uv, w):
            return Vector((w, uv[0], uv[1])) if axis == "x" else Vector((uv[0], uv[1], w))

        n = len(outline)
        verts = [p(q, at - thickness / 2) for q in outline] + \
                [p(q, at + thickness / 2) for q in outline]
        caps = tessellate_polygon([[Vector((q[0], q[1], 0)) for q in outline]])
        faces = [list(t) for t in caps] + [[i + n for i in t] for t in caps]
        faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        bm_ob = self.add(verts, faces, mat)
        bm = bmesh.new()
        bm.from_mesh(bm_ob.data)
        bmesh.ops.dissolve_limit(bm, angle_limit=0.02, verts=bm.verts, edges=bm.edges)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel:
            edges = [e for e in bm.edges
                     if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(35)]
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, profile=0.6,
                            affect="EDGES", clamp_overlap=True)
        bm.to_mesh(bm_ob.data)
        bm.free()
        for poly in bm_ob.data.polygons:
            poly.use_smooth = True
        bm_ob.data.set_sharp_from_angle(angle=math.radians(40))
        return bm_ob

    def sweep(self, points, mat, radius, n=8):
        """Round rod through 3D points, tapered at both ends."""
        verts = []
        last = len(points) - 1
        for i, p in enumerate(points):
            t = (points[min(i + 1, last)] - points[max(i - 1, 0)]).normalized()
            u = t.orthogonal().normalized() if abs(t.z) > 0.9 else t.cross(Vector((0, 0, 1))).normalized()
            v = t.cross(u)
            r = radius * (0.45 if i in (0, last) else 1.0)
            verts += [p + (u * math.cos(k / n * math.tau) + v * math.sin(k / n * math.tau)) * r
                      for k in range(n)]
        faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)
                 for i in range(last) for k in range(n)]
        faces += [tuple(range(n)), tuple(range(last * n, (last + 1) * n))]
        return self.add(verts, faces, mat)

    def lathe(self, center, axis, profile, mat, n=32, squash=1.0):
        """Revolve (along, radius) pairs around ``axis`` through ``center``."""
        c, a = Vector(center), Vector(axis).normalized()
        u = Vector((1, 0, 0)) - a * a.x
        u.normalize()
        v = a.cross(u)
        verts = []
        for along, r in profile:
            verts += [c + a * along + u * math.cos(i / n * math.tau) * r
                      + v * math.sin(i / n * math.tau) * r * squash for i in range(n)]
        faces = []
        for k in range(len(profile) - 1):
            for i in range(n):
                j = (i + 1) % n
                faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
        return self.add(verts, faces, mat)

    # -- parts that follow the surface ---------------------------------------
    def _path(self, points, side, offset, step=0.025, closed=False):
        pts = [Vector(p) for p in points]
        if closed:
            pts.append(pts[0])
        out = []
        for a, b in zip(pts, pts[1:]):
            n = max(1, int(math.ceil((b - a).length / step)))
            out += [a.lerp(b, k / n) for k in range(n)]
        if not closed:
            out.append(pts[-1])
        result = []
        for q in out:
            hit, normal = self.surface.end(q.x, q.y, side)
            if hit is not None:
                result.append((hit + normal * offset, normal))
        return result

    def bead(self, points, side, mat, width, height, offset=0.0, closed=False):
        """Rounded strip along (x, z) points on the nose or tail."""
        path = self._path(points, side, offset, closed=closed)
        profile = [(-0.5, -0.4), (-0.46, 0.55), (-0.25, 0.95), (0.0, 1.0), (0.25, 0.95),
                   (0.46, 0.55), (0.5, -0.4)]
        m, count = len(profile), len(path)
        verts = []
        for i, (p, normal) in enumerate(path):
            prev = path[(i - 1) % count][0] if closed or i else p
            nxt = path[(i + 1) % count][0] if closed or i < count - 1 else p
            tangent = (nxt - prev).normalized()
            across = normal.cross(tangent).normalized()
            verts += [p + across * u * width + normal * h * height for u, h in profile]
        faces = []
        for i in range(count if closed else count - 1):
            j = (i + 1) % count
            faces += [(i * m + k, i * m + k + 1, j * m + k + 1, j * m + k) for k in range(m - 1)]
        if not closed:
            faces += [tuple(range(m)), tuple(range((count - 1) * m, count * m))]
        return self.add(verts, faces, mat)

    def panel(self, bottom, top, side, mat, offset=0.003, nx=24, nz=10):
        """Skin between two (x, z) polylines, laid onto the nose or tail."""
        def sample(line, t):
            line = [Vector(p) for p in line]
            x0, x1 = line[0].x, line[-1].x
            x = x0 + (x1 - x0) * t
            for a, b in zip(line, line[1:]):
                if a.x <= x <= b.x or b.x <= x <= a.x:
                    return a.lerp(b, (x - a.x) / ((b.x - a.x) or 1))
            return line[-1]

        verts, ok = [], []
        for i in range(nx + 1):
            lo, hi = sample(bottom, i / nx), sample(top, i / nx)
            for k in range(nz + 1):
                q = lo.lerp(hi, k / nz)
                hit, normal = self.surface.end(q.x, q.y, side)
                ok.append(hit is not None)
                verts.append(hit + normal * offset if hit is not None else Vector())
        faces = []
        for i in range(nx):
            for k in range(nz):
                a = i * (nz + 1) + k
                quad = (a, a + nz + 1, a + nz + 2, a + 1)
                if all(ok[v] for v in quad):
                    faces.append(quad)
        ob = self.add(verts, faces, mat)
        if ob.data.polygons and sum(p.normal.y for p in ob.data.polygons) * side < 0:
            ob.data.flip_normals()
        return ob

    def finish(self):
        for o in bpy.context.scene.objects:
            o.select_set(False)
        # give new parts the body's UV layers so joining keeps them intact
        for ob in self.objects:
            for layer in self.body.data.uv_layers:
                ob.data.uv_layers.new(name=layer.name)
            ob.select_set(True)
        self.body.select_set(True)
        bpy.context.view_layer.objects.active = self.body
        bpy.ops.object.join()
        self.objects = []
