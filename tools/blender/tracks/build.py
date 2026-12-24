"""Rebuilds the tracks: python build.py <work dir> [track id ...]

Needs `pip install bpy numpy pillow` (Python 3.13) and network access to polyhaven.com.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    work = os.path.abspath(sys.argv[1])
    import alpine
    import desert
    import environment
    import harbor
    wanted = sys.argv[2:] or ["harbor_night", "alpine_pass", "desert_loop"]
    for track_id, builder in (("harbor_night", harbor.Harbor), ("alpine_pass", alpine.Alpine),
                              ("desert_loop", desert.Desert)):
        if track_id not in wanted:
            continue
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_ph.py"), work, track_id], check=True)
        tex = os.path.join(harbor.ROOT, "assets", "tracks", track_id, "tex")
        subprocess.run([sys.executable, os.path.join(HERE, "textures.py"), work, tex, track_id], check=True)
        if track_id == "alpine_pass":
            subprocess.run([sys.executable, os.path.join(HERE, "showcase_cards.py"), work, tex], check=True)
        builder(work).build()
        if track_id == "alpine_pass":
            subprocess.run([sys.executable, os.path.join(HERE, "backdrop.py"), work, os.path.dirname(tex)], check=True)
        environment.write(track_id)
