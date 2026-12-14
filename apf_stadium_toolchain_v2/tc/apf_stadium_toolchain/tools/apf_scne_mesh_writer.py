#!/usr/bin/env python3
"""Replace one APF 2K8 SCNE node's mesh with new geometry of any size.

How it works
------------
Every pointer in an SCNE system part is self-relative (target = field + raw - 1)
and nothing outside a node's own record points into its mesh chunk (verified on
the outer-0 and outer-14 stadiums).  A node's mesh therefore lives in one
relocatable chunk:

    draw records (0x30 each) | u16 strip indices | 0x20 GPU index-buffer header
    | vertex declarations (0x40 each) | mesh descriptor + stream records
    | interleaved vertex data

This writer never moves existing bytes.  It appends a freshly built chunk to
the end of the part and repoints the node's six chunk fields (+0x7C/+0x80 draws,
+0x88 mesh, +0x9C declarations, +0xA0 index header, +0xA8/+0xAC indices) plus
its bounding sphere (+0x10 radius, +0x30 centre).  The old chunk becomes dead
bytes.  Vertex layouts are copied from an existing node so the shader inputs
stay ones the game already uses.

Conventions proved on all 684 retail draws / ~140k triangles:
  * primitive 6 (triangle strip), 0xFFFF restart, u16 indices
  * draw: +0 prim, +4 first index, +8 index count, +0xC count-2, +0x14 min
    vertex, +0x18 vertex range, +0x20 material slot, +0x2C 1
  * counter-clockwise front faces (same as glTF)
  * positions: world-space float32 centimetres, Y up
  * TEXCOORD0 float16x4 = (u, v, lightmap u, lightmap v)
  * NORMAL snorm10_10_10, x in the low bits, top two bits = 1
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import struct
import sys
from pathlib import Path

import numpy as np

_here = str(Path(__file__).resolve().parent)
if _here not in sys.path:
    sys.path.insert(0, _here)
import apf_scene  # noqa: E402

NODE_SIZE = 0xB0
DRAW_SIZE = 0x30
DECL_SIZE = 0x40
STREAM_SIZE = 0x18
INDEX_HEADER_SIZE = 0x20
RESTART = 0xFFFF
import os as _os
OLD_STRIP = _os.environ.get('APF_OLD_STRIP') == '1'
MAX_VERTICES = 0xFFFF  # 0xFFFF itself is the restart marker
PART_ALIGN = 0x100


class MeshWriteError(ValueError):
    pass


@dataclass
class NewMesh:
    """Geometry in game space (centimetres, Y up, CCW front faces)."""

    positions: np.ndarray                    # (V, 3)
    groups: list[tuple[int, np.ndarray]]     # [(material_slot, (T, 3) triangles)]
    normals: np.ndarray | None = None        # (V, 3)
    uv0: np.ndarray | None = None            # (V, 2)
    uv1: np.ndarray | None = None            # (V, 2) lightmap / TEXCOORD1
    tangents: np.ndarray | None = None       # (V, 4)
    blend: np.ndarray | None = None          # (V, 4) uint8
    extra: dict = field(default_factory=dict)


def _u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def _rel(d, o):
    raw = _u32(d, o)
    if raw == 0:
        raise MeshWriteError(f"null pointer at {o:#x}")
    return o + raw - 1


def _put_rel(buf: bytearray, field_offset: int, target: int) -> None:
    raw = target - field_offset + 1
    if target < field_offset:
        raise MeshWriteError(f"pointer at {field_offset:#x} would point backwards to {target:#x}")
    if raw <= 0 or raw > 0xFFFFFFFF:
        raise MeshWriteError(f"pointer at {field_offset:#x} cannot reach {target:#x}")
    struct.pack_into(">I", buf, field_offset, raw)


def _align(buf: bytearray, n: int) -> None:
    buf.extend(b"\0" * ((-len(buf)) % n))


# ---------------------------------------------------------------- encoders --

def _snorm(v: np.ndarray, bits: int) -> np.ndarray:
    m = (1 << (bits - 1)) - 1
    q = np.clip(np.rint(np.clip(v, -1, 1) * m), -m, m).astype(np.int64)
    return q & ((1 << bits) - 1)


def _enc_snorm10(n: np.ndarray) -> np.ndarray:
    n = np.asarray(n, float)
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    # Retail normals are quantized and not exactly unit length; only fix
    # vectors that are clearly unnormalized so re-encoding is lossless.
    off = (ln < 0.98) | (ln > 1.02)
    # Zero normals exist in retail data (degenerate verts) and are kept as-is.
    n = np.where(off & (ln > 1e-12), n / np.maximum(ln, 1e-12), n)
    q = _snorm(n, 10)
    return (q[:, 0] | (q[:, 1] << 10) | (q[:, 2] << 20) | (1 << 30)).astype(">u4")


def encode_vertices(layout: list[dict], stride: int, mesh: NewMesh) -> bytes:
    V = len(mesh.positions)
    out = np.zeros((V, stride), np.uint8)

    def put(off: int, arr: np.ndarray) -> None:
        raw = np.ascontiguousarray(arr).view(np.uint8).reshape(V, -1)
        out[:, off:off + raw.shape[1]] = raw

    for decl in layout:
        sem = decl["indexed_semantic"]
        fmt = decl["format_name"]
        off = decl["byte_offset"]
        if decl["stream_index"] != 0:
            raise MeshWriteError("multi-stream layouts are not supported yet")
        if sem == "POSITION0" and fmt == "float32x3":
            put(off, np.asarray(mesh.positions, ">f4"))
        elif sem == "NORMAL0" and fmt == "snorm10_10_10":
            n = mesh.normals if mesh.normals is not None else np.tile([0.0, 1.0, 0.0], (V, 1))
            put(off, _enc_snorm10(n))
        elif sem == "TEXCOORD0" and fmt == "float16x4":
            uv = mesh.uv0 if mesh.uv0 is not None else np.zeros((V, 2))
            lm = mesh.uv1 if mesh.uv1 is not None else np.full((V, 2), 0.5)
            put(off, np.hstack([uv, lm]).astype(">f2"))
        elif sem == "TEXCOORD0" and fmt == "snorm16x2":
            uv = mesh.uv0 if mesh.uv0 is not None else np.zeros((V, 2))
            put(off, _snorm(uv, 16).astype(">u2"))
        elif sem == "TEXCOORD1" and fmt == "float32x3":
            t1 = mesh.extra.get("texcoord1_3")
            if t1 is None:
                lm = mesh.uv1 if mesh.uv1 is not None else np.full((V, 2), 0.5)
                t1 = np.hstack([lm, np.zeros((V, 1))])
            put(off, np.asarray(t1, ">f4"))
        elif sem == "TANGENT0" and fmt == "snorm16x4":
            t = mesh.tangents if mesh.tangents is not None else np.tile([1.0, 0, 0, 1.0], (V, 1))
            put(off, _snorm(t, 16).astype(">u2"))
        elif sem == "BLENDINDICES0" and fmt == "uint8x4":
            b = mesh.blend if mesh.blend is not None else np.zeros((V, 4))
            put(off, np.asarray(b, np.uint8))
        else:
            raise MeshWriteError(f"no encoder for {sem} {fmt}")
    return out.tobytes()


# ------------------------------------------------------------- geometry ---

def triangles_to_strip(tris: np.ndarray) -> list[int]:
    """Greedy strip builder with 0xFFFF restarts; preserves CCW winding."""
    tris = [tuple(int(v) for v in t) for t in np.asarray(tris).reshape(-1, 3)]
    tris = [t for t in tris if len(set(t)) == 3]
    edge_map: dict[tuple[int, int], list[int]] = {}
    for i, (a, b, c) in enumerate(tris):
        for e in ((a, b), (b, c), (c, a)):
            edge_map.setdefault(e, []).append(i)
    used = [False] * len(tris)
    out: list[int] = []
    for seed in range(len(tris)):
        if used[seed]:
            continue
        used[seed] = True
        a, b, c = tris[seed]
        strip = [a, b, c]
        # start on the rotation whose trailing edge has an unused neighbour (quads -> 4-index strips)
        for rot in (() if OLD_STRIP else ((a, b, c), (b, c, a), (c, a, b))):
            if any(not used[x] for x in edge_map.get((rot[2], rot[1]), [])):
                strip = list(rot)
                break
        while True:
            # next triangle must contain the directed edge that keeps parity:
            # for strip position k (0-based count of tris so far = len-2),
            # even k: new tri (s[-2], s[-1], x) must appear as CCW (s[-1], s[-2], x)?
            k = len(strip) - 2  # index of next triangle
            p, q = strip[-2], strip[-1]
            # triangle k is (p,q,x) if k even, (q,p,x) if k odd, in CCW order.
            want = (p, q) if k % 2 == 0 else (q, p)
            found = None
            for cand in edge_map.get(want, []):
                if not used[cand]:
                    found = cand
                    break
            if found is None:
                break
            a, b, c = tris[found]
            # rotate so the edge `want` leads
            for rot in ((a, b, c), (b, c, a), (c, a, b)):
                if (rot[0], rot[1]) == want:
                    strip.append(rot[2])
                    break
            used[found] = True
        if out:
            out.append(RESTART)
        out.extend(strip)
    return out


def expand_strip(idx: list[int]) -> list[tuple[int, int, int]]:
    tris, run = [], []

    def flush():
        for k in range(len(run) - 2):
            a, b, c = run[k], run[k + 1], run[k + 2]
            if k % 2:
                a, b = b, a
            if len({a, b, c}) == 3:
                tris.append((a, b, c))

    for i in idx:
        if i == RESTART:
            flush()
            run = []
        else:
            run.append(i)
    flush()
    return tris


def bounding_sphere(p: np.ndarray) -> tuple[np.ndarray, float]:
    """Ritter sphere, then grown to guarantee every point is inside."""
    p = np.asarray(p, float)
    a = p[0]
    b = p[np.argmax(((p - a) ** 2).sum(1))]
    c = p[np.argmax(((p - b) ** 2).sum(1))]
    centre = (b + c) / 2
    r = np.linalg.norm(c - b) / 2
    for q in p:
        d = np.linalg.norm(q - centre)
        if d > r:
            new_r = (r + d) / 2
            centre = centre + (q - centre) * ((new_r - r) / d)
            r = new_r
    r = float(np.linalg.norm(p - centre, axis=1).max()) * 1.0001 + 0.01
    return centre, r


# --------------------------------------------------------------- writer ---

class ScenePart:
    def __init__(self, data: bytes):
        self.orig = bytes(data)
        self.buf = bytearray(data)
        self.scene = apf_scene.parse_scene_system_part(self.orig, outer_index=0, inner_index=0)
        self.node_start = self.scene["scene_node_offset"]
        self.changed_fields: set[int] = set()

    def node(self, i: int) -> dict:
        return self.scene["nodes"][i]

    def node_by_name(self, name: str) -> int:
        for n in self.scene["nodes"]:
            if n["name"] == name:
                return n["index"]
        raise KeyError(name)

    def template(self, node_index: int) -> tuple[bytes, list[dict], int, bytes]:
        """(raw declaration bytes, parsed layout, stride, raw mesh-desc head)."""
        n = self.node(node_index)
        decls = n["vertex_declarations"]
        start = decls[0]["offset"]
        raw_decl = self.orig[start:start + DECL_SIZE * len(decls)]
        m = n["meshes"][0]
        if m["stream_count"] != 1:
            raise MeshWriteError("template node uses more than one vertex stream")
        head = self.orig[m["offset"]:m["offset"] + 0x14]
        stream_head = self.orig[m["offset"] + 0x14:m["offset"] + 0x14 + 8]
        return raw_decl, decls, m["streams"][0]["stride"], head + stream_head

    def _field(self, node_index: int, off: int) -> int:
        f = self.node_start + node_index * NODE_SIZE + off
        self.changed_fields.update(range(f, f + 4))
        return f

    # ------------------------------------------------ free-space allocation
    free: list | None = None

    def mesh_components(self, node_index: int) -> list[tuple[int, int]]:
        """Byte ranges owned only by this node's mesh chunk."""
        n = self.node(node_index)
        m = n["meshes"][0]
        comps = [
            (n["draw_record_offset"], n["draw_record_count"] * DRAW_SIZE),
            (n["index_offset"], n["index_count"] * 2),
            (n["vertex_declarations"][0]["offset"], DECL_SIZE * len(n["vertex_declarations"])),
            (m["offset"], 0x14 + STREAM_SIZE * m["stream_count"]),
            (_rel(self.orig, self.node_start + node_index * NODE_SIZE + 0xA0), INDEX_HEADER_SIZE),
        ]
        comps += [(s["start"], s["byte_length"]) for s in m["streams"]]
        return comps

    def release_nodes(self, node_indices) -> int:
        """Zero the old mesh chunks of these nodes and make them allocatable."""
        mask = np.zeros(len(self.orig), bool)
        for i in node_indices:
            for a, l in self.mesh_components(i):
                mask[a:a + l] = True
        idx = np.flatnonzero(mask)
        if not len(idx):
            self.free = []
            return 0
        br = np.flatnonzero(np.diff(idx) != 1)
        starts = np.r_[idx[0], idx[br + 1]]
        ends = np.r_[idx[br], idx[-1]] + 1
        self.free = [[int(a), int(b)] for a, b in zip(starts, ends)]
        for a, b in self.free:
            self.buf[a:b] = bytes(b - a)
        self.freed_bytes = int(mask.sum())
        return self.freed_bytes

    def largest_free(self, align: int = 16) -> int:
        best = 0
        for a, b in self.free or []:
            best = max(best, b - (-(-a // align) * align))
        return best

    def _place(self, blob: bytes, align: int) -> int:
        n = len(blob)
        if self.free is not None and n:
            best = None
            for k, (a, b) in enumerate(self.free):
                s = -(-a // align) * align
                if s + n <= b and (best is None or (b - a) < (self.free[best][1] - self.free[best][0])):
                    best = k
            if best is not None:
                a, b = self.free[best]
                s = -(-a // align) * align
                self.buf[s:s + n] = blob
                pieces = []
                if s > a:
                    pieces.append([a, s])
                if s + n < b:
                    pieces.append([s + n, b])
                self.free[best:best + 1] = pieces
                return s
        _align(self.buf, align)
        at = len(self.buf)
        self.buf += blob
        return at

    def replace_node_mesh(self, node_index: int, mesh: NewMesh, template_node: int | None = None) -> dict:
        tmpl = node_index if template_node is None else template_node
        raw_decl, layout, stride, head = self.template(tmpl)
        V = len(mesh.positions)
        if not 3 <= V <= MAX_VERTICES:
            raise MeshWriteError(f"vertex count {V} outside 3..{MAX_VERTICES}; split the mesh across nodes")

        # --- indices + draws
        indices: list[int] = []
        draws: list[bytes] = []
        for slot, tris in mesh.groups:
            tris = np.asarray(tris, int).reshape(-1, 3)
            if len(tris) == 0:
                continue
            if tris.min() < 0 or tris.max() >= V:
                raise MeshWriteError("triangle index out of range")
            strip = triangles_to_strip(tris)
            if len(strip) > 0xFFFF:
                raise MeshWriteError(f"one draw would need {len(strip)} indices; the GPU limit is 65535")
            first = len(indices)
            indices.extend(strip)
            real = [i for i in strip if i != RESTART]
            lo, hi = min(real), max(real)
            draws.append(struct.pack(">12I", 6, first, len(strip), len(strip) - 2,
                                     0, lo, hi - lo + 1, 0, slot, 0, 0, 1))
        if not draws:
            raise MeshWriteError("mesh has no triangles")

        vtx = encode_vertices(layout, stride, mesh)

        # --- build one contiguous chunk in retail order and place it
        # Retail (all 205 meshes checked): draws < indices < [0x20 index header]
        # < declarations < mesh descriptor, and the vertex data starts exactly
        # at the end of the stream records (no padding).
        chunk = bytearray()
        draw_rel = 0
        chunk += b"".join(draws)
        idx_rel = len(chunk)
        chunk += struct.pack(f">{len(indices)}H", *indices)
        chunk += b"\0" * ((-len(chunk)) % 4)
        hdr_rel = len(chunk)
        chunk += b"\0" * INDEX_HEADER_SIZE
        chunk += b"\0" * ((-len(chunk)) % 16)
        decl_rel = len(chunk)
        chunk += raw_decl
        mesh_rel = len(chunk)
        desc = bytearray(head[:8] + struct.pack(">I", V) + head[12:0x14])
        desc += head[0x14:0x1C] + struct.pack(">I", stride) + struct.pack(">I", len(vtx)) + b"\0" * 8
        if _u32(head, 4) != 0:
            struct.pack_into(">I", desc, 4, 0)
        chunk += desc
        vtx_rel = len(chunk)
        chunk += vtx
        base = self._place(bytes(chunk), 16)
        buf = self.buf
        draw_at, idx_at, hdr_at = base + draw_rel, base + idx_rel, base + hdr_rel
        decl_at, mesh_at, vtx_at = base + decl_rel, base + mesh_rel, base + vtx_rel
        vtx_end = vtx_at + len(vtx)
        stream_rec = mesh_at + 0x14
        _put_rel(buf, stream_rec + 0x10, vtx_at)
        _put_rel(buf, stream_rec + 0x14, vtx_end)

        # --- repoint node
        struct.pack_into(">I", buf, self._field(node_index, 0x7C), len(draws))
        _put_rel(buf, self._field(node_index, 0x80), draw_at)
        struct.pack_into(">I", buf, self._field(node_index, 0x84), 1)
        _put_rel(buf, self._field(node_index, 0x88), mesh_at)
        struct.pack_into(">I", buf, self._field(node_index, 0x98), len(layout))
        _put_rel(buf, self._field(node_index, 0x9C), decl_at)
        _put_rel(buf, self._field(node_index, 0xA0), hdr_at)
        struct.pack_into(">I", buf, self._field(node_index, 0xA4), 16)
        struct.pack_into(">I", buf, self._field(node_index, 0xA8), len(indices))
        _put_rel(buf, self._field(node_index, 0xAC), idx_at)
        centre, radius = bounding_sphere(mesh.positions)
        struct.pack_into(">f", buf, self._field(node_index, 0x10), radius)
        for k in range(3):
            struct.pack_into(">f", buf, self._field(node_index, 0x30 + 4 * k), float(centre[k]))
        return {
            "node": node_index,
            "name": self.node(node_index)["name"],
            "vertices": V,
            "triangles": int(sum(len(np.asarray(t).reshape(-1, 3)) for _, t in mesh.groups)),
            "indices": len(indices),
            "draws": len(draws),
            "vertex_buffer": [vtx_at, vtx_end],
            "appended": vtx_at >= len(self.orig),
            "template_node": tmpl,
        }

    def data(self) -> bytes:
        out = bytearray(self.buf)
        _align(out, PART_ALIGN)
        return bytes(out)


# ----------------------------------------------------------- read back ---

def read_node_mesh(data: bytes, node_index: int) -> dict:
    """Decode a node's mesh back into arrays (used for verification)."""
    sc = apf_scene.parse_scene_system_part(data, outer_index=0, inner_index=0, capture_geometry=True)
    n = sc["nodes"][node_index]
    m = n["meshes"][0]
    st = m["streams"][0]
    S = st["stride"]
    V = m["vertex_count"]
    raw = np.frombuffer(data, np.uint8, V * S, st["start"]).reshape(V, S)
    out = {"positions": np.array(m["_geometry"]["positions"]), "layout": n["vertex_declarations"]}
    for decl in n["vertex_declarations"]:
        o = decl["byte_offset"]
        f = decl["format_name"]
        sem = decl["indexed_semantic"]
        col = np.ascontiguousarray(raw[:, o:o + apf_scene.FORMAT_SIZES[int(decl["format_code"], 16)]])
        if f == "snorm10_10_10":
            w = col.view(">u4").ravel().astype(np.int64)
            comps = []
            for sh in (0, 10, 20):
                v = (w >> sh) & 0x3FF
                v = np.where(v & 0x200, v - 0x400, v)
                comps.append(np.maximum(v, -511) / 511)
            out[sem] = np.stack(comps, 1)
        elif f == "float16x4":
            out[sem] = col.view(">f2").astype(float)
        elif f == "snorm16x4" or f == "snorm16x2":
            v = col.view(">i2").astype(float)
            out[sem] = np.maximum(v, -32767) / 32767
        elif f == "float32x3" and sem != "POSITION0":
            out[sem] = col.view(">f4").astype(float)
        elif f == "uint8x4":
            out[sem] = col.astype(int)
    idx = list(struct.unpack_from(f">{n['index_count']}H", data, n["index_offset"]))
    draws = []
    for k in range(n["draw_record_count"]):
        w = struct.unpack_from(">12I", data, n["draw_record_offset"] + k * DRAW_SIZE)
        draws.append({"first": w[1], "count": w[2], "material": w[8]})
        out.setdefault("tris_by_material", []).append((w[8], expand_strip(idx[w[1]:w[1] + w[2]])))
    out["draws"] = draws
    out["indices"] = idx
    return out
