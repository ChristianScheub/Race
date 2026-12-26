#!/usr/bin/env python3
"""Coordinates in, engine screenshots out. No LLM, no hand placement. See README.md."""
import argparse, json, math, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw
import geodata as G
import meshlib, textures, world, buildings as bld
from meshlib import Mesh, g

T0 = time.time()


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", required=True, help="lat,lon where the stretch starts (driving direction)")
    p.add_argument("--end", required=True, help="lat,lon where it ends")
    p.add_argument("--out", required=True)
    p.add_argument("--cache", help="download cache (default <out>/cache)")
    p.add_argument("--assets", help="texture folder of the game (assets/tracks/alpine_pass/tex)")
    p.add_argument("--car", help="car .glb for the driver view")
    p.add_argument("--road", help="road centre lines (GeoJSON or [{pts:[[lon,lat],..]}]); default OSM Overpass")
    p.add_argument("--road-width", type=float, default=7.0)
    p.add_argument("--token-file", help="Mapillary token file (else env MAPILLARY_TOKEN)")
    p.add_argument("--photo", default="auto", help="Mapillary image id for the comparison, 'auto' or 'none'")
    p.add_argument("--pose", help="JSON {C:[E,N,z], R:[[..]x3]} with a refined pose of --photo")
    p.add_argument("--attributes", help="JSON {lod2 id: {wall_color, shutters, ...}} overriding the rules")
    p.add_argument("--godot", default=os.environ.get("GODOT", "godot"))
    p.add_argument("--view-back", type=float, default=24.0, help="driver view: metres before the middle of the stretch")
    p.add_argument("--no-render", action="store_true")
    return p.parse_args()


def roof_colour(b, dop):
    px = []
    for k, p in b["surf"]:
        if k != "R" or len(p) < 3:
            continue
        q = (p[:, :2] - (dop.x0, dop.y1)) * (5, -5)
        x0, y0 = np.floor(q.min(0)).astype(int); x1, y1 = np.ceil(q.max(0)).astype(int) + 1
        im = Image.new("1", (int(x1 - x0), int(y1 - y0)))
        ImageDraw.Draw(im).polygon([tuple(v - (x0, y0)) for v in q], fill=1)
        part = dop.d[y0:y1, x0:x1]
        px.append(part[np.array(im)[: part.shape[0], : part.shape[1]]])
    px = np.vstack(px) if px else np.zeros((0, 3))
    if len(px) < 20:
        return "#7a4a3c"
    px = px[px.sum(1) >= np.percentile(px.sum(1), 25)]
    if not px.any():
        return "#7a4a3c"
    m = np.median(px, 0) * 0.82  # aerial photos are brighter and flatter than the eye's view
    return "#%02x%02x%02x" % tuple(int(v) for v in m)


class Camera:
    """OpenSfM pose: x_cam = R (x - C), with radial distortion k1, k2 and focal f (in image widths)."""
    def __init__(self, C, R, params, width, height):
        self.C, self.R = np.array(C, float), np.array(R, float)
        self.f, self.k1, self.k2 = params
        self.w, self.h = width, height

    def project(self, pts):
        c = (pts - self.C) @ self.R.T
        z = np.maximum(c[:, 2], 0.1)
        x, y = c[:, 0] / z, c[:, 1] / z
        r2 = x * x + y * y
        k = 1 + r2 * (self.k1 + self.k2 * r2)
        return x * k * self.f, y * k * self.f, (c[:, 2] > 1) & (r2 < 4)  # units of image width


def wall_colour_from_photo(f, cam, img):
    """Median colour of the wall pixels of the photo; None if the wall is not clearly visible."""
    mid = f.o + f.t * f.width / 2
    if np.dot(cam.C[:2] - mid[:2], f.n[:2]) < 2:
        return None
    u, v = np.meshgrid(np.linspace(0.3, f.width - 0.3, 60), np.linspace(1.0, f.q[:, 1].max() * 0.75, 40))
    uv = np.stack([u.ravel(), v.ravel()], 1)
    uv = uv[bld.inside(f.q, uv)]
    pts = f.o + f.t * uv[:, :1] + np.array([0, 0, 1.0]) * uv[:, 1:]
    x, y, ok = cam.project(pts)
    W = img.shape[1]
    ix, iy = (x * W + W / 2).astype(int), (y * W + img.shape[0] / 2).astype(int)
    ok &= (ix >= 0) & (ix < W) & (iy >= 0) & (iy < img.shape[0] * 0.85)
    if ok.sum() < 300:
        return None
    px = img[iy[ok], ix[ok]].astype(float)
    r, gr, b = px.T
    lum = px.mean(1)
    px = px[(lum > 55) & (lum < 225) & ~((gr > r + 8) & (gr > b + 8))]  # no windows, sky, foliage
    if len(px) < 250:
        return None
    lum = px.mean(1)
    core = px[(lum > np.percentile(lum, 35)) & (lum < np.percentile(lum, 85))]
    m = np.clip(np.median(core, 0) * 1.1, 0, 245)
    return "#%02x%02x%02x" % tuple(int(v) for v in m)


def pick_photo(mly, road, start, end):
    """Photo taken just before the stretch, looking along it, on the road, preferably in the leaf season, then latest."""
    u = (end - start) / np.linalg.norm(end - start)
    heading = math.degrees(math.atan2(u[0], u[1])) % 360
    (la0, lo0), (la1, lo1) = G.latlon(*(start - 30)), G.latlon(*(start + 30))
    j = mly.cached("near_%.5f_%.5f.json" % (la0, lo0), "images", bbox="%f,%f,%f,%f" % (lo0, la0, lo1, la1),
                   fields="id,computed_geometry,computed_compass_angle,captured_at", limit=500)
    best = None
    for p in (j or {}).get("data", []):
        if "computed_geometry" not in p or abs((p["computed_compass_angle"] - heading + 180) % 360 - 180) > 25:
            continue
        xy = np.array(G.utm32(p["computed_geometry"]["coordinates"][1], p["computed_geometry"]["coordinates"][0]))
        if not 8 < -np.dot(xy - start, u) < 30 or road.nearest([xy])[0][0] > 5:  # drifted GPS tracks are off the road
            continue
        rank = (4 <= time.gmtime(p["captured_at"] / 1000).tm_mon <= 10, p["captured_at"])
        if best is None or rank > best[0]:
            best = (rank, p["id"])
    return best[1] if best else None


def main():
    a = args()
    out = os.path.abspath(a.out)
    cache = os.path.abspath(a.cache or out + "/cache")
    assets = os.path.abspath(a.assets or HERE + "/../../assets/tracks/alpine_pass/tex")
    scene_dir = out + "/scene"
    shutil.rmtree(scene_dir, ignore_errors=True)
    os.makedirs(scene_dir)
    ll = [tuple(float(v) for v in s.split(",")) for s in (a.start, a.end)]
    start, end = (np.array(G.utm32(*p), float) for p in ll)
    centre = (start + end) / 2
    detail_r = max(45.0, np.linalg.norm(end - start) / 2 + 35)
    far_r = detail_r + 200
    bbox = tuple(float(v) for v in np.round(np.concatenate([centre - far_r - 10, centre + far_r + 10])))
    log("tiles", G.tiles_for(bbox))
    dgm, dom, dop = G.load_rasters(cache, bbox)
    B = G.load_buildings(cache, bbox)
    lines, road_src = G.load_road(a.road, ll[0], ll[1], cache)
    road = world.Road(lines, dgm, bbox, a.road_width / 2)
    meshlib.ORIGIN[:] = (round(centre[0]), round(centre[1]), float(dgm(*centre)))
    log("data loaded: %d buildings, road from %s" % (len(B), road_src))
    drive = (end - start) / np.linalg.norm(end - start)

    # ---- map features and comparison photo
    mly = G.Mapillary(a.token_file, cache)
    feats = mly.features(tuple(np.concatenate([centre - 90, centre + 90])))
    cam = img = None
    pid = pick_photo(mly, road, start, end) if a.photo == "auto" else None if a.photo == "none" else a.photo
    if pid:
        meta, path = mly.photo(pid)
        if a.pose:
            pose = json.load(open(a.pose)); C, R, src = pose["C"], pose["R"], "refined pose file"
        else:
            lon, lat = meta["computed_geometry"]["coordinates"]
            x, y = (float(v) for v in G.utm32(lat, lon))
            C, R, src = [x, y, float(dgm(x, y)) + 1.45], G.rodrigues(meta["computed_rotation"]), "Mapillary computed pose"
        cam = Camera(C, R, meta["camera_parameters"], meta["width"], meta["height"])
        img = np.asarray(Image.open(path).convert("RGB"))
        log("comparison photo %s (%s)" % (pid, src))

    # ---- buildings
    override = json.load(open(a.attributes)) if a.attributes else {}
    masks = world.footprint_mask(B, bbox, 0)

    def blocked(b, f, u, v):
        p = f.o + f.t * u + f.n * 0.6
        if p[2] + v < float(dgm(p[0], p[1])) + 0.05:
            return True
        i, j = int(p[0] - bbox[0]), int(bbox[3] - p[1])
        return bool(masks[j, i])

    def road_side(f):
        mid = f.o + f.t * f.width / 2
        d, i = road.nearest([mid[:2]])
        to = road.p[i[0]] - mid[:2]
        return float(d[0]) if np.dot(to / (np.linalg.norm(to) + 1e-9), f.n[:2]) > 0.35 else None

    static = Mesh()
    bstats = []
    for b in B:
        if np.abs(b["c"] - centre).max() > far_r - 10:
            continue
        ground_z = b["zmin"] + 0.0
        fp = [p for k, p in b["surf"] if k == "G"]
        if fp:  # entrance level = terrain at the footprint, not the lowest cellar point
            v = np.vstack(fp)
            ground_z = float(np.median(dgm(v[:, 0], v[:, 1])))
        info = bld.house_info(b, ground_z)
        d_road = road.nearest([b["c"]])[0][0]
        detail = np.linalg.norm(b["c"] - centre) < detail_r and d_road < 40 and b["zmax"] - b["zmin"] > 3.5
        wall = None
        if detail and cam is not None:
            seen = [(f.width, c) for f in bld.wall_surfaces(b) if f.width > 4
                    for c in [wall_colour_from_photo(f, cam, img)] if c]
            wall = max(seen)[1] if seen else None
        attr = bld.attributes(b, info, roof_colour(b, dop), wall, override.get(b["id"]))
        if info["storeys"] == 1 and info["ridge"] - info["ground"] < 4.2:
            attr.update(shutters=False)
        bld.build(static, b, info, attr, detail, road_side, blocked)
        if detail:
            bstats.append({"id": b["id"], "storeys": info["storeys"], "pitch": round(info["pitch"]),
                           "wall": attr["wall_color"], "wall_from": "photo" if wall else "rule",
                           "roof": attr["roof_color"], "shutters": attr["shutters"]})
    log("buildings done, %d detailed, %d triangles" % (len(bstats), static.triangles()))

    # ---- ground, road, furniture, plants
    sides = world.pavement_sides(road, dop, B)
    world.ground(static, road, dgm, dop, centre, detail_r, far_r, sides)
    world.road_and_walks(static, road, dgm, sides)
    used = world.furniture(static, feats, road, dgm, centre, 110, sides)
    log("ground, road, %d poles/signs" % len(used))
    protos = world.prototypes()
    inst = world.vegetation(road, dgm, dom, dop, B, bbox, centre, detail_r, far_r - 20, sides)
    log("vegetation:", {k: len(v) for k, v in inst.items()})

    # ---- export
    tex = textures.polyhaven(cache, log)
    for name, seed, needles in (("leaf0", 1, False), ("leaf1", 2, False), ("needles", 3, True)):
        tex[name] = textures.leaf_cluster("%s/%s.png" % (scene_dir, name), seed, needles)
    tex["aerial"] = textures.aerial(dop, scene_dir + "/aerial.jpg")
    A = lambda n: "%s/%s" % (assets, n)
    mats = {
        "plaster": dict(albedo=A("plaster_albedo.jpg"), normal=A("plaster_normal.jpg"), tile=2.5, colorize=0.45, roughness=0.92),
        "wood": dict(albedo=A("planks_albedo.jpg"), normal=A("planks_normal.jpg"), tile=2.0, tint="#8a7460", roughness=0.8),
        "brick": dict(albedo=A("stone_albedo.jpg"), normal=A("stone_normal.jpg"), tile=1.2, tint="#b06a50", colorize=0.8, roughness=0.9),
        "stone": dict(albedo=A("concrete_albedo.jpg"), normal=A("concrete_normal.jpg"), tile=2.0, tint="#d0ccc4", roughness=0.85),
        "plinth": dict(albedo=A("stone_albedo.jpg"), normal=A("stone_normal.jpg"), tile=2.2, tint="#b0aaa0", roughness=0.9),
        "retaining": dict(albedo=A("concrete_albedo.jpg"), normal=A("concrete_normal.jpg"), tile=2.5, tint="#c4c0b8", roughness=0.9),
        "roof": dict(albedo=tex["roof_albedo"], normal=tex["roof_normal"], rough=tex["roof_rough"], tile=2.2, colorize=1.0),
        "flatroof": dict(albedo=A("concrete_albedo.jpg"), tile=4.0, roughness=0.9),
        "paint": dict(tint="#ffffff", roughness=0.6), "door": dict(albedo=A("planks_albedo.jpg"), tile=1.2, colorize=0.7, roughness=0.55),
        "glass": dict(mode="glass"),
        "zinc": dict(tint="#8d9498", roughness=0.42, metallic=0.75), "metal": dict(tint="#55585b", roughness=0.4, metallic=0.6),
        "black": dict(tint="#141414", roughness=0.5), "lamp_off": dict(tint="#2a2418", roughness=0.2),
        "lamp_red": dict(tint="#c81e14", roughness=0.3),
        "sign_red": dict(tint="#b5121b", roughness=0.35), "sign_white": dict(tint="#e8e8e6", roughness=0.35),
        "sign_blue": dict(tint="#14529b", roughness=0.35),
        "road": dict(mode="road", albedo=A("asphalt_albedo.jpg"), normal=A("asphalt_normal.jpg"),
                     rough=A("asphalt_rough.jpg"), noise=A("noise.jpg"), half=road.half,
                     shader=os.path.normpath(assets + "/../../_import/shaders/road.gdshader")),
        "pavement": dict(albedo=A("asphalt_albedo.jpg"), normal=A("asphalt_normal.jpg"), tile=2.2, tint="#d8d4ce", roughness=0.88),
        "kerb": dict(albedo=A("concrete_albedo.jpg"), normal=A("concrete_normal.jpg"), tile=1.5, tint="#e0ddd6", roughness=0.8),
        "ground": dict(mode="ground", grass=tex["grass_albedo"], grass_n=tex["grass_normal"], paved=A("asphalt_albedo.jpg")),
        "aerial": dict(albedo=tex["aerial"], tile=1.0, tint="#c8ccc0", roughness=1.0),
        "bark": dict(albedo=tex["bark_albedo"], normal=tex["bark_normal"], tile=1.0, roughness=0.95),
        "leaf0": dict(mode="leaf", albedo=tex["leaf0"]), "leaf1": dict(mode="leaf", albedo=tex["leaf1"], tint="#e8e4b0"),
        "needles": dict(mode="leaf", albedo=tex["needles"]), "tuft": dict(mode="leaf", albedo=A("tuft.png"), tint="#94b86c"),
    }
    scene = {"materials": mats, "world": static.save(scene_dir, "world"), "protos": {}, "instances": {}}
    tris = {"static": static.triangles()}
    for name, rows in inst.items():
        scene["protos"][name] = protos[name].save(scene_dir, "p_" + name)
        np.array(rows, np.float32).tofile("%s/i_%s.bin" % (scene_dir, name))
        scene["instances"][name] = "i_%s.bin" % name
        tris[name] = protos[name].triangles() * len(rows)

    # ---- cameras: driver view shortly before the middle of the stretch, in the right-hand lane
    d, i = road.nearest([centre - drive * a.view_back])
    i = int(i[0])
    head = road.dir[i] * (1 if np.dot(road.dir[i], drive) > 0 else -1)
    pos = road.p[i] + np.array([head[1], -head[0]]) * road.half / 2
    scene["driver"] = {"car": list(g([pos[0], pos[1], road.z[i] + 0.02])), "heading": [float(head[0]), 0, float(-head[1])],
                       "glb": os.path.abspath(a.car) if a.car else ""}
    scene["sky"] = tex["sky"]
    if cam is not None:
        R = cam.R
        v = lambda r: [float(r[0]), float(r[2]), float(-r[1])]
        scene["photo"] = {"pos": list(g(cam.C)), "right": v(R[0]), "up": v(-R[1]), "back": v(-R[2]),
                          "focal": cam.f, "half": 2.0, "size": [2600, 2100]}
    json.dump(scene, open(scene_dir + "/scene.json", "w"), default=float)
    total = sum(tris.values())
    log("scene triangles total %d" % total, tris)
    stats = {"triangles": tris, "buildings": bstats, "poles_signs": len(used), "road_source": road_src}
    if a.no_render:
        return
    # ---- render
    proj = out + "/godot"
    shutil.copytree(HERE + "/godot", proj, dirs_exist_ok=True)
    shutil.copy(mats["road"]["shader"], proj + "/road.gdshader")
    cmd = [a.godot, "--path", proj, "--rendering-driver", "vulkan", "--audio-driver", "Dummy", "--resolution", "320x180",
           "--", scene_dir, out]
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        cmd = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24"] + cmd
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    print("\n".join(l for l in r.stdout.splitlines() + r.stderr.splitlines() if l.startswith(("STAT", "SCRIPT", "ERROR", "  at")))[:4000])
    log("rendered")
    import compose
    creator = meta.get("creator", {}).get("username", "?") if cam is not None else None
    compose.run(out, path if cam is not None else None, cam, scene.get("photo"), creator)
    stats["runtime_s"] = round(time.time() - T0, 1)
    json.dump(stats, open(out + "/stats.json", "w"), indent=1)
    log("done:", out)


if __name__ == "__main__":
    main()
