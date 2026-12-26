# Matching street photos to houses (research code)

Moves Mapillary photos onto the official building shapes and measures facade attributes without a language model.
**It does not work well enough yet**: roof edges mostly end up 1 to 3 m too high. Results and next steps are in
[`docs/TRACKS_FROM_DATA.md`](../../../docs/TRACKS_FROM_DATA.md). Expect to rework this code, not to reuse it as is.

Set `MAPILLARY_TOKEN` and `ROAD_DATA` (a folder outside the repo) with this content:

    lgl/{lod/*.gml, dop/*.tif+*.tfw, dgm/*.xyz}   LGL tiles, unpacked
    lgl/b14.json                                  output of ../route.py
    photos.json                                   output of fetch_photos.py
    data/                                         created results
    data/{cache,clusters,det,mask,img,model,cutouts,explore,sheets}/   create these empty

Needs `numpy`, `pillow`, `onnxruntime`, `tokenizers`. Order:

1. `fetch_photos.py <route.json> <photos.json>`: list the photos along the road
2. `choose_houses.py`: pick test houses by geometry only
3. `fetch_meta.py`, `fetch_clusters.py`: photo metadata and camera reconstructions
4. `register.py`, then `align.py <drive ids> /align.json`: shift whole drives until building outlines match (about 18 s per drive and road window)
5. `extract.py`: choose photos and cut out rectified facades
6. `houseinfo.py`, `auto_attr.py`: storeys, colours, material, windows. Models in `data/model`, Apache-2.0, int8 ONNX from
   Hugging Face: `Xenova/siglip-base-patch16-224` and `Xenova/owlv2-base-patch16-ensemble`
   (saved there as `siglip_vision_q.onnx`, `siglip_text_q.onnx`, `owlv2_q.onnx` plus their tokenizer and preprocessor JSON files)
7. `overlay.py`: check picture with house edges drawn on the photo

Tied to the test site: `CENTRES` in `align.py` (road windows) and the 1 km area in `geo.py`.
After moving the code here, steps 1 and 2 and one drive of step 4 were re-run with the same results; the others were only imported.
