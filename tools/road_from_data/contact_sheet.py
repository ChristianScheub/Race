"""Many small driver views of a built track in one picture.

    python3 contact_sheet.py --out ../../docs/previews/tracks/b14_sheet.jpg"""
import argparse, glob, os, subprocess, tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))


def render(godot, track, folder, mode, spots=(), size="480x270"):
    cmd = [godot, "--path", REPO, "--audio-driver", "Dummy", "--resolution", size,
           "--script", "res://tools/road_from_data/godot_pack/views.gd", "--", track, folder, mode,
           *[str(s) for s in spots]]
    env = dict(os.environ)
    if not env.get("DISPLAY"):
        cmd = ["xvfb-run", "-a", "-s", "-screen 0 2400x1350x24"] + cmd
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=2400, env=env)
    if "VIEWS done" not in r.stdout:
        raise SystemExit("\n".join((r.stdout + r.stderr).splitlines()[-20:]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--id", default="b14_sulzbach")
    p.add_argument("--out", required=True)
    p.add_argument("--godot", default=os.environ.get("GODOT", "godot"))
    p.add_argument("spots", nargs="*", type=float)
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        render(a.godot, a.id, tmp, "sheet", a.spots)
        files = sorted(glob.glob(tmp + "/view*.png"))
        w, h = Image.open(files[0]).size
        cols = 4
        sheet = Image.new("RGB", (w * cols, h * ((len(files) + cols - 1) // cols)))
        for k, f in enumerate(files):
            sheet.paste(Image.open(f).convert("RGB"), (k % cols * w, k // cols * h))
            ImageDraw.Draw(sheet).text((k % cols * w + 6, k // cols * h + 4), str(k), fill=(255, 255, 0))
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        sheet.save(a.out, quality=82)
    print("saved", a.out)


if __name__ == "__main__":
    main()
