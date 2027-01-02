"""Downloads single files from Poly Haven (all assets CC0), checked against the API's checksum."""
import hashlib
import json
import os
import urllib.request

AGENT = {"User-Agent": "race-asset-fetch"}


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=300) as r:
        return r.read()


def files(cache, asset):
    path = os.path.join(cache, asset, "files.json")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(_get("https://api.polyhaven.com/files/" + asset))
    with open(path) as f:
        return json.load(f)


def fetch(cache, asset, entry):
    path = os.path.join(cache, asset, os.path.basename(entry["url"]))
    if not os.path.exists(path):
        data = _get(entry["url"])
        if hashlib.md5(data).hexdigest() != entry["md5"]:
            raise SystemExit("checksum mismatch for " + entry["url"])
        with open(path, "wb") as f:
            f.write(data)
    return path


def texture(cache, asset, key, size="2k"):
    """Path of one map of a texture or model. `key` is matched against the end of the API's key."""
    info = files(cache, asset)
    keys = [k for k in info if k.lower() == key.lower()] or \
           [k for k in info if k.lower().endswith(key.lower())]
    sizes = info[keys[0]][size]
    kind = "png" if key.lower().endswith("alpha") and "png" in sizes else ("jpg" if "jpg" in sizes else "png")
    return fetch(cache, asset, sizes[kind])


def hdri(cache, asset, size="2k"):
    return fetch(cache, asset, files(cache, asset)["hdri"][size]["hdr"])
