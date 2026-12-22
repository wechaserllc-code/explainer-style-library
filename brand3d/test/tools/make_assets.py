"""离线素材：字体子集、颗粒、暗角、水泥贴图、Seedream 静帧拆三层（深度图）+ 去饱和（主角保色）+ 雾。
用法: python3 -I make_assets.py [fonts|grain|vignette|tex|parallax|all]
参数来自 ../STYLE.md 和原片实测（work/ref_measure.json）：暗角四角压暗约 7%（原片平坦画面 4.5–6.8%），
视差三层速度比 0.35/0.55/1.0（原片 c3 实测 0.38/0.51/1.0）。
"""
import json
import os
import sys

import cv2
import numpy as np
from fontTools import subset
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.dirname(HERE)
A = os.path.join(T, "assets")
PINGFANG = "/System/Library/AssetsV2/com_apple_MobileAsset_Font7/3419f2a427639ad8c8e139149a287865a90fa17e.asset/AssetData/PingFang.ttc"
W, H = 2560, 1440
rng = np.random.default_rng(20261217)


def fonts():
    L = json.load(open(os.path.join(T, "work", "lines.json")))
    lay = json.load(open(os.path.join(T, "work", "layout.json")))
    text = "".join(x["text"] for x in L) + "".join(lay["all_text"])
    text += "".join(chr(c) for c in range(32, 127)) + "，。：？、（）·¼＋—％$"
    os.makedirs(f"{A}/fonts", exist_ok=True)
    for idx, name in ((7, "PingFangSC-Medium-sub.ttf"), (11, "PingFangSC-Semibold-sub.ttf")):
        subset.main([PINGFANG, f"--font-number={idx}", f"--text={text}", f"--output-file={A}/fonts/{name}",
                     "--layout-features=*", "--no-hinting"])
    print("fonts", len(set(text)), "chars")


def grain(n=6, sigma=34.0):
    """1280×720 灰噪声（均值 128），轻微 0.6px 模糊像胶片颗粒；放大 2 倍叠在 1440p 上，overlay 混合。"""
    os.makedirs(f"{A}/tex", exist_ok=True)
    for i in range(n):
        g = rng.normal(0, 1, (720, 1280)).astype(np.float32)
        g = cv2.GaussianBlur(g, (0, 0), 0.6)
        g = g / g.std() * sigma + 128
        Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).save(f"{A}/tex/grain{i}.png", optimize=True)
    print("grain", n)


def vignette(corner=0.075):
    """黑色径向渐变，alpha 从画面中心 0 涨到四角 corner（四角 12% 小块平均压暗约 7%）。"""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
    a = np.clip((r - 0.35) / 0.65, 0, 1) ** 1.6
    a = a / a.max() * corner * 1.25
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(f"{A}/tex/vignette.png", optimize=True)
    m = 1 - a
    cw, ch = int(0.12 * W), int(0.12 * H)
    print("vignette corner patch darkening %.1f%%" % (100 * (1 - np.mean([m[:ch, :cw].mean(), m[-ch:, -cw:].mean()]))))


def tex():
    """水泥地面、墙面贴图（灰度反照率），给 Three.js 用。"""
    def noise(sz, scales):
        acc = np.zeros(sz, np.float32)
        for s, w in scales:
            n = rng.normal(0, 1, (max(2, sz[0] // s), max(2, sz[1] // s))).astype(np.float32)
            acc += cv2.resize(n, (sz[1], sz[0]), interpolation=cv2.INTER_CUBIC) * w
        return acc
    f = noise((1024, 1024), [(256, 0.5), (64, 0.35), (16, 0.25), (4, 0.18), (1, 0.12)])
    f = (f - f.mean()) / f.std()
    floor = np.clip(70 + f * 9, 0, 255)
    # 浇筑缝：每 256 px 一条细暗线
    for k in range(0, 1024, 256):
        floor[k:k + 2, :] *= 0.72
        floor[:, k:k + 2] *= 0.72
    Image.fromarray(floor.astype(np.uint8)).save(f"{A}/tex/floor.png", optimize=True)
    # 粗糙度图（绿通道）：大部分 0.5，低频斑块是积水 0.12，地面才有原片那种湿地反光
    pud = noise((1024, 1024), [(256, 0.7), (96, 0.4), (32, 0.15)])
    pud = (pud - pud.mean()) / pud.std()
    wet = np.clip((pud - 0.55) / 0.5, 0, 1)
    rough = 0.5 - 0.38 * wet
    Image.fromarray((rough * 255).astype(np.uint8)).save(f"{A}/tex/floor_rough.png", optimize=True)
    w = noise((512, 1024), [(128, 0.5), (32, 0.4), (8, 0.25), (2, 0.15)])
    w = (w - w.mean()) / w.std()
    wall = np.clip(36 + w * 7, 0, 255)
    # 竖向水渍 + 两条横向管线
    for x in rng.integers(0, 1024, 18):
        wall[:, x:x + 3] *= 0.9
    for yy in (150, 168):
        wall[yy:yy + 5, :] = 30
    # 墙面不吃实时光，亮度直接烤进去：上中部被顶灯照亮，往下渐暗（原片 c1 墙面约 #2a–#35）
    yy = np.linspace(0, 1, 512)[:, None]
    wall *= np.clip(1.0 - 0.55 * np.clip((yy - 0.35) / 0.65, 0, 1) - 0.25 * np.clip((0.12 - yy) / 0.12, 0, 1), 0, 1)
    Image.fromarray(wall.astype(np.uint8)).save(f"{A}/tex/wall.png", optimize=True)
    print("tex floor/floor_rough/wall")


def hero():
    """主角写实用的细节贴图（修补，2026-12-18）：面包外皮的斑驳颜色和起伏、面心气孔、香肠肠衣、纸杯纸纹。
    全部是代码生成的周期噪声（四边能接上），法线贴图按 OpenGL 约定（绿通道朝上，Three.js 默认）。不超过 1024。"""
    def pnoise(shape, sigma):
        n = rng.normal(0, 1, shape)
        ky = np.fft.fftfreq(shape[0])[:, None]
        kx = np.fft.fftfreq(shape[1])[None, :]
        g = np.exp(-2 * np.pi ** 2 * sigma ** 2 * (kx ** 2 + ky ** 2))
        o = np.real(np.fft.ifft2(np.fft.fft2(n) * g))
        return (o - o.mean()) / o.std()

    def normal_png(h, strength, name):
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
        gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
        n = np.dstack([-gx * strength, gy * strength, np.ones_like(h)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(f"{A}/tex/{name}", optimize=True)

    os.makedirs(f"{A}/tex", exist_ok=True)
    # 面包外皮（u 沿长度、v 绕截面，2:1）：大块起伏 + 细小鼓包 + 稀疏的小气泡
    sh = (512, 1024)
    lump, fine = pnoise(sh, 14), pnoise(sh, 2.2)
    blist = np.clip(pnoise(sh, 4) - 1.6, 0, None)
    normal_png(0.55 * lump + 0.30 * fine + 1.2 * blist, 0.9, "crust_n.png")
    # 外皮颜色乘子：烤色不匀（大斑 ±8%）+ 深色小麻点，乘在顶点色上
    mott = pnoise(sh, 22)
    frk = np.clip(pnoise(sh, 1.6) - 2.2, 0, None)
    k = np.clip(1.0 - 0.08 * mott - 0.25 * frk, 0.6, 1.12) / 1.12
    col = np.dstack([k, k * 0.97, k * 0.93]) * 255
    Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)).save(f"{A}/tex/crust_c.png", optimize=True)
    # 面心：气孔是一个个小凹坑
    sh = (512, 512)
    pores = np.clip(pnoise(sh, 2.5) - 0.9, 0, None)
    normal_png(-1.4 * pores + 0.25 * pnoise(sh, 1.0), 1.0, "crumb_n.png")
    # 香肠肠衣：很细的颗粒 + 沿长度方向的浅皱
    sh = (256, 1024)
    wr = pnoise((256, 64), 3)
    wr = cv2.resize(wr, (1024, 256), interpolation=cv2.INTER_CUBIC)
    normal_png(0.35 * pnoise(sh, 1.3) + 0.6 * wr, 0.8, "sausage_n.png")
    # 纸杯纸纹：极细
    normal_png(pnoise((512, 512), 0.9), 0.35, "paper_n.png")
    print("hero crust_n/crust_c/crumb_n/sausage_n/paper_n")


def parallax():
    src = cv2.imread(f"{A}/img/src/p1.png")
    d = np.array(Image.open(os.path.join(T, "work", "p1_depth.png"))).astype(np.float32) / 65535
    d = cv2.GaussianBlur(d, (0, 0), 1.5)
    t_fg, t_mg = 0.40, 0.19
    fg = (d >= t_fg).astype(np.float32)
    mg = ((d >= t_mg) & (d < t_fg)).astype(np.uint8)
    mg = cv2.morphologyEx(mg, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(mg, 8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] > 4000
    mg = keep[lab].astype(np.float32)
    # 去饱和：主角（热狗、杯子上的红带、芥末）保色，其余饱和度 ×0.3
    hsv = cv2.cvtColor(src, cv2.COLOR_BGR2HSV).astype(np.float32)
    hero = np.zeros((H, W), np.float32)
    hero[int(0.28 * H):int(0.82 * H), int(0.03 * W):int(0.42 * W)] = 1
    hero *= (fg > 0.5) * (hsv[..., 1] > 45)
    hero = cv2.dilate(hero, np.ones((9, 9), np.uint8))
    hero = cv2.GaussianBlur(hero, (0, 0), 3)
    k = 0.3 + 0.7 * hero
    hsv[..., 1] *= k
    g = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
    # 环境压暗：非主角像素 gamma 1.2 再 ×0.85（第 1 轮暗部底色 #1F2021，比说明书 #0A0B0D 亮，ΔE 5.6）
    gd = 255 * (g.astype(np.float32) / 255) ** 1.2 * 0.85
    g = (hero[..., None] * g + (1 - hero[..., None]) * gd).astype(np.uint8)
    # 远层：把中、近层挖掉后补洞（半分辨率 Telea），再模糊 6px，压暗 15%
    hole = cv2.dilate(((fg + mg) > 0.5).astype(np.uint8), np.ones((25, 25), np.uint8))
    small = cv2.resize(g, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    hs = cv2.resize(hole, (W // 2, H // 2), interpolation=cv2.INTER_NEAREST)
    fill = cv2.inpaint(small, hs, 12, cv2.INPAINT_TELEA)
    fill = cv2.resize(fill, (W, H), interpolation=cv2.INTER_CUBIC)
    bg = np.where(hole[..., None] > 0, fill, g)
    bg = cv2.GaussianBlur(bg, (0, 0), 3.0)
    bg = (bg.astype(np.float32) * 0.85).astype(np.uint8)
    # 中层：边缘羽化 3px，轻模糊 1px；近层：羽化 1.5px，不糊
    a_mg = cv2.GaussianBlur(mg, (0, 0), 3.0)
    a_fg = cv2.GaussianBlur(fg, (0, 0), 1.5)
    mid = cv2.GaussianBlur(g, (0, 0), 1.0)
    out = os.path.join(A, "img")
    cv2.imwrite(f"{out}/par_l0.jpg", bg, [cv2.IMWRITE_JPEG_QUALITY, 92])
    for name, img, a in (("par_l1.png", mid, a_mg), ("par_l2.png", g, a_fg)):
        rgba = np.dstack([img[..., ::-1], np.clip(a * 255, 0, 255).astype(np.uint8)])
        Image.fromarray(rgba, "RGBA").save(f"{out}/{name}", optimize=True)
    # 雾：低频噪声的冷灰烟带，主要在画面中段（远层和中层之间），alpha ≤ 0.16
    n = np.zeros((H // 8, W // 4), np.float32)
    for s, wgt in ((24, 0.6), (8, 0.3), (3, 0.15)):
        r = rng.normal(0, 1, (max(2, n.shape[0] // s), max(2, n.shape[1] // s))).astype(np.float32)
        n += cv2.resize(r, (n.shape[1], n.shape[0]), interpolation=cv2.INTER_CUBIC) * wgt
    n = cv2.resize(n, (W + 512, H), interpolation=cv2.INTER_CUBIC)
    n = (n - n.min()) / (n.max() - n.min())
    yy = np.linspace(0, 1, H)[:, None]
    band = np.exp(-((yy - 0.45) / 0.22) ** 2)
    alpha = np.clip((n - 0.35) / 0.65, 0, 1) * band * 0.16
    fog = np.zeros((H, W + 512, 4), np.uint8)
    fog[..., :3] = (150, 154, 160)
    fog[..., 3] = (alpha * 255).astype(np.uint8)
    Image.fromarray(fog, "RGBA").save(f"{out}/fog.png", optimize=True)
    # 检查用：高饱和像素占比（S>90 且 V>90）
    comp = g.astype(np.float32)
    hs2 = cv2.cvtColor(cv2.resize(g, (320, 180)), cv2.COLOR_BGR2HSV)
    print("parallax layers written; high-sat share %.2f%%" % (100 * ((hs2[..., 1] > 90) & (hs2[..., 2] > 90)).mean()),
          "fg %.0f%% mg %.0f%%" % (fg.mean() * 100, mg.mean() * 100))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in (("fonts", fonts), ("grain", grain), ("vignette", vignette), ("tex", tex), ("hero", hero), ("parallax", parallax)):
        if what in (name, "all"):
            fn()
