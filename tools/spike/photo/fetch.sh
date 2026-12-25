#!/bin/sh
# Downloads the photo material (CC0, https://polyhaven.com) into cache/.
set -e
cd "$(dirname "$0")"
mkdir -p cache
touch cache/.gdignore
base=https://dl.polyhaven.org/file/ph-assets
for r in 4k 8k; do curl -sfL -o cache/tief_etz_$r.hdr $base/HDRIs/hdr/$r/tief_etz_$r.hdr; done
for m in diff nor_gl rough; do curl -sfL -o cache/asphalt_$m.jpg $base/Textures/jpg/4k/asphalt_02/asphalt_02_${m}_4k.jpg; done
