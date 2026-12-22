"""地图用的小工具：读 Natural Earth GeoJSON、读人口普查局 shapefile（只读多边形 + dbf 属性）、Web Mercator 投影、栅格化。
数据都是公有领域：Natural Earth（naturalearthdata.com，公有领域）、美国人口普查局 Cartographic Boundary 文件（联邦政府作品）。
"""
import json
import math
import struct

import cv2
import numpy as np


def merc(lon, lat):
    """Web Mercator（单位：弧度，x 向东、y 向北）。"""
    lon = np.asarray(lon, float)
    lat = np.clip(np.asarray(lat, float), -85, 85)
    return np.radians(lon), np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def inv_merc_y(y):
    return np.degrees(2 * np.arctan(np.exp(y)) - np.pi / 2)


def geojson_rings(path, bbox=None, keep=None):
    """返回 [(属性, [环 Nx2 lon/lat, ...]), ...]；bbox=(lon0, lat0, lon1, lat1) 只留相交的。"""
    d = json.load(open(path))
    out = []
    for ft in d["features"]:
        props = ft.get("properties") or {}
        if keep and not keep(props):
            continue
        g = ft["geometry"]
        if g is None:
            continue
        polys = []
        if g["type"] == "Polygon":
            polys = [g["coordinates"]]
        elif g["type"] == "MultiPolygon":
            polys = g["coordinates"]
        elif g["type"] in ("LineString", "MultiLineString"):
            lines = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
            for ln in lines:
                a = np.array(ln, float)
                if bbox is None or _hit(a, bbox):
                    out.append((props, [a], "line"))
            continue
        for poly in polys:
            rings = [np.array(r, float)[:, :2] for r in poly]
            if bbox is None or _hit(rings[0], bbox):
                out.append((props, rings, "poly"))
    return out


def _hit(a, bbox):
    return not (a[:, 0].max() < bbox[0] or a[:, 0].min() > bbox[2] or a[:, 1].max() < bbox[1] or a[:, 1].min() > bbox[3])


def read_shp(path_noext, bbox=None, keep=None):
    """最小 shapefile 读法：只认多边形（类型 5），属性从 .dbf 读。返回 [(属性 dict, [环 Nx2])]。"""
    dbf = open(path_noext + ".dbf", "rb").read()
    nrec, hlen, rlen = struct.unpack("<IHH", dbf[4:12])
    fields, off = [], 32
    while dbf[off] != 0x0D:
        name = dbf[off:off + 11].split(b"\0")[0].decode("latin1")
        flen = dbf[off + 16]
        fields.append((name, flen))
        off += 32
    recs = []
    for i in range(nrec):
        r = dbf[hlen + i * rlen + 1: hlen + (i + 1) * rlen]
        d, p = {}, 0
        for name, flen in fields:
            d[name] = r[p:p + flen].decode("utf-8", "ignore").strip()
            p += flen
        recs.append(d)
    shp = open(path_noext + ".shp", "rb").read()
    pos, k, out = 100, 0, []
    while pos < len(shp):
        _, clen = struct.unpack(">II", shp[pos:pos + 8])
        body = shp[pos + 8: pos + 8 + clen * 2]
        pos += 8 + clen * 2
        props = recs[k]
        k += 1
        st = struct.unpack("<i", body[:4])[0]
        if st != 5:
            continue
        xmin, ymin, xmax, ymax = struct.unpack("<4d", body[4:36])
        if bbox and (xmax < bbox[0] or xmin > bbox[2] or ymax < bbox[1] or ymin > bbox[3]):
            continue
        if keep and not keep(props):
            continue
        npart, npts = struct.unpack("<ii", body[36:44])
        parts = list(struct.unpack(f"<{npart}i", body[44:44 + 4 * npart])) + [npts]
        pts = np.frombuffer(body[44 + 4 * npart: 44 + 4 * npart + 16 * npts], dtype="<f8").reshape(-1, 2)
        rings = [pts[parts[j]:parts[j + 1]] for j in range(npart)]
        out.append((props, rings))
    return out


class Frame:
    """经纬度范围 → 像素栅格（Web Mercator）。"""

    def __init__(self, lon0, lat0, lon1, lat1, width):
        self.x0, self.y1 = merc(lon0, lat1)
        self.x1, self.y0 = merc(lon1, lat0)
        self.W = int(width)
        self.s = self.W / (self.x1 - self.x0)
        self.H = int(round((self.y1 - self.y0) * self.s))
        self.bbox = (lon0, lat0, lon1, lat1)

    def px(self, lon, lat):
        x, y = merc(lon, lat)
        return np.stack([(x - self.x0) * self.s, (self.y1 - y) * self.s], -1)

    def lonlat(self, px, py):
        x = self.x0 + np.asarray(px, float) / self.s
        y = self.y1 - np.asarray(py, float) / self.s
        return np.degrees(x), inv_merc_y(y)

    def fill(self, mask, rings, val=255, sub=4):
        """多边形按 even-odd 填（外环 + 洞），sub 倍精度抗锯齿用 cv2 的 shift。"""
        pts = [np.round(self.px(r[:, 0], r[:, 1]) * (1 << sub)).astype(np.int32) for r in rings if len(r) >= 3]
        if pts:
            cv2.fillPoly(mask, pts, val, lineType=cv2.LINE_AA, shift=sub)

    def line(self, img, ring, val, th=1, sub=4):
        p = np.round(self.px(ring[:, 0], ring[:, 1]) * (1 << sub)).astype(np.int32)
        cv2.polylines(img, [p], False, val, th, lineType=cv2.LINE_AA, shift=sub)
