"""Quality checks of a built track, without looking at it.

    python3 check_track.py --build ~/.cache/road_from_data/b14_sulzbach/build --id b14_sulzbach

Exit code 1 when a check fails. The report is written to <build>/report.json."""
import argparse, json, os, pickle, subprocess, sys

import numpy as np
import shapely

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
MAX_SLOPE = 0.12
MIN_RADIUS_M = 18.0
MAX_BANK = 0.045
SIZE_BUDGET_MB = 200.0
TREES = ("tree_broad", "tree_conifer", "bush", "hedge")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", required=True)
    p.add_argument("--id", default="b14_sulzbach")
    p.add_argument("--godot", default=os.environ.get("GODOT", "godot"))
    a = p.parse_args()
    d = pickle.load(open(a.build + "/check.pkl", "rb"))
    failed, report = [], {}

    def check(name, ok, value):
        report[name] = value
        print("%-4s %-34s %s" % ("ok" if ok else "FAIL", name, value))
        if not ok:
            failed.append(name)

    xy, z, s = d["xy"], d["z"], d["s"]
    # slope over 10 m and plan radius over 16 m
    k = int(round(10 / (s[1] - s[0])))
    slope = np.abs(z[k:] - z[:-k]) / (s[k:] - s[:-k])
    check("slope max (<= %.0f %%)" % (MAX_SLOPE * 100), slope.max() <= MAX_SLOPE, round(float(slope.max()), 4))
    radius = 1.0 / np.maximum(np.abs(d["curvature"]), 1e-6)
    inner = (s > 20) & (s < s[-1] - 20)
    plain = np.ones(len(s), bool)  # the sharp corners are meant to be sharp
    for at in d["corners"]:
        plain &= np.abs(s - at) > 40
        check("corner radius at %.0f m (15 to 30)" % at, 15 <= (1.0 / np.abs(d["curvature"])[np.abs(s - at) < 20]).min() <= 30,
              round(float((1.0 / np.maximum(np.abs(d["curvature"])[np.abs(s - at) < 20], 1e-6)).min()), 1))
    inner &= plain
    check("radius min (>= %.0f m)" % MIN_RADIUS_M, radius[inner].min() >= MIN_RADIUS_M, round(float(radius[inner].min()), 1))
    from trackgen.line import local_radius
    sharp = local_radius(xy)[plain[:len(local_radius(xy))]]
    check("sharpest kink (>= 22 m)", sharp.min() >= 22.0, round(float(sharp.min()), 1))
    check("cross slope max", np.abs(d["bank"]).max() <= MAX_BANK, round(float(np.abs(d["bank"]).max()), 4))

    # two carriageways, tunnels and long bridges
    check("m on the oncoming carriageway (<= 20)", len(d["against"]) * 4 <= 20, [len(d["against"]) * 4, d["against"][:3].round().tolist()])
    under, deck = d["tunnel"], d["bridge"]
    if under.any():
        inside_slope = np.abs(np.gradient(z) / np.gradient(s))[under].max()
        check("slope in tunnels (<= 5.5 %)", inside_slope <= 0.055, round(float(inside_slope), 4))
        bend = np.abs(np.diff(z, 2)) / (s[1] - s[0]) ** 2  # 1 / vertical radius
        ends = np.flatnonzero(np.diff(under.astype(int)))
        kink = max(float(bend[max(e - 20, 0):e + 20].max()) for e in ends) if len(ends) else 0.0
        check("vertical radius at portals, m (>= 700)", kink <= 1 / 700, round(1 / max(kink, 1e-6)))
        gate = [float((d["ground"] - z)[max(e - 6, 0):e + 7].max()) for e in ends]
        check("the hill begins at each portal (>= 4 m)", all(g >= 4.0 for g in gate), [round(g, 1) for g in gate])
    sag = 0.0
    edge = np.flatnonzero(np.diff(np.concatenate([[0], deck.astype(int), [0]])))
    for a, b in zip(edge[::2], edge[1::2] - 1):  # a long bridge never hangs far below the line between its ends
        if s[b] - s[a] > 120:
            sag = max(sag, float((np.interp(s[a:b], [s[a], s[b]], [z[a], z[b]]) - z[a:b]).max() / (s[b] - s[a])))
    check("sag of long bridges (<= 1.5 % of length)", sag <= 0.015, round(sag, 4))

    race = shapely.LineString(xy)
    inside = []
    floating, buried = [], []
    for poly, ground, zmin, kind in d["footprints"]:
        dist = race.distance(poly)
        above = d["tunnel"][int(np.argmin(np.linalg.norm(xy - np.array(poly.centroid.coords[0]), axis=1)))]
        if dist < 5.7 and not above:
            inside.append(round(float(dist), 2))
        # zmin: where the built walls really start
        if zmin - ground > 0.8:
            floating.append(round(float(zmin - ground), 2))
        if ground - zmin > 4.5:
            buried.append(round(float(ground - zmin), 2))
    n = len(d["footprints"])
    check("buildings inside the corridor", not inside, len(inside))
    check("buildings floating > 0.8 m (< 1 %)", len(floating) < 0.01 * n, "%d of %d, worst %.1f m" % (len(floating), n, max(floating, default=0)))
    check("buildings sunk > 4.5 m (< 3 %)", len(buried) < 0.03 * n, "%d of %d, worst %.1f m" % (len(buried), n, max(buried, default=0)))
    trees = np.array([(it[1], it[2]) for it in d["items"] if it[0] in TREES])
    dist = shapely.distance(shapely.points(trees), race)
    check("trees or bushes inside the corridor", (dist >= 6.1).all(), int((dist < 6.1).sum()))
    solid = np.array([(it[1], it[2]) for it in d["items"] if it[0] not in ("grass", "fence", "guard_rail", "mark_yield", "mark_arrow")])
    dist = shapely.distance(shapely.points(solid), race)
    check("props inside the corridor", (dist >= 5.8).all(), int((dist < 5.8).sum()))

    # furniture stays behind the barrier, and junctions are not forests of traffic lights
    from scipy.spatial import cKDTree
    tree = cKDTree(xy)
    upright = [it for it in d["items"] if it[0] in ("lamp", "traffic_light", "sign", "sign_way", "sign_town_end",
                                                    "sign_town", "bin", "power_pole", "car_parked", "petrol_station")]
    pos = np.array([(it[1], it[2]) for it in upright])
    dist, i = tree.query(pos)
    # distance to the line itself, not only to its samples
    dist = shapely.distance(shapely.points(pos), race)
    short = dist < d["barrier"][i] + 0.5
    check("furniture closer than 0.5 m to the barrier", not short.any(), int(short.sum()))
    lights = np.array([(it[1], it[2]) for it in d["items"] if it[0] == "traffic_light"])
    most = max((len(x) for x in cKDTree(lights).query_ball_point(lights, 60.0)), default=0) if len(lights) else 0
    check("traffic lights within 60 m (<= 4)", most <= 4, most)

    check("spots without ground within 60 m", d["ground_holes"] == 0, d["ground_holes"])
    check("house walls ending above the ground", d["wall_gaps"] == 0, d["wall_gaps"])
    limits = {"tree_broad": (0.3, 1.5), "tree_conifer": (0.3, 1.5), "bush": (0.4, 1.8), "grass": (0.5, 1.4),
              "hedge": (0.5, 1.7)}
    wrong = sum(1 for it in d["items"] if it[0] in limits and not limits[it[0]][0] <= it[5] <= limits[it[0]][1])
    check("plants outside their natural size", wrong == 0, wrong)
    bins = np.array([(it[1], it[2]) for it in d["items"] if it[0] == "bin"])
    if len(bins):
        houses = shapely.union_all([f[0] for f in d["footprints"]])
        near = shapely.distance(shapely.points(bins), houses)
        badly = int(((near < 0.4) | (near > 3.5) | (shapely.distance(shapely.points(bins), race) < 7.5)).sum())
        check("bins away from their house or by the road", badly == 0, badly)
    import ground_check
    cfg = json.load(open("%s/configs/%s.json" % (HERE, a.id)))
    builds = [a.build] + [os.path.join(os.path.dirname(os.path.dirname(a.build)), n, "build")
                          for n in (cfg.get(k) for k in ("joins_start", "joins_end", "joins_next", "starts_at")) if n]
    builds = [b for b in builds if os.path.exists(b + "/index.json")]
    track = json.load(open("%s/data/tracks/%s.json" % (REPO, a.id)))
    origin = d["origin"]
    plants = np.array([(it[1] - origin[0], it[3] - origin[2], -(it[2] - origin[1])) for it in d["items"]
                       if it[0] not in ("guard_rail", "fence", "delineator")])
    ground = ground_check.run(builds, track["centerline"], plants)
    check("no drawn ground (%d probes to 200 m)" % ground["probes"], ground["missing"] == 0,
          [ground["missing"], ground["missing_at"]])
    check("ground too pale", ground["pale"] == 0, [ground["pale"], ground["pale_at"]])
    check("standing in the air (%d things)" % ground["standing"], ground["in_the_air"] <= max(10, 0.0002 * ground["standing"]),
          ground["in_the_air"])
    wide = 0.0
    for c in json.load(open(a.build + "/index.json"))["chunks"]:
        blob = open("%s/chunks/%03d.bin" % (a.build, c["id"]), "rb").read()
        for node, surfaces in c["nodes"].items():
            v = np.concatenate([np.frombuffer(blob, np.float32, s["vertices"] * 14, s["v_off"]).reshape(-1, 14)[:, :3]
                                for s in surfaces])
            wide = max(wide, float((v.max(0) - v.min(0)).max()))
    check("largest chunk mesh, m (<= 1000)", wide <= 1000, round(wide))
    signs = [(it[1], it[2]) for it in d["items"] if it[0].startswith("sign")]
    if signs:
        _, at = tree.query(np.array(signs))
        along = np.sort(d["s"][at])
        most = max(int(((along >= x) & (along < x + 50)).sum()) for x in along)
        check("sign posts in 50 m (<= 4)", most <= 4, most)
        check("sign posts per 10 km (<= 250)", len(signs) <= 25 * d["s"][-1] / 1000, "%d posts on %.1f km" % (len(signs), d["s"][-1] / 1000))
    out = a.build + "/godot_report.json"
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([a.godot, "--headless", "--path", REPO, "--script", "res://tools/road_from_data/godot_pack/check.gd",
                        "--", a.id, out], capture_output=True, text=True, timeout=3000)
    errors = [l for l in (r.stdout + r.stderr).splitlines() if "ERROR" in l]
    if errors or not os.path.exists(out):
        print("\n".join((r.stdout + r.stderr).splitlines()[-30:]))
    g = json.load(open(out))
    check("engine errors", not errors, len(errors))
    check("road missing (rays of %d)" % g["rays"], g["misses_count"] == 0, [g["misses_count"], g["misses"][:4]])
    check("steps > 6 cm per metre", g["steps_count"] == 0, [g["steps_count"], round(g["max_step_m"], 3), g["steps"][:4]])
    check("obstacles in the corridor", g["blocked_count"] == 0, [g["blocked_count"], g["blocked"][:4]])
    check("holes in the barriers", g["holes_count"] == 0, [g["holes_count"], g["holes"][:4]])
    for suffix, name, visible, shadow, draws in (("", "high", 400_000, 150_000, 350), ("_low", "low", 150_000, 0, 200)):
        check("%s: visible triangles p95 <= %dk" % (name, visible // 1000), g["visible_p95" + suffix] <= visible,
              g["visible_p95" + suffix])
        check("%s: visible triangles worst (+20 %%)" % name, g["visible_worst" + suffix]["triangles"] <= visible * 1.2,
              g["visible_worst" + suffix])
        check("%s: visible triangles median" % name, True, g["visible_median" + suffix])
        check("%s: shadow triangles p95 <= %dk" % (name, shadow // 1000), g["shadow_p95" + suffix] <= shadow,
              g["shadow_p95" + suffix])
        check("%s: draw calls median <= %d" % (name, draws), g["draws_median" + suffix] <= draws,
              [g["draws_median" + suffix], g["draws_worst" + suffix]])
        check("%s: own meshes loaded at once, MB" % name, g["loaded_mb_max" + suffix] <= 250, g["loaded_mb_max" + suffix])
    check("chunk max triangles (near)", True, g["chunk_triangles_max"])
    check("chunk max instances", True, g["chunk_instances_max"])
    size = 0.0
    for base in ("assets/tracks/" + a.id, "data/tracks/%s.json" % a.id):
        path = os.path.join(REPO, base)
        if os.path.isfile(path):
            size += os.path.getsize(path)
        for root, _, files in os.walk(path):
            size += sum(os.path.getsize(os.path.join(root, f)) for f in files if not f.endswith(".import"))
    check("size MB (<= %d)" % SIZE_BUDGET_MB, size / 1e6 <= SIZE_BUDGET_MB, round(size / 1e6, 1))
    json.dump(report, open(a.build + "/report.json", "w"), indent=1, default=str)
    print("%d checks failed" % len(failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
