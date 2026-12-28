#!/usr/bin/env python3
"""Keep only chosen extensions from the Keiyoushi index.pb (gzipped protobuf)."""
import gzip, sys, urllib.request

URL = "https://github.com/keiyoushi/extensions/raw/repo/index.pb"
KEEP = {("eu.kanade.tachiyomi.extension." + p).encode() for p in (
    "en.asurascans",
    "en.infernalvoidscans",  # Hive Scans
    "all.mangafire",
    "en.tcbscans",
    "en.arvenscans",         # Vortex Scans
)}

def varint(b, i):
    n = s = 0
    while True:
        c = b[i]; i += 1
        n |= (c & 127) << s; s += 7
        if c < 128: return n, i

def enc(n):
    out = bytearray()
    while n > 127:
        out.append(n & 127 | 128); n >>= 7
    out.append(n)
    return bytes(out)

def fields(b):
    """Yield (number, wire_type, payload, raw_bytes)."""
    i = 0
    while i < len(b):
        start = i
        key, i = varint(b, i)
        wt, data = key & 7, None
        if wt == 0: _, i = varint(b, i)
        elif wt == 1: i += 8
        elif wt == 5: i += 4
        elif wt == 2:
            n, i = varint(b, i); data = b[i:i+n]; i += n
        else: raise ValueError("unsupported wire type")
        if i > len(b): raise ValueError("truncated data")
        yield key >> 3, wt, data, b[start:i]

found = set()

def package(data):
    """Return the package name if data is an extension entry."""
    try:
        for _, wt, d, _ in fields(data):
            if wt == 2 and d.startswith(b"eu.kanade.tachiyomi.extension."):
                return d
    except (ValueError, IndexError):
        pass

def is_list(data):
    try:
        return any(wt == 2 and package(d) for _, wt, d, _ in fields(data))
    except (ValueError, IndexError):
        return False

def filter_list(data):
    out = bytearray()
    for _, wt, d, raw in fields(data):
        pkg = package(d) if wt == 2 else None
        if pkg is None: out += raw
        elif pkg in KEEP:
            found.add(pkg); out += raw
    return bytes(out)

def rebuild(data):
    out = bytearray()
    for num, wt, d, raw in fields(data):
        if wt == 2 and is_list(d):
            new = filter_list(d)
            out += enc(num << 3 | 2) + enc(len(new)) + new
        else: out += raw
    return bytes(out)

src = open(sys.argv[1], "rb").read() if len(sys.argv) > 1 else urllib.request.urlopen(URL, timeout=60).read()
result = rebuild(gzip.decompress(src))
if not found:
    sys.exit("No matching extensions; keeping the old index.pb")
for p in sorted(KEEP - found):
    print("::warning::missing upstream:", p.decode())
open("index.pb", "wb").write(gzip.compress(result, mtime=0))
print("kept", len(found))
