"""Read single members of a remote zip with parallel range requests.

The LGL server allows only a fraction of a megabyte per second and connection, and an aerial
photo tile is 300 MB of which a road corridor needs a part."""
import io, struct, time, urllib.request, zipfile, zlib
from concurrent.futures import ThreadPoolExecutor

from geodata import UA

CHUNK = 1 << 20


def _get(url, a, b):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers=dict(UA, Range="bytes=%d-%d" % (a, b)))
            with urllib.request.urlopen(req, timeout=300) as r:
                if r.status != 206:
                    raise OSError("server ignored the range")
                d = r.read()
            if len(d) == b - a + 1:
                return d
        except OSError:
            if attempt == 4:
                raise
        time.sleep(2 ** attempt)
    raise OSError("short read from " + url)


class _Remote(io.RawIOBase):
    def __init__(self, url):
        self.url, self.pos = url, 0
        for attempt in range(5):
            try:
                req = urllib.request.Request(url, headers=dict(UA, Range="bytes=0-0"))
                with urllib.request.urlopen(req, timeout=120) as r:
                    self.size = int(r.headers["Content-Range"].split("/")[-1])
                return
            except OSError:
                if attempt == 4:
                    raise
                time.sleep(2 ** attempt)

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, o, whence=0):
        self.pos = o if whence == 0 else (self.pos + o if whence == 1 else self.size + o)
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        n = self.size - self.pos if n < 0 else min(n, self.size - self.pos)
        if n <= 0:
            return b""
        d = _get(self.url, self.pos, self.pos + n - 1)
        self.pos += n
        return d


def members(url):
    return zipfile.ZipFile(_Remote(url)).infolist()


def read(url, info, threads=8):
    head = _get(url, info.header_offset, info.header_offset + 29)
    name_len, extra_len = struct.unpack("<HH", head[26:30])
    start = info.header_offset + 30 + name_len + extra_len
    end = start + info.compress_size
    spans = [(a, min(a + CHUNK, end) - 1) for a in range(start, end, CHUNK)]
    with ThreadPoolExecutor(threads) as pool:
        raw = b"".join(pool.map(lambda s: _get(url, *s), spans))
    data = zlib.decompress(raw, -15) if info.compress_type == zipfile.ZIP_DEFLATED else raw
    if zlib.crc32(data) != info.CRC:
        raise OSError("checksum of %s does not match" % info.filename)
    return data
