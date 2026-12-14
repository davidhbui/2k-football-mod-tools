"""Minimal binary FBX reader: geometry (Vertices, PolygonVertexIndex, UV, normals), Model/Material names, links."""
import struct, zlib, numpy as np


def _props(b, o, n):
    out = []
    for _ in range(n):
        t = chr(b[o]); o += 1
        if t in 'YCIFDL':
            fmt = {'Y': '<h', 'C': '<?', 'I': '<i', 'F': '<f', 'D': '<d', 'L': '<q'}[t]; sz = struct.calcsize(fmt)
            out.append(struct.unpack_from(fmt, b, o)[0]); o += sz
        elif t in 'fdlib':
            ln, enc, cl = struct.unpack_from('<III', b, o); o += 12
            raw = b[o:o + cl]; o += cl
            if enc: raw = zlib.decompress(raw)
            dt = {'f': '<f4', 'd': '<f8', 'l': '<i8', 'i': '<i4', 'b': 'u1'}[t]
            out.append(np.frombuffer(raw, dt, ln))
        elif t in 'SR':
            ln = struct.unpack_from('<I', b, o)[0]; o += 4
            v = b[o:o + ln]; o += ln
            out.append(v.decode('utf-8', 'replace') if t == 'S' else v)
        else:
            raise ValueError(t)
    return out, o


def parse(path):
    b = open(path, 'rb').read()
    ver = struct.unpack_from('<I', b, 23)[0]; big = ver >= 7500
    hdr = '<QQQB' if big else '<IIIB'; hs = struct.calcsize(hdr)
    def node(o):
        end, np_, pl, nl = struct.unpack_from(hdr, b, o)
        if end == 0: return None, o + hs + nl
        name = b[o + hs:o + hs + nl].decode('ascii', 'replace'); p = o + hs + nl
        props, _ = _props(b, p, np_); p += pl
        kids = []
        while p < end:
            k, p2 = node(p)
            if k is None: p = p2; break
            kids.append(k); p = p2
        return {'name': name, 'props': props, 'kids': kids}, end
    o = 27; top = []
    while o < len(b) - hs:
        n, o2 = node(o)
        if n is None: break
        top.append(n); o = o2
    return top, ver


def find(n, name):
    return [k for k in n['kids'] if k['name'] == name]


def geometries(path):
    top, ver = parse(path)
    objs = [t for t in top if t['name'] == 'Objects'][0]
    conns = [t for t in top if t['name'] == 'Connections']
    out = {}
    names = {}
    for k in objs['kids']:
        if len(k['props']) >= 2: names[k['props'][0]] = (k['name'], str(k['props'][1]).split('\x00')[0])
        if k['name'] != 'Geometry': continue
        g = {c['name']: c for c in k['kids']}
        if 'Vertices' not in g: continue
        V = np.asarray(g['Vertices']['props'][0], float).reshape(-1, 3)
        PI = np.asarray(g['PolygonVertexIndex']['props'][0], np.int64)
        tris = []; poly = []
        for i in PI:
            if i < 0: poly.append(~i); tris += [(poly[0], poly[j], poly[j + 1]) for j in range(1, len(poly) - 1)]; poly = []
            else: poly.append(i)
        e = {'V': V, 'T': np.array(tris, np.int64), 'name': names.get(k['props'][0], ('', ''))[1]}
        for lay in ('LayerElementUV', 'LayerElementNormal'):
            if lay in g:
                L = {c['name']: c for c in g[lay]['kids']}
                e[lay] = {kk: (L[kk]['props'][0] if L[kk]['props'] else None) for kk in L}
        out[k['props'][0]] = e
    links = []
    for c in conns:
        for k in c['kids']: links.append(tuple(k['props'][:3]))
    return out, names, links, ver
