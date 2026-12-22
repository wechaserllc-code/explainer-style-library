"""crime3d 试样的离线素材：字体子集、颗粒、暗角、地图分层贴图、静帧调色、证据板贴图和卡片、标签底和人名显影遮罩。
用法: python3 -I make_assets.py [fonts|grain|vignette|maps|stills|board|masks|all]
地图底图只用公有领域数据：Natural Earth（陆地、湖泊、州界、晕渲地形 SR_50M）、美国人口普查局 2023 县界 500k。
数字依据：海陆颜色、发光、暗角、颗粒来自原片实测（work/ref_measure.json、work/ref_base.json），见 ../compare/对照表.md。
"""
import json
import math
import os
import sys

import cv2
import numpy as np
from fontTools import subset
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo  # noqa: E402

T = os.path.dirname(HERE)
A = os.path.join(T, "assets")
DL = os.path.join(T, "dl")
PINGFANG = "/System/Library/AssetsV2/com_apple_MobileAsset_Font7/3419f2a427639ad8c8e139149a287865a90fa17e.asset/AssetData/PingFang.ttc"
SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
W, H = 2560, 1440
rng = np.random.default_rng(20261217)

# 地图配色（原片 c3 实测：陆地 #A9AF96，海 #032D2E–#042E2F；重点区深绿；路线核心 #D3364A）
LAND = np.array([0xB5, 0xBB, 0xA1], np.float32)  # r3：渲染后整帧中位要落到原片 #A9AF96（暗角会压暗一截）
# 修补（12-18）：海按离岸公里数渐变（各层同一个公里数，真比例叠层时颜色对得上）；近岸只比远海亮一点，
# 第 2 层的水几乎全在离岸 5 公里内，近岸色就是第 2 层的海色（r3 近岸 #05484A 渲出来 #104642，太亮）。
# 渲染 + 视频编解码会把深青抬红、压蓝（r3 贴图 #012224 → 成片 #0B2D2A），贴图比目标 #032D2E 更青更蓝。
SEA_NEAR = np.array([0x00, 0x2F, 0x37], np.float32)
SEA_FAR = np.array([0x00, 0x27, 0x30], np.float32)
# 修补：重点区压成近黑的深绿、偏青（原片 c3 绿区中位 #384134、四分之一位 #213629），r3 的橄榄绿太亮太黄
FOCUS_DARK = np.array([0x0E, 0x20, 0x18], np.float32)
FOCUS_LITE = np.array([0x38, 0x56, 0x44], np.float32)
DEG = math.pi / 180
S_WORLD = 100.0  # 世界坐标 = Web Mercator 弧度 × 100


def save_rgb(path, rgb, q=None):
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    if path.endswith(".jpg"):
        img.save(path, quality=q or 92)
    else:
        img.save(path, optimize=True)


# ---------------- 字体 ----------------
def fonts():
    L = json.load(open(os.path.join(T, "work", "lines.json")))
    lay = json.load(open(os.path.join(T, "work", "layout.json")))
    text = "".join(x["text"] for x in L) + "".join(lay["all_text"])
    text += "".join(chr(c) for c in range(32, 127)) + "，。：？、（）·—％$《》“”"
    os.makedirs(f"{A}/fonts", exist_ok=True)
    jobs = [(PINGFANG, 7, "PingFangSC-Medium-sub.ttf"), (PINGFANG, 11, "PingFangSC-Semibold-sub.ttf"), (SONGTI, 1, "SongtiSC-Bold-sub.ttf")]
    for src, idx, name in jobs:
        subset.main([src, f"--font-number={idx}", f"--text={text}", f"--output-file={A}/fonts/{name}", "--layout-features=*", "--no-hinting"])
    print("fonts", len(set(text)), "chars")


# ---------------- 颗粒、暗角 ----------------
def grain(n=6, sigma=34.0):
    """1280×720 灰噪声（均值 128），0.6px 模糊像胶片颗粒；放大 2 倍叠在 1440p 上，overlay 混合（同 brand3d）。"""
    os.makedirs(f"{A}/tex", exist_ok=True)
    for i in range(n):
        g = rng.normal(0, 1, (720, 1280)).astype(np.float32)
        g = cv2.GaussianBlur(g, (0, 0), 0.6)
        g = g / g.std() * sigma + 128
        Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).save(f"{A}/tex/grain{i}.png", optimize=True)
    print("grain", n)


def vignette(corner=0.46):
    """黑色径向渐变，alpha 从中心 0 涨到四角；四角 12% 小块平均压暗约 corner×0.93（原片 c2 实测 43%）。"""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
    a = np.clip((r - 0.30) / 0.70, 0, 1) ** 1.5
    a = a / a.max() * corner * 1.18
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 3] = np.clip(a * 255, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(f"{A}/tex/vignette.png", optimize=True)
    m = 1 - a
    cw, ch = int(0.12 * W), int(0.12 * H)
    print("vignette corner patch darkening %.1f%%" % (100 * (1 - np.mean([m[:ch, :cw].mean(), m[-ch:, -cw:].mean()]))))


# ---------------- 地图 ----------------
def fbm(h, w, scales, amps, seed):
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    for s, a in zip(scales, amps):
        n = r.standard_normal((max(2, h // s), max(2, w // s))).astype(np.float32)
        out += a * cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
    return out / (out.std() + 1e-6)


def relief(G, sr):
    """SR_50M 晕渲（平地≈206）按瓦片的经纬网格重采样，返回相对亮度（平地=1）。"""
    xs = np.arange(G.W) + 0.5
    ys = np.arange(G.H) + 0.5
    lon, _ = G.lonlat(xs, np.zeros_like(xs))
    _, lat = G.lonlat(np.zeros_like(ys), ys)
    mx = np.tile(((lon + 180) / 360 * sr.shape[1] - 0.5).astype(np.float32), (G.H, 1))
    my = np.tile(((90 - lat) / 180 * sr.shape[0] - 0.5).astype(np.float32)[:, None], (1, G.W))
    v = cv2.remap(sr.astype(np.float32), mx, my, cv2.INTER_CUBIC)
    return np.clip(v / 206.0, 0.45, 1.25)


def map_tile(name, bbox, width, land, lakes, focus, sr, seed, sea_km=40.0, feather=0.0, halo_px=22, relief_gain=1.0):
    """一张真比例瓦片（修补 12-18）：所有瓦片放在同一个世界坐标里、按视野宽度切换，层与层的海岸线对得上，没有两套海岸线的叠影。
    海按离岸公里数渐变（各层同一个公里数）；陆地米灰 × 晕渲 × 细地形纹；重点区近黑深绿卫星图质感 + 陆地上一圈外暗影；
    不画州界县界（原片 c3 陆地上没有界线）。"""
    G = geo.Frame(*bbox, width)
    h, w = G.H, G.W
    lm = np.zeros((h, w), np.uint8)
    for rings in land:
        G.fill(lm, rings, 255)
    for rings in lakes:
        G.fill(lm, rings, 0)
    fm = np.zeros((h, w), np.uint8)
    for rings in focus:
        G.fill(fm, rings, 255)
    fm = cv2.bitwise_and(fm, lm)
    landf = (lm.astype(np.float32) / 255)[..., None]
    focf = (fm.astype(np.float32) / 255)[..., None]
    km_px = (bbox[2] - bbox[0]) / w * 111.32 * math.cos(math.radians((bbox[1] + bbox[3]) / 2))
    rel = relief(G, sr)
    rel = 1 + (rel - 1) * relief_gain
    paper = fbm(h, w, (2, 5, 13), (0.5, 0.35, 0.25), seed)
    big = fbm(h, w, (60, 200), (0.6, 0.4), seed + 1)
    # 细地形纹：fbm 高度场打一遍左上来的光（SR_50M 每度 30 像素，近景放大后是一片糊，原片近景陆地纹理很碎）
    hf = fbm(h, w, (3, 8, 22), (0.45, 0.35, 0.2), seed + 3)
    sh = -cv2.Sobel(hf, cv2.CV_32F, 1, 0, ksize=3) - cv2.Sobel(hf, cv2.CV_32F, 0, 1, ksize=3)
    tex = (1 + 0.05 * np.clip(sh / (sh.std() + 1e-6), -3, 3))[..., None]
    # 海：离岸越远越深（按公里），加一点纸纹
    dist = cv2.distanceTransform((lm < 128).astype(np.uint8), cv2.DIST_L2, 5) * km_px
    depth = (1 - np.exp(-dist / sea_km))[..., None]
    sea = SEA_NEAR * (1 - depth) + SEA_FAR * depth
    sea = sea * (1 + 0.035 * paper[..., None] + 0.03 * big[..., None])
    # 陆地：米灰 × 晕渲 × 细地形纹 × 纸纹
    landc = LAND * (rel[..., None] ** 1.1) * tex * (1 + 0.028 * paper[..., None] + 0.02 * big[..., None])
    # 重点区：近黑深绿卫星图质感（多尺度团块 + 晕渲 + 地形纹）
    sat = fbm(h, w, (4, 11, 30, 80), (0.3, 0.3, 0.25, 0.15), seed + 2)
    k = np.clip(0.42 + 0.26 * sat, 0, 1)[..., None]
    greenc = (FOCUS_DARK * (1 - k) + FOCUS_LITE * k) * (rel[..., None] ** 1.4) * tex
    # 重点区外圈：陆地上一圈暗影（原片 c3 的 Sinaloa、Tapalpa 都带）
    if halo_px > 0:
        d_out = cv2.distanceTransform((fm < 128).astype(np.uint8), cv2.DIST_L2, 5)
        halo = (np.exp(-d_out / halo_px) * (fm < 128))[..., None]
        landc = landc * (1 - 0.45 * halo)
    landc = landc * (1 - focf) + greenc * focf
    # 海岸往里 3px 压暗一点，轮廓清楚
    edge = (lm.astype(np.float32) - cv2.erode(lm, np.ones((5, 5), np.uint8)).astype(np.float32)) / 255
    landc = landc * (1 - 0.18 * edge[..., None])
    img = sea * (1 - landf) + landc * landf
    # 重点区边缘：一圈更深的描边
    fe = (fm.astype(np.float32) - cv2.erode(fm, np.ones((5, 5), np.uint8)).astype(np.float32)) / 255
    img = img * (1 - 0.35 * fe[..., None])
    out = f"{A}/map/{name}.png"
    if feather > 0:
        fy = np.minimum(np.arange(h), np.arange(h)[::-1]) / (feather * h)
        fx = np.minimum(np.arange(w), np.arange(w)[::-1]) / (feather * w)
        al = np.clip(np.minimum(fy[:, None], fx[None, :]), 0, 1)
        al = al * al * (3 - 2 * al)
        rgba = np.dstack([np.clip(img, 0, 255), al * 255]).astype(np.uint8)
        Image.fromarray(rgba, "RGBA").save(out, optimize=True)
    else:
        save_rgb(out, img)
    x0, y0 = geo.merc(bbox[0], bbox[1])
    x1, y1 = geo.merc(bbox[2], bbox[3])
    print(name, w, h)
    return {"x0": float(x0 * S_WORLD), "x1": float(x1 * S_WORLD), "y0": float(y0 * S_WORLD), "y1": float(y1 * S_WORLD), "w": w, "h": h, "alpha": feather > 0}


def maps():
    """修补（12-18）：五张瓦片都按真比例放在同一个世界里（不再把第 2 层放大 40 倍），摄影机一路推进去，按视野宽度换细的那张：
    t1a 美国东部底（1:50m）→ t1b 美国东北（1:10m，开场取景）→ t1c 纽约周边（县界 500k + 大水面）→ t2a 纽约市一带 → t2b 曼哈顿北、布朗克斯。
    重点区：t1 三张是纽约州，t2 两张换成曼哈顿 + 布朗克斯（换在推镜最快的那几帧里）。"""
    import glob
    os.makedirs(f"{A}/map", exist_ok=True)
    sr = cv2.imread(f"{DL}/sr50/SR_50M.tif", cv2.IMREAD_UNCHANGED)
    meta = {}
    ny50 = [r for p, r, k in geo.geojson_rings(f"{DL}/ne_50m_admin_1_states_provinces.geojson", keep=lambda p: p.get("name") == "New York" and p.get("iso_a2") == "US")]
    # t1a：美国东部大范围（Natural Earth 1:50m），只在画面边上、远处露一点
    b = (-100, 22, -50, 54)
    land = [r for p, r, k in geo.geojson_rings(f"{DL}/ne_50m_land.geojson", bbox=b)]
    lakes = [r for p, r, k in geo.geojson_rings(f"{DL}/ne_50m_lakes.geojson", bbox=b)]
    meta["t1a"] = map_tile("t1a", b, 2048, land, lakes, ny50, sr, 11, halo_px=10)
    # t1b：美国东北（Natural Earth 1:10m 陆地和湖），开场 15° 宽的取景在它里面（每度 178 像素）
    b = (-84, 34, -61, 47.2)
    land = [r for p, r, k in geo.geojson_rings(f"{DL}/ne_10m_land.geojson", bbox=b)]
    lakes = [r for p, r, k in geo.geojson_rings(f"{DL}/ne_10m_lakes.geojson", bbox=b)]
    meta["t1b"] = map_tile("t1b", b, 4096, land, lakes, ny50, sr, 12, feather=0.05, halo_px=22)
    # t1c：纽约周边（人口普查局县界 500k，海岸已裁到岸线；哈德逊河这类大水面用 TIGER 水域面挖掉），每度 602 像素
    bc = (-77.2, 39.3, -70.4, 42.4)
    rec = geo.read_shp(f"{DL}/census/cb_2023_us_county_500k", bbox=bc)
    land = [rs for p, rs in rec]
    ny = [rs for p, rs in rec if p["STATEFP"] == "36"]
    water = []
    for shp in sorted(glob.glob(f"{DL}/tiger/*_areawater.shp")):
        water += [(float(p.get("AWATER") or 0), rs) for p, rs in geo.read_shp(shp[:-4], bbox=bc)]
    meta["t1c"] = map_tile("t1c", bc, 4096, land, [rs for a, rs in water if a > 2e6], ny, sr, 13, feather=0.06, halo_px=22, relief_gain=0.8)
    # t2a / t2b：纽约市一带、曼哈顿北 + 布朗克斯；县界 500k 把哈德逊河、东河、哈莱姆河算成陆地 → TIGER 2023 水域面挖掉
    foc = [rs for p, rs in rec if p["STATEFP"] == "36" and p["COUNTYFP"] in ("005", "061")]
    b = (-74.75, 40.40, -72.95, 41.30)
    meta["t2a"] = map_tile("t2a", b, 3072, land, [rs for a, rs in water if a > 1.5e6], foc, sr, 21, feather=0.06, halo_px=20, relief_gain=0.6)  # 小水塘不挖：落地画面里一片黑点，原片陆地很干净
    b = (-74.18, 40.68, -73.58, 41.00)
    meta["t2b"] = map_tile("t2b", b, 4096, land, [rs for a, rs in water if a > 2e5], foc, sr, 22, feather=0.06, halo_px=14, relief_gain=0.6)
    json.dump(meta, open(f"{A}/map/meta.json", "w"), indent=1)


# ---------------- 静帧调色 ----------------
def cold_grade(bgr, sat=0.72, lift=(0x16, 0x14, 0x11), red_keep=True, red_sat=1.0):
    """冷雾调色：整体去饱和（红色保留）、暗部抬到原片暗部底色（c1 实测 #111416 附近）。输入输出 BGR uint8。"""
    f = bgr.astype(np.float32) / 255
    lum = (f @ np.array([0.114, 0.587, 0.299], np.float32))[..., None]
    s = np.full(lum.shape, sat, np.float32)
    if red_keep:
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        red = (((hsv[..., 0] <= 8) | (hsv[..., 0] >= 172)) & (hsv[..., 1] > 70)).astype(np.float32)
        red = cv2.GaussianBlur(red, (0, 0), 3)[..., None]
        s = s * (1 - red) + red_sat * red
    f = lum + (f - lum) * s
    lb = np.array(lift, np.float32) / 255
    f = lb + f * (1 - lb)
    return np.clip(f * 255, 0, 255).astype(np.uint8)


def radial_ca(bgr, k=0.0027):
    """径向色差：红通道以画面中心放大 (1+k)、蓝通道缩小 (1-k)；k=0.0027 时画面 ±31%W 处红相对蓝错 ±4.3px，
    成片缩到原片分辨率（640p）后用 measure.py 量到约 ±3.4px（原片 c2 人名镜头实测 ±3.38）。"""
    h, w = bgr.shape[:2]
    out = bgr.copy()
    for ch, s in ((2, 1 + k), (0, 1 - k)):
        M = np.array([[s, 0, (1 - s) * w / 2], [0, s, (1 - s) * h / 2]], np.float32)
        out[..., ch] = cv2.warpAffine(bgr[..., ch], M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return out


def name_grade(bgr, sat=0.45, red_sat=0.05, knee=0.06, comp=0.35, gain=1.0, lift=(0x12, 0x10, 0x0C)):
    """人名镜头背景（修补 12-18）：原片 c2 人名镜头几乎没有红（红像素 0.25%）、暗（平均亮度 29.6，暗像素 88%）。
    红光整片去饱和（不再留血红轮廓光）、亮度超过 knee 的雾和门口亮光按 comp 软压、暗部抬到原片暗部底色 #0D1214 附近。输入输出 BGR。"""
    f = bgr.astype(np.float32) / 255
    wl = np.array([0.114, 0.587, 0.299], np.float32)
    lum = (f @ wl)[..., None]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    red = (((hsv[..., 0] <= 12) | (hsv[..., 0] >= 165)) & (hsv[..., 1] > 40)).astype(np.float32)
    red = cv2.GaussianBlur(red, (0, 0), 4)[..., None]
    f = lum + (f - lum) * (sat * (1 - red) + red_sat * red)
    l2 = (f @ wl)[..., None]
    nl = np.where(l2 > knee, knee + (l2 - knee) * comp, l2)
    f = f * (nl / np.maximum(l2, 1e-4)) * gain
    lb = np.array(lift, np.float32) / 255
    f = lb + f * (1 - lb)
    return np.clip(f * 255, 0, 255).astype(np.uint8)


def stills():
    os.makedirs(f"{A}/img", exist_ok=True)
    src = f"{A}/img/src"
    a = cv2.imread(f"{src}/s_bronx_aerial.png")
    cv2.imwrite(f"{A}/img/aerial.jpg", cold_grade(a, sat=0.7), [cv2.IMWRITE_JPEG_QUALITY, 92])
    g = cv2.imread(f"{src}/s_garage.png")
    # 修补：去红、压暗（原片 c2 人名段平均亮度 29.6、中心 31）+ 整幅镜头式径向色差（红通道放大、蓝通道缩小，k 见 radial_ca）
    cv2.imwrite(f"{A}/img/garage.jpg", radial_ca(name_grade(g, gain=0.72, comp=0.25, knee=0.05), k=0.0027), [cv2.IMWRITE_JPEG_QUALITY, 92])
    print("stills ok")


# ---------------- 证据板 ----------------
def normal_from_height(hgt, strength):
    gx = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(hgt, cv2.CV_32F, 0, 1, ksize=3)
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(hgt)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


def paper(h, w, base, seed):
    n1 = fbm(h, w, (2, 6), (0.6, 0.4), seed)
    n2 = fbm(h, w, (40, 160), (0.6, 0.4), seed + 1)
    img = np.array(base, np.float32)[None, None, :] * (1 + 0.025 * n1[..., None] + 0.035 * n2[..., None])
    # 边缘发黄一点
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    e = np.minimum(np.minimum(x, w - 1 - x) / w, np.minimum(y, h - 1 - y) / h)
    tint = np.clip(1 - e / 0.06, 0, 1)[..., None]
    return img * (1 - 0.10 * tint) + np.array([150, 120, 70], np.float32) * 0.10 * tint


def card(name, lines, seed, size=(1200, 720)):
    """我们自己打的索引卡（现代中文笔记，不冒充历史文件）。lines: [(文字, 字号, 颜色, y)]"""
    w, h = size
    img = Image.fromarray(np.clip(paper(h, w, (222, 216, 200), seed), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for yy in range(170, h - 40, 74):  # 淡蓝横线（索引卡）
        d.line([(40, yy), (w - 40, yy)], fill=(150, 170, 185), width=2)
    for text, size_px, color, y in lines:
        f = ImageFont.truetype(SONGTI, size_px, index=1)
        d.text((70, y + 34), text, font=f, fill=color)  # 整体下移，给图钉让出上缘
    arr = np.array(img).astype(np.float32)
    # 墨色不均：轻微噪声
    arr *= (1 + 0.03 * fbm(h, w, (1, 3), (0.6, 0.4), seed + 5))[..., None]
    save_rgb(f"{A}/img/{name}.png", arr)


def board():
    os.makedirs(f"{A}/img", exist_ok=True)
    os.makedirs(f"{A}/tex", exist_ok=True)
    # 软木：Seedream 出的偏粉软木 → 压成暖棕，纹理对比加强；法线从亮度来
    c = cv2.imread(f"{A}/img/src/s_cork.png").astype(np.float32)
    c = cv2.resize(c, (2048, 1152), interpolation=cv2.INTER_AREA)
    lum = c.mean(axis=2, keepdims=True)
    detail = (lum - cv2.GaussianBlur(lum, (0, 0), 12)[..., None]) * 1.8
    target = np.array([70, 88, 108], np.float32)  # BGR，暖棕（r3 降饱和：r2 高饱和像素 28%，原片证据板 12%）
    big = fbm(1152, 2048, (90, 300), (0.6, 0.4), 31)[..., None]
    corkc = target * (1 + 0.06 * big) + detail
    cv2.imwrite(f"{A}/tex/cork.jpg", np.clip(corkc, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 90])
    hgt = cv2.GaussianBlur(lum[..., 0] / 255, (0, 0), 1.0)
    cv2.imwrite(f"{A}/tex/cork_n.png", cv2.cvtColor(normal_from_height(hgt, 6.0), cv2.COLOR_RGB2BGR))
    # 纸张法线（卡片、剪报共用）
    ph = fbm(512, 512, (1, 3, 9), (0.5, 0.3, 0.2), 41)
    cv2.imwrite(f"{A}/tex/paper_n.png", cv2.cvtColor(normal_from_height(ph * 0.02, 8.0), cv2.COLOR_RGB2BGR))
    # 金券：维基共享 PMG 评级照片，只裁钞票本身（去掉评级标签和塑封边）
    g = cv2.imread(f"{DL}/gc10_pmg.jpg")
    gray = cv2.cvtColor(g, cv2.COLOR_BGR2GRAY)
    sub = gray[380:, :]
    dark = (sub < 110).astype(np.uint8)
    cols = np.where(dark.sum(0) > 0.25 * sub.shape[0])[0]
    rows = np.where(dark.sum(1) > 0.25 * sub.shape[1])[0]
    x0, x1 = cols.min(), cols.max()
    y0, y1 = rows.min() + 380, rows.max() + 380
    m = int(0.022 * (x1 - x0))
    crop = g[max(0, y0 - m):y1 + m, max(0, x0 - m):x1 + m]
    cv2.imwrite(f"{A}/img/gc10.jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 93])
    print("gc10 crop", crop.shape, (x0, y0, x1, y1))
    # 1933 年行政令 6102 号告示：原图照用
    e = cv2.imread(f"{DL}/eo6102.jpg")
    cv2.imwrite(f"{A}/img/eo6102.jpg", e, [cv2.IMWRITE_JPEG_QUALITY, 93])
    ink = (34, 32, 28)
    card("card_ransom", [("1932 年 · 赎金", 64, ink, 40), ("编号全部登记在册", 76, ink, 190), ("其中一部分是金券", 76, ink, 338),
                         ("来源：纽约市市政档案馆", 44, (90, 86, 78), 560)], 51)
    card("card_plate", [("加油站经理抄下的车牌", 60, ink, 40), ("4U-13-41", 150, ink, 200),
                        ("1934 年 9 月 · 曼哈顿", 52, ink, 430), ("来源：《时代》1934.10.1", 44, (90, 86, 78), 560)], 52)
    card("card_addr", [("车主住址", 60, ink, 40), ("布朗克斯", 92, ink, 175), ("东 222 街 1279 号", 76, ink, 320),
                       ("车库搜出赎金 14,590 美元", 50, ink, 470), ("来源：纽约市市政档案馆", 44, (90, 86, 78), 580)], 53)
    print("board ok")


# ---------------- 标签底、显影遮罩 ----------------
def masks():
    os.makedirs(f"{A}/tex", exist_ok=True)
    # 地点日期标签的撕边胶带底（白=保留），四边毛糙
    w, h = 1024, 256
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    n = fbm(h, w, (3, 9, 27), (0.5, 0.3, 0.2), 61)
    ex = np.minimum(x, w - 1 - x) / 22.0
    ey = np.minimum(y, h - 1 - y) / 14.0
    a = np.clip(np.minimum(ex, ey) + 0.35 * n, 0, 1)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = (a * 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(f"{A}/tex/tape_mask.png", optimize=True)
    # 人名显影：中心往外长的毛边团块（遮罩放大 = 从中心往外显出来，原片 c2 实测 0.48 秒）
    w, h = 1024, 512
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2)
    n = fbm(h, w, (4, 12, 36), (0.45, 0.35, 0.2), 62)
    a = np.clip((1.0 - r + 0.18 * n) * 6, 0, 1)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., :3] = 255
    rgba[..., 3] = (a * 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(f"{A}/tex/grunge.png", optimize=True)
    print("masks ok")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in (("fonts", fonts), ("grain", grain), ("vignette", vignette), ("maps", maps), ("stills", stills), ("board", board), ("masks", masks)):
        if what in (name, "all"):
            fn()
