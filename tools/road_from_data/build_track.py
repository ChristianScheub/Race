"""Builds a whole drivable track from open data. One command, no hand work.

    python3 build_track.py [--config configs/b14_sulzbach.json] [--cache DIR] [--godot PATH]

Steps: prepare (download, cached) -> generate (Python) -> pack (Godot) -> check_track.py."""
import argparse, json, math, os, shutil, subprocess, sys, time

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.ops import unary_union

import geodata
import prepare
import prepare_far
from trackgen import carriageways as W
from trackgen import corners as C
from trackgen import horizon as Z
from trackgen import houses as H
from trackgen import junctions as N
from trackgen import line as L
from trackgen import road as R
from trackgen import scenery as S
from trackgen import sections as J
from trackgen import signs as G
from trackgen import terrain as T
from trackgen import tunnels as TN
from trackgen.data import Data
from trackgen.mesh import Builder, Frame, hexlin

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
HOUSE_CELL = 60.0
PLANT_CELL = 48.0
T0 = time.time()


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def generate(cfg, cache, out):
    info = prepare.prepare(cfg, cache, log)
    work = info["work"]
    data = Data(work, info["line"])
    log("data loaded: %d buildings" % len(data.buildings))
    datadir = os.path.join(HERE, "data", cfg.get("data", cfg["id"]))
    home = os.path.join(HERE, "data", cfg["id"])
    os.makedirs(home, exist_ok=True)
    joints, neighbour = [], None
    if cfg.get("joins_end"):
        other = load_other(cfg["joins_end"])
        neighbour = J.read(os.path.join(HERE, "data", other.get("data", other["id"])))
        if neighbour is None:
            raise SystemExit("build %s first: its joint.json is what this section is pinned to" % other["id"])
        joints.append(J.Joint(neighbour["start"], 1))
    measured_attr = {}
    if os.path.exists(datadir + "/attributes.json"):
        raw = json.load(open(datadir + "/attributes.json"))
        raw = raw.get("buildings", raw) if isinstance(raw, dict) else raw
        measured_attr = raw if isinstance(raw, dict) else {r["id"]: r for r in raw}

    # --- line
    houses = []
    tree = L.cKDTree(data.raw_line)
    for b in data.buildings:
        d, _ = tree.query(b["c"])
        if d < 300:
            h = H.House(b, data.dgm, measured_attr.get(b["id"]))
            if h.footprint.area > 6 and h.walls:
                houses.append(h)
    segs = info["segments"]
    # with two carriageways nothing stands in the way: what the data calls a house there is a bridge
    plain = L.resample(data.raw_line, L.STEP)
    plain = L.Line(plain, np.zeros(len(plain)), np.zeros(len(plain), bool))
    wide = W.Ways(plain, segs, cfg["ref"], R.polyline_utm, prepare.one_way).mask
    near_union = unary_union([h.footprint for h in houses
                              if tree.query(h.c)[0] < 60 and not wide[plain.tree.query(h.c[:2])[1]]])
    shapely.prepare(near_union)
    raw, corners = C.find(data.raw_line, segs)
    xy = L.plan(raw, near_union, R.TOWN_BARRIER + 0.45)
    for corner in corners:
        xy = L.resample(C.splice(xy, corner, raw), L.STEP)
    log("%d sharp corners" % len(corners))
    begin = None
    if cfg.get("starts_at"):
        other = load_other(cfg["starts_at"])
        neighbour = J.read(os.path.join(HERE, "data", other.get("data", other["id"])))
        if neighbour is None:
            raise SystemExit("build %s first: its joint.json is what this section is pinned to" % other["id"])
        begin = J.Joint(neighbour["end"], -1)
        joints.append(begin)
        xy = L.resample(J.pin_start(xy, begin), L.STEP)
        xy[0] = begin.p
    end = joints[0] if cfg.get("joins_end") else None
    if end:
        xy = L.resample(J.pin_plan(xy, end), L.STEP)
        xy[-1] = end.p
    probe = L.Line(xy, np.zeros(len(xy)), np.zeros(len(xy), bool))
    ways = W.Ways(probe, segs, cfg["ref"], R.polyline_utm, prepare.one_way)
    first = R.Network(segs, probe, data.dgm, ways.used)
    portals = TN.find(xy, probe.s, first.known_tunnels, data.dgm)
    z, bridge = L.profile(xy, data.dgm, first.known_bridges, portals)
    if end:
        z = J.pin_profile(xy, z, end)
    if begin:
        z = J.pin_profile_start(xy, z, begin)
    under = TN.mask(len(xy), portals)
    line = L.Line(xy, z, bridge & ~under, under)
    if begin:
        w = np.clip(1.0 - line.s / 100.0, 0, 1)
        line.bank = line.bank * (1 - w) + begin.bank * w
        line.dir[0], line.right[0] = begin.d, np.array([begin.d[1], -begin.d[0]])
    if end:
        w = np.clip((line.s - (line.s[-1] - 100.0)) / 100.0, 0, 1)
        line.bank = line.bank * (1 - w) + end.bank * w
        line.dir[-1], line.right[-1] = end.d, end.r
    ways.settle(line, data.dgm)
    line.high = line.bridge & (line.z - data.dgm(line.xy[:, 0], line.xy[:, 1]) > 3.0)
    net = R.Network(segs, line, data.dgm, ways.used, ways)
    net.add(ways.tails())
    log("%d tunnels, two carriageways on %.2f km" % (len(portals), ways.mask.sum() * L.STEP / 1000))
    log("line %.2f km, %d side roads, %d crossings above" % (line.s[-1] / 1000, len(net.sides), len(net.over)))

    mid = line.xy.mean(0)
    frame = Frame(*neighbour["frame"]) if neighbour else Frame(round(mid[0], -1), round(mid[1], -1), math.floor(line.z.min()))
    m = Builder(frame)
    town = R.towns(line, data.buildings) & ~ways.mask & ~line.tunnel
    start_s = cfg["start_line_m"]
    finish_s = line.s[-1] - cfg["finish_before_end_m"]

    # --- road
    near_house = np.zeros(len(line), bool)
    dots = cKDTree(np.array([h.c[:2] for h in houses]))
    near_house[[i for i, x in enumerate(dots.query_ball_point(line.xy, 18.0)) if x]] = True
    layouts = [N.corner_layout(line, c) for c in corners]
    widen = np.zeros(len(line))
    for lay in layouts:
        widen = np.maximum(widen, np.clip(1.0 - (np.abs(line.s - lay["s"]) - 20.0) / 15.0, 0, 1))
        for side in net.sides:  # the crossing road goes on as wide as ours
            if side["class"] in ("primary", "secondary") and np.linalg.norm(side["xy"] - lay["node"], axis=1).min() < 12:
                rel = side["xy"][len(side["xy"]) // 2] - lay["node"]
                if float(rel @ -lay["v"]) > 0.7 * np.linalg.norm(rel):
                    side["width"] = 11.0
    for lay in layouts:
        N.open_slip(line, net, lay)
    stations = forecourts(cfg, cache, line, net, town)
    # the model stands where the open data knows a station: buildings in its place make way
    slabs = [shapely.Polygon([st["at"] + st["axis"] * u + st["across"] * v
                              for u, v in ((-10, -8.5), (10, -8.5), (10, 8.5), (-10, 8.5))]) for st in stations]
    houses = [h for h in houses if not any(h.footprint.intersection(slab).area > 8 for slab in slabs)]
    surf = R.Surfaces(line, net, town, m, cfg, R.rails(line, town, data.dgm), near_house, widen, ways)
    tunnels = TN.Tunnels(line, portals, surf.half, ways)
    start_s = open_start(data, line, start_s)
    if cfg.get("joins_start"):
        joints.append(J.Joint(J.record(line, surf, 0), -1))
    # the section after this one is pinned to our last sample: we keep nothing beyond it
    after = cfg.get("joins_next")
    if after and os.path.exists("%s/configs/%s.json" % (HERE, after)):
        joints.append(J.Joint(J.record(line, surf, len(line) - 1), 1))
    surf.joints = joints
    if begin:
        w = np.clip(1.0 - (line.s - 20.0) / 100.0, 0, 1)
        surf.edge = surf.edge * (1 - w) + begin.edge * w
        surf.barrier = surf.barrier * (1 - w) + begin.barrier * w
    if end:
        w = np.clip((line.s - (line.s[-1] - 120.0)) / 100.0, 0, 1)
        surf.edge = surf.edge * (1 - w) + end.edge * w
        surf.barrier = surf.barrier * (1 - w) + end.barrier * w
    surf.marks = (start_s, finish_s)
    surf.build()
    ways.build(m, data.dgm)
    tunnels.build(m)
    surf.build_sides()
    for lay in layouts:
        N.through_road(m, line, surf, lay)
    isles = N.islands(m, line, surf, segs)
    for lay in layouts:
        isles += N.wedges(m, line, surf, lay)
    lines_painted = N.yield_lines(m, line, surf)
    log("junctions: %d islands, %d yield lines" % (len(isles), lines_painted))
    bridges = surf.build_bridges(data.dgm)
    over = surf.build_overpasses(data.dgm)
    gantries(m, line, surf, (start_s, finish_s))
    surf.corner_s = [lay["s"] for lay in layouts]
    log("road built: %d bridges, %d overpasses, %.0f%% built-up" % (bridges, over, town.mean() * 100))

    # --- houses
    footprints = [h.footprint for h in houses]
    strtree = shapely.STRtree(footprints)
    union = unary_union(footprints)
    shapely.prepare(union)
    ground_tris, ground_holes, ground = T.build(line, surf, data, m, union, joints, tunnels)
    log("terrain %d triangles" % ground_tris)
    far = prepare_far.prepare_far(cfg, cache, info["line"], log)
    log("horizon %d triangles" % Z.build(line, far["work"], m, J.other_lines(home)))
    wall_gaps = 0
    stats = {"near": 0, "mid": 0, "dist": 0, "dropped": 0}
    side_lines = [shapely.LineString(s["xy"]) for s in net.sides] + [shapely.LineString(line.xy)]
    side_tree = shapely.STRtree(side_lines)
    race = shapely.LineString(line.xy)
    built = []
    for h in houses:
        dist = race.distance(h.footprint)
        if dist > 280 or not J.owned(joints, h.c[:2])[0]:
            continue
        # nothing may stand in the corridor
        i, s, lat = line.project(np.array(h.footprint.centroid.coords))
        if dist < surf.barrier[i[0]] - 0.05 and -5 < s[0] < line.s[-1] + 5 and not line.tunnel[i[0]]:
            stats["dropped"] += 1
            continue
        built.append(h)
        h.settle(ground)
        for w in h.walls:
            if "ground" in w:
                wall_gaps += int((w["ground"][1] < 0.45).sum())
        cell = int(min(max(s[0], 0), line.s[-1]) // HOUSE_CELL)
        chunk = R.chunk_of((cell + 0.5) * HOUSE_CELL)

        def blocked(hh, w, u, v):
            p = w["o"] + w["t"] * u + w["n"] * 0.35
            pt = shapely.Point(p[0], p[1])
            for k in strtree.query(pt, predicate="intersects"):
                other = houses[k]
                if other is not hh and other.b["zmax"] > w["o"][2] + v:
                    return True
            return False

        # the wall that looks at the nearest road gets the door
        street, best = -1, 1e9
        for k, w in enumerate(h.walls):
            if w["width"] < 3 or w["o"][2] > h.ground + 1.0:
                continue
            c = w["o"] + w["t"] * w["width"] / 2
            pt = shapely.Point(c[0], c[1])
            road = side_lines[side_tree.nearest(pt)]
            q = np.array(shapely.shortest_line(pt, road).coords[-1])
            to = q - c[:2]
            d = np.linalg.norm(to)
            score = d - 6.0 * float(np.dot(to / (d + 1e-9), w["n"][:2]))
            if score < best:
                street, best = k, score
        if dist <= 40:
            H.build(m, chunk, "near_%d" % cell, h, 0, data.dop, street, blocked)
            H.build(m, chunk, "mid_%d" % cell, h, 1, data.dop, street, blocked)
            H.build(m, chunk, "far_%d" % cell, h, 2, data.dop, street, blocked)
            stats["near"] += 1
        elif dist <= 100:
            H.build(m, chunk, "near_%d" % cell, h, 1, data.dop, street, blocked)
            H.build(m, chunk, "mid_%d" % cell, h, 1, data.dop, street, blocked)
            H.build(m, chunk, "far_%d" % cell, h, 2, data.dop, street, blocked)
            stats["mid"] += 1
        else:
            H.build(m, chunk, "dist_%d" % cell, h, 2, data.dop, street, blocked)
            stats["dist"] += 1
    log("houses", stats)


    sc = S.Scenery(line, surf, data, built, union, m, ground)
    sc.start_s = start_s
    sc.crown_gap = cfg.get("crown_gap", 1.0)
    lines = []  # the sections of the route in driving order, for distances on direction signs
    for name in ("b14_mainhardt", "b14_sulzbach", "b14_winnenden"):
        path = os.path.join(HERE, "data", name, "line.json")
        lines.append(line.xy if name == cfg["id"] else np.array(json.load(open(path))) if os.path.exists(path) else None)
    sc.towns = G.Towns(prepare.places(cfg, cache, cfg["release"]), [x for x in lines if x is not None])
    sc.islands = isles
    sc.stations, sc.corners = stations, layouts
    sc.vegetation()
    sc.road_furniture(S.load_measured(datadir))
    sc.parked_cars()
    sc.junction_furniture()
    if ways.mask.any():
        ways.furnish(sc)
    sc.items = tunnels.clear(sc.items)
    if joints and sc.items:
        keep = J.owned(joints, np.array([(it[1], it[2]) for it in sc.items]))
        sc.items = [it for it, k in zip(sc.items, keep) if k]
    sc.items = [it + (pitch_of(it, line, ground),) for it in sc.items]
    garden_walls(m, line, frame, sc.walls)
    kinds = {}
    for it in sc.items:
        kinds[it[0]] = kinds.get(it[0], 0) + 1
    log("instances", kinds)

    json.dump({"frame": frame.o.tolist(), "start": J.record(line, surf, 0), "end": J.record(line, surf, len(line) - 1)},
              open(home + "/joint.json", "w"), indent=1)
    json.dump([[round(float(v), 1) for v in p] for p in line.xy[::10]], open(home + "/line.json", "w"))
    write_track_json(cfg, line, frame, start_s, finish_s, tunnels)
    export(cfg, out, line, frame, m, sc.items, surf, sc.texts)
    json.dump({"houses": stats, "instances": kinds, "bridges": bridges, "overpasses": over,
               "length_m": float(line.s[-1]), "race_m": float(finish_s - start_s),
               "built_up_share": float(town.mean())}, open(out + "/stats.json", "w"), indent=1)
    check_input(out, line, surf, built, sc.items, frame, start_s, finish_s, ground_holes, wall_gaps,
                W.against(line, segs, R.polyline_utm, prepare.one_way), data.dgm(line.xy[:, 0], line.xy[:, 1]), ways.mask)
    log("generated %d triangles" % m.triangles())


def write_scenes(cfg):
    """The scene of a race over this section: the shared streaming script with its sections."""
    folder = "res://assets/tracks/" + cfg["id"]
    names = [cfg["id"]]
    if cfg.get("joins_end"):
        names.append(cfg["joins_end"])
    if cfg.get("starts_at"):
        names.insert(0, cfg["starts_at"])
    if cfg.get("joins_next") and os.path.exists("%s/assets/tracks/%s/base.scn" % (REPO, cfg["joins_next"])):
        names.append(cfg["joins_next"])
    if cfg.get("joins_start") and os.path.exists("%s/assets/tracks/%s/base.scn" % (REPO, cfg["joins_start"])):
        names.insert(0, cfg["joins_start"])
    track = json.load(open("%s/data/tracks/%s.json" % (REPO, cfg["id"])))
    os.makedirs("%s/assets/tracks/%s" % (REPO, cfg["id"]), exist_ok=True)
    sections = ", ".join('"res://assets/tracks/%s"' % n for n in names)
    with open("%s/assets/tracks/%s/%s.tscn" % (REPO, cfg["id"], cfg["id"]), "w") as f:
        f.write('[gd_scene format=3]\n\n[ext_resource type="Script" path="res://assets/tracks/b14_sulzbach/streamed_track.gd" '
                'id="1"]\n\n[node name="Track" type="Node3D"]\nscript = ExtResource("1")\n'
                'sections = Array[String]([%s])\nstart_at = Vector3(%s)\n'
                % (sections, ", ".join(str(v) for v in track["start_grid"][0]["pos"])))
    with open("%s/assets/tracks/%s/%s_env.tscn" % (REPO, cfg["id"], cfg["id"]), "w") as f:
        f.write('[gd_scene format=3]\n\n[ext_resource type="Script" path="res://assets/tracks/b14_sulzbach/lighting.gd" '
                'id="1"]\n\n[node name="Lighting" type="Node3D"]\nscript = ExtResource("1")\n')


def load_other(track):
    return prepare.load_config("%s/configs/%s.json" % (HERE, track))


def forecourts(cfg, cache, line, net, town):
    """Petrol stations beside this road: a levelled forecourt with two drives, added to the road net
    like side roads so that ground, kerb and pavement make room for it."""
    found = []
    pts = np.array(prepare.petrol_stations(cfg, cache, cfg["release"]))
    if not len(pts):
        return found
    i, s, lat = line.project(pts)
    for p, k, ss, off in sorted(zip(pts.tolist(), i, s, lat), key=lambda q: q[2]):
        p = np.array(p)
        if not 40 < ss < line.s[-1] - 40 or abs(off) > 45 or line.bridge[k] or any(abs(ss - f["s"]) < 60 for f in found):
            continue
        side = 1.0 if off >= 0 else -1.0
        edge = (R.TOWN_EDGE if town[k] else R.RURAL_EDGE)
        # slide back along the road until the forecourt is clear of every part of it (a corner may be near)
        for shift in range(0, -90, -10):
            k2 = int(np.clip(np.searchsorted(line.s, ss + shift), 0, len(line) - 1))
            axis, across = line.dir[k2], line.right[k2] * side
            centre = line.xy[k2] + across * (edge + 10.3)
            grid = np.array([centre + axis * a + across * b for a in (-14, -7, 0, 7, 14) for b in (-10, 0, 10)])
            j, _, lat = line.project(grid)
            straight = abs(float(line.dir[max(k2 - 6, 0)] @ line.right[min(k2 + 6, len(line) - 1)])) < 0.15
            if straight and (np.abs(lat) > edge - 0.5).all():
                break
        k, ss = k2, float(line.s[k2])
        z = float(line.z[k])

        def pave(a, b, width):
            n = max(int(np.linalg.norm(b - a) / 3.0), 2)
            xy = a + (b - a) * np.linspace(0, 1, n)[:, None]
            net.sides.append({"xy": xy, "z": np.full(n, z), "width": width, "unpaved": False, "class": "forecourt"})

        pave(centre - axis * 13.5, centre + axis * 13.5, 20.4)
        for end in (-9.0, 9.0):  # in and out
            pave(line.xy[k] + across * 5.2 + axis * end, line.xy[k] + across * (edge + 1.0) + axis * end, 7.0)
        found.append({"s": float(ss), "at": centre, "axis": axis, "across": across, "z": z})
    if found:
        net.tree_pts = np.concatenate([s["xy"] for s in net.sides])
        net.tree_z = np.concatenate([s["z"] for s in net.sides])
        net.tree = cKDTree(net.tree_pts)
    return found


def open_start(data, line, wanted):
    """The first place from `wanted` on, within 300 m, where no wood darkens the start grid."""
    best = None
    for s in np.arange(wanted, wanted + 301.0, 20.0):
        i = np.nonzero((line.s > s - 45) & (line.s < s + 25))[0]
        pts = np.concatenate([line.xy[i] + line.right[i] * off for off in (-16, -11, -8, 8, 11, 16)])
        cover = float((data.dom(pts[:, 0], pts[:, 1]) - data.dgm(pts[:, 0], pts[:, 1]) > 4.0).mean())
        if cover < 0.15:
            return float(s)
        if best is None or cover < best[0]:
            best = (cover, float(s))
    return best[1]


def pitch_of(item, line, ground):
    """Rails, fences and hedges follow the slope: radians, positive = the heading end higher."""
    kind, x, y, _, yaw, scale = item[:6]
    if kind not in ("guard_rail", "fence", "hedge"):
        return 0.0
    d = np.array([-math.sin(yaw), math.cos(yaw)]) * 2.0
    if kind == "guard_rail":
        _, s, lat = line.project(np.array([(x, y) - d, (x, y) + d]))
        rise = float(line.height(s[1], lat[1]) - line.height(s[0], lat[0]))
    else:
        rise = ground(x + d[0], y + d[1]) - ground(x - d[0], y - d[1])
    return float(np.clip(math.atan2(rise, 4.0), -0.3, 0.3))


def garden_walls(m, line, frame, walls):
    """Low walls of stone, plaster or concrete along properties."""
    looks = [("stone", "#9d9282"), ("plaster", "#d8d2c4"), ("concrete", "#aaa8a0"), ("stone", "#8a7f70"),
             ("brick", "#8f5a47")]
    for a, b, z, height, stretch in walls:
        slot, colour = looks[stretch % len(looks)]
        mid, half = (a + b) / 2, (b - a) / 2
        across = np.array([half[1], -half[0]])
        across = across / (np.linalg.norm(across) + 1e-9) * 0.12
        _, s, _ = line.project(mid)
        cell = int(min(max(s[0], 0), line.s[-1]) // HOUSE_CELL)
        chunk = R.chunk_of((cell + 0.5) * HOUSE_CELL)
        m.box(chunk, "props", slot, (*mid, z + height / 2), (*half, 0), (*across, 0), (0, 0, height / 2),
              (stretch % 10 / 10.0, height / 2), hexlin(colour), skip=("-z",))
        m.box(chunk, "props", "concrete", (*mid, z + height + 0.04), (*half, 0), (*(across * 1.35), 0), (0, 0, 0.04),
              (0, height), hexlin("#b4b1a8"), skip=("-z",))


def gantries(m, line, surf, marks):
    """Start and finish: two posts and a beam outside the corridor."""
    steel = R.METAL_COL * 0.6
    for s in marks:
        k = int(np.searchsorted(line.s, s))
        c = R.chunk_of(s)
        across, along = np.array([*line.right[k], 0]), np.array([*line.dir[k], 0])
        half = surf.barrier[k] + 0.6
        for side in (-1, 1):
            p = line.at(k, side * half, 3.0)
            m.box(c, "road", "metal", p, across * 0.18, along * 0.18, (0, 0, 3.0), (0, 3), steel)
        top = line.at(k, 0.0, 6.2)
        m.box(c, "road", "metal", top, across * (half + 0.18), along * 0.22, (0, 0, 0.35), (0, 6), steel)
        for n in range(-6, 6):
            for row in (0, 1):
                col = (0.75, 0.75, 0.75) if (n + row) % 2 == 0 else (0.02, 0.02, 0.02)
                centre = top + across * (n + 0.5) * 0.45 - along * 0.23 + (0, 0, 0.15 - row * 0.3)
                q = [centre - across * 0.225 - (0, 0, 0.15), centre + across * 0.225 - (0, 0, 0.15),
                     centre + across * 0.225 + (0, 0, 0.15), centre - across * 0.225 + (0, 0, 0.15)]
                m.quad(c, "road", "metal", q, -along, [(0, 0), (1, 0), (1, 1), (0, 1)], (0, 6), col)


def write_track_json(cfg, line, frame, start_s, finish_s, tunnels):
    s = np.arange(0, line.s[-1], 5.0)
    xy = np.stack([np.interp(s, line.s, line.xy[:, i]) for i in (0, 1)], 1)
    pts = frame.g(np.column_stack([xy, np.interp(s, line.s, line.z)]))
    first, last = int(round(start_s / 5)), int(round(finish_s / 5))
    if cfg.get("joins_end"):
        # the race runs over the joint: finish 150 m into the next section, roll out behind it
        ahead = json.load(open("%s/data/tracks/%s.json" % (REPO, cfg["joins_end"])))["centerline"][:130]
        keep = pts[np.linalg.norm(pts - np.array(ahead[0]), axis=1) > 2.5]
        pts = np.concatenate([keep, ahead])
        last = len(keep) + 30
    checkpoints = list(range(first, last, 80)) + [last]
    if last - checkpoints[-2] < 20:
        del checkpoints[-2]
    grid = []
    for k in range(8):
        at = first * 5.0 - 7.0 - 6.5 * k
        i = int(np.searchsorted(line.s, at))
        side = -1 if k % 2 == 0 else 1
        p = frame.g(line.at(i, side * 2.4, 0.4))
        yaw = math.degrees(S.heading_yaw(line.dir[i]))
        grid.append({"pos": [round(float(v), 3) for v in p], "yaw_deg": round(yaw, 2)})
    track = {"id": cfg["id"], "name": cfg["name"], "type": "sprint",
             "model": "res://assets/tracks/%s/%s.tscn" % (cfg["id"], cfg["id"]), "environment": "day",
             "length_m": int(round((last - first) * 5, -1)), "road_width_m": cfg["road_width_m"],
             "centerline": [[round(float(v), 3) for v in p] for p in pts], "checkpoints": checkpoints,
             "start_grid": grid, "kit": "open_road"}
    under = tunnels.for_game(lambda s: min(int(round(s / 5)), len(pts) - 1))
    if under:
        track["tunnels"] = under
    with open("%s/data/tracks/%s.json" % (REPO, cfg["id"]), "w") as f:
        json.dump(track, f, ensure_ascii=False, separators=(",", ":"))


def export(cfg, out, line, frame, m, items, surf, texts):
    """One binary per chunk for the Godot packer: indexed vertices, collision faces, instances."""
    shutil.rmtree(out + "/chunks", ignore_errors=True)
    os.makedirs(out + "/chunks")
    n_chunks = R.chunk_of(line.s[-1]) + 1
    chunks = []
    for c in range(n_chunks):
        a, b = c * R.CHUNK_M, min((c + 1) * R.CHUNK_M, line.s[-1])
        origin = frame.g(line.at(int(np.searchsorted(line.s, a)), 0.0))
        chunks.append({"id": c, "s0": a, "s1": b, "origin": np.round(origin).tolist(), "nodes": {},
                       "instances": [], "collision": None})
    blobs = [bytearray() for _ in chunks]

    def put(c, arr):
        off = len(blobs[c])
        blobs[c] += arr.tobytes()
        return off

    collide = [[] for _ in chunks]
    # far houses need few materials, which saves draw calls: the colour is in the vertices anyway
    merged = {}
    horizon = []
    for (c, node, slot), lists in list(m.parts.items()):
        if c < 0:
            horizon.append((node, slot, np.concatenate(lists)))
            del m.parts[(c, node, slot)]
    for (c, node, slot), lists in m.parts.items():
        level = node.split("_")[0]
        if level == "mid":
            slot = {"stone": "plaster", "brick": "plaster", "timber": "plaster", "cladding": "plaster",
                    "concrete": "plaster", "metal": "plaster", "roof_flat": "roof_tile", "door": "frame"}.get(slot, slot)
        elif level in ("far", "dist"):
            slot = "roof_tile" if slot.startswith("roof") else "plaster"
        merged.setdefault((c, node, slot), []).extend(lists)
    for (c, node, slot), lists in sorted(merged.items()):
        c = min(c, n_chunks - 1)
        v = np.concatenate(lists)
        v = v.copy()
        v[:, :3] -= np.array(chunks[c]["origin"], np.float32)
        if node == "road" or node.startswith("tunnel"):
            collide[c].append(v[:, :3].copy())
        rows = np.ascontiguousarray(v).view(np.dtype((np.void, 14 * 4)))
        uniq, first, inverse = np.unique(rows.ravel(), return_index=True, return_inverse=True)
        verts = v[first]
        index = inverse.astype(np.int32).reshape(-1, 3)
        index = index[(index[:, 0] != index[:, 1]) & (index[:, 1] != index[:, 2]) & (index[:, 0] != index[:, 2])]
        chunks[c]["nodes"].setdefault(node, []).append(
            {"slot": slot, "vertices": len(verts), "v_off": put(c, verts), "indices": index.size,
             "i_off": put(c, np.ascontiguousarray(index))})
    for c, faces in enumerate(collide):
        if faces:
            f = np.concatenate(faces)
            chunks[c]["collision"] = {"vertices": len(f), "off": put(c, np.ascontiguousarray(f))}
    # instances in spatial cells
    cells = {}
    for it in items:
        cells.setdefault((it[0], int(it[1] // PLANT_CELL), int(it[2] // PLANT_CELL)), []).append(it)
    centres = np.array([((k[1] + 0.5) * PLANT_CELL, (k[2] + 0.5) * PLANT_CELL) for k in cells])
    _, s, _ = line.project(centres)
    for (key, its), sc in zip(cells.items(), s):
        c = min(R.chunk_of(min(max(sc, 0), line.s[-1])), n_chunks - 1)
        arr = np.array([it[1:] for it in its], np.float64)
        pos = frame.g(arr[:, :3]) - np.array(chunks[c]["origin"])
        rec = np.column_stack([pos, arr[:, 3:]]).astype(np.float32)  # x y z yaw scale r g b
        group = {"kind": key[0], "count": len(its), "off": put(c, np.ascontiguousarray(rec))}
        if key[0].startswith("sign") or key[0] in ("mark_arrow", "petrol_station"):
            group["texts"] = [texts.get((it[0], round(float(it[1]), 2), round(float(it[2]), 2)), "") for it in its]
        chunks[c]["instances"].append(group)
    for c, chunk in enumerate(chunks):
        open("%s/chunks/%03d.bin" % (out, c), "wb").write(bytes(blobs[c]))
    far = {"id": -1, "origin": [0, 0, 0], "nodes": {}, "instances": [], "collision": None}
    blob = bytearray()
    for node, slot, v in horizon:
        uniq, first, inverse = np.unique(np.ascontiguousarray(v).view(np.dtype((np.void, 56))).ravel(),
                                         return_index=True, return_inverse=True)
        verts, index = v[first], inverse.astype(np.int32)
        entry = {"slot": slot, "vertices": len(verts), "v_off": len(blob), "indices": index.size}
        blob += verts.tobytes()
        entry["i_off"] = len(blob)
        blob += index.tobytes()
        far["nodes"].setdefault(node, []).append(entry)
    open(out + "/chunks/horizon.bin", "wb").write(bytes(blob))
    walls = []
    for a, b, half in surf.barriers():
        ga, gb = frame.g(a), frame.g(b)
        walls.append([*ga.tolist(), *gb.tolist(), half])
    json.dump({"chunks": chunks, "horizon": far, "walls": walls, "chunk_m": R.CHUNK_M}, open(out + "/index.json", "w"))


def check_input(out, line, surf, built, items, frame, start_s, finish_s, ground_holes, wall_gaps, ways_against, ground_z,
                twin):
    """What check_track.py needs beside the packed scenes."""
    import pickle
    pickle.dump({"xy": line.xy, "z": line.z, "s": line.s, "bank": line.bank, "bridge": line.bridge, "tunnel": line.tunnel,
                 "against": ways_against, "ground": ground_z, "twin": twin,
                 "curvature": line.curvature, "barrier": surf.barrier, "town": surf.town, "origin": frame.o,
                 "footprints": [(h.footprint, h.ground, min(float(w["o"][2]) for w in h.walls), h.kind) for h in built],
                 "items": items, "marks": (start_s, finish_s), "corners": [c for c in surf.corner_s], "ground_holes": ground_holes, "wall_gaps": wall_gaps,
                 "sides": len(surf.net.sides)}, open(out + "/check.pkl", "wb"), protocol=4)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default=HERE + "/configs/b14_sulzbach.json")
    p.add_argument("--cache", default=os.path.expanduser("~/.cache/road_from_data"))
    p.add_argument("--godot", default=os.environ.get("GODOT", "godot"))
    p.add_argument("--no-pack", action="store_true")
    p.add_argument("--no-check", action="store_true")
    a = p.parse_args()
    cfg = prepare.load_config(a.config)
    out = os.path.join(a.cache, cfg["id"], "build")
    os.makedirs(out, exist_ok=True)
    generate(cfg, a.cache, out)
    if a.no_pack:
        return
    write_scenes(cfg)
    r = subprocess.run([a.godot, "--headless", "--path", REPO, "--script", "res://tools/road_from_data/godot_pack/pack.gd",
                        "--", out, "res://assets/tracks/" + cfg["id"]])
    if r.returncode:
        sys.exit("packing failed")
    log("packed")
    if not a.no_check:
        sys.exit(subprocess.run([sys.executable, HERE + "/check_track.py", "--build", out, "--id", cfg["id"],
                                 "--godot", a.godot]).returncode)


if __name__ == "__main__":
    main()
