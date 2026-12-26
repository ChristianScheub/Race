"""Tiny Mapillary API helper. The token comes from MAPILLARY_TOKEN and is never printed."""
import json, os, ssl, time, urllib.request, urllib.parse, urllib.error

CTX = ssl.create_default_context()  # honours SSL_CERT_FILE


def _redact(s):
    tok = os.environ["MAPILLARY_TOKEN"].strip()
    return str(s).replace(tok, "<token>").replace(urllib.parse.quote(tok, safe=""), "<token>")


def get(path, **params):
    params["access_token"] = os.environ["MAPILLARY_TOKEN"].strip()
    url = f"https://graph.mapillary.com/{path}?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, context=CTX, timeout=90) as r:
                j = json.load(r)
            j.pop("paging", None)
            return j
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code} {e.read()[:300]!r}"
            if e.code < 500 and e.code != 429:
                break
        except Exception as e:
            last = repr(e)
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(_redact(f"API {path}: {last}"))


def download(url, dest):
    """Fetch an image or data file; Mapillary serves them from changing *.fbcdn.net hosts."""
    host = urllib.parse.urlparse(url).hostname
    if not (host or "").endswith(".fbcdn.net"):
        raise RuntimeError(f"host not allowed: {host}")
    with urllib.request.urlopen(url, context=CTX, timeout=120) as r:
        data = r.read()
    with open(dest, "wb") as f:
        f.write(data)
    return len(data)
