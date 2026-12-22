"""量地图倾斜角：把画面里的海陆分界和 Natural Earth 陆地（Web Mercator 平面）对齐成一个单应矩阵 H，
再按“主点在画面中心、焦距未知”分解出地图平面相对镜头的倾斜角（0°=正俯视）和等效视场角。
步骤：画面里青色海面当海、其余当陆 → 先在相似变换里粗搜（多尺度模板匹配）→ 再用 ECC 求单应 → 分解。
用法: python3 -I maptilt.py <视频> <秒> <lon0,lat0,lon1,lat1 参考范围> [ne_land.geojson] [--save 对齐图.jpg]
"""
import math
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo  # noqa: E402
import measure as M  # noqa: E402


def sea_mask(f, w=640):
    s = M.small(f, w)
    hsv = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
    sea = (hsv[..., 0] >= 75) & (hsv[..., 0] <= 108) & (hsv[..., 1] > 40) & (hsv[..., 2] < 140)
    sea = sea.astype(np.uint8)
    sea = cv2.morphologyEx(sea, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    sea = cv2.morphologyEx(sea, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    return sea


def decompose(H, w, h):
    """H: 平面(参考栅格像素) → 画面像素。主点取画面中心。返回 (倾斜角°, 焦距 px, 水平视场角°)。"""
    T = np.array([[1, 0, -w / 2], [0, 1, -h / 2], [0, 0, 1]], float)
    Hc = T @ H
    h1, h2 = Hc[:, 0], Hc[:, 1]
    cands = []
    den = h1[2] * h2[2]
    if abs(den) > 1e-12:
        v = -(h1[0] * h2[0] + h1[1] * h2[1]) / den
        if v > 0:
            cands.append(v)
    den2 = h2[2] ** 2 - h1[2] ** 2
    if abs(den2) > 1e-12:
        v = (h1[0] ** 2 + h1[1] ** 2 - h2[0] ** 2 - h2[1] ** 2) / den2
        if v > 0:
            cands.append(v)
    if not cands:
        return 0.0, float("inf"), 0.0
    f = math.sqrt(np.median(cands))
    Ki = np.diag([1 / f, 1 / f, 1])
    r1, r2 = Ki @ h1, Ki @ h2
    r1, r2 = r1 / np.linalg.norm(r1), r2 / np.linalg.norm(r2)
    n = np.cross(r1, r2)
    tilt = math.degrees(math.acos(min(1, abs(n[2]) / np.linalg.norm(n))))
    return tilt, f, math.degrees(2 * math.atan(w / 2 / f))


def main():
    path, t = sys.argv[1], float(sys.argv[2])
    bb = [float(v) for v in sys.argv[3].split(",")]
    land_path = sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else os.path.join(os.path.dirname(__file__), "..", "dl", "ne_50m_land.geojson")
    save = sys.argv[sys.argv.index("--save") + 1] if "--save" in sys.argv else None
    f = M.frame_at(path, t)
    sea = sea_mask(f)
    h, w = sea.shape
    # 参考：陆地栅格（海=1）
    G = geo.Frame(bb[0], bb[1], bb[2], bb[3], 1600)
    land = np.zeros((G.H, G.W), np.uint8)
    for props, rings, kind in geo.geojson_rings(land_path, bbox=bb):
        G.fill(land, rings, 255)
    lakes = os.path.join(os.path.dirname(land_path), "ne_50m_lakes.geojson")
    if os.path.exists(lakes):
        for props, rings, kind in geo.geojson_rings(lakes, bbox=bb):
            G.fill(land, rings, 0)
    ref_sea = (land < 128).astype(np.uint8)
    # 粗搜：相似变换（只缩放 + 平移），模板 = 画面海面
    tmpl = cv2.GaussianBlur(sea.astype(np.float32), (0, 0), 2)
    best = None
    for sc in np.geomspace(0.3, 4.0, 48):
        R = cv2.resize(ref_sea.astype(np.float32), None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        if R.shape[0] < h or R.shape[1] < w:
            continue
        R = cv2.GaussianBlur(R, (0, 0), 2)
        res = cv2.matchTemplate(R, tmpl, cv2.TM_CCOEFF_NORMED)
        _, mx, _, loc = cv2.minMaxLoc(res)
        if best is None or mx > best[0]:
            best = (mx, sc, loc)
    mx, sc, (lx, ly) = best
    # 初值：画面像素 = (参考像素 * sc) - loc
    H0 = np.array([[sc, 0, -lx], [0, sc, -ly], [0, 0, 1]], np.float32)
    # ECC：input=参考(海面栅格) 经 H 变到画面坐标后对齐模板
    ref_f = cv2.GaussianBlur(ref_sea.astype(np.float32), (0, 0), 1.5)
    warp = np.linalg.inv(H0).astype(np.float32)  # ECC 的 warp 把模板坐标映到输入坐标
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-6)
    try:
        cc, warp = cv2.findTransformECC(tmpl, ref_f, warp, cv2.MOTION_HOMOGRAPHY, crit, None, 5)
    except cv2.error as e:
        print("ECC failed", e)
        cc = None
    H = np.linalg.inv(warp)  # 参考像素 → 画面像素
    H = H / H[2, 2]
    tilt, foc, fov = decompose(H, w, h)
    # 同一个 H 在画面中心的局部放大：用来和“每秒放大”对照
    print(f"t={t} coarse_score={mx:.3f} scale={sc:.3f} ecc={cc if cc is None else round(cc, 3)} tilt_deg={tilt:.1f} fov_h_deg={fov:.1f} focal_px@{w}={foc:.0f}")
    if save:
        warped = cv2.warpPerspective(ref_sea * 255, H, (w, h), flags=cv2.INTER_LINEAR)
        vis = M.small(f, w).copy()
        edges = cv2.Canny(warped, 50, 150)
        vis[edges > 0] = (0, 0, 255)
        cv2.imwrite(save, vis)


if __name__ == "__main__":
    main()
