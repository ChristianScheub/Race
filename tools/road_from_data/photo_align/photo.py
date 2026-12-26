"""Original photos (cached) and pose access."""
import json, os, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
from PIL import Image
from geo import SP, utm32
from mlyapi import get, download

DATA = SP + "/data"


def photo_path(iid):
    path = f"{DATA}/img/{int(iid)}.jpg"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        j = get(str(int(iid)), fields="thumb_original_url,thumb_2048_url,creator")
        url = j.get("thumb_original_url") or j["thumb_2048_url"]
        download(url, path)
        json.dump({"creator": j.get("creator", {}).get("username")}, open(path + ".meta", "w"))
    return path


def creator(iid):
    photo_path(iid)
    return json.load(open(f"{DATA}/img/{int(iid)}.jpg.meta"))["creator"]


def load_photo(iid):
    return Image.open(photo_path(iid)).convert("RGB")
