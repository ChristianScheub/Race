"""Rebuilds the tracks: python build.py <work dir>

Needs `pip install bpy numpy pillow` (Python 3.13) and network access to polyhaven.com.
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    work = os.path.abspath(sys.argv[1])
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "fetch_ph.py"), work], check=True)
    import harbor
    import environment
    tex = os.path.join(harbor.OUT, "tex")
    subprocess.run([sys.executable, os.path.join(HERE, "textures.py"), work, tex], check=True)
    harbor.Harbor(work).build()
    environment.write(harbor.ID)
