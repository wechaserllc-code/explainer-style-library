"""生成概念卡树场景 compositions/tree.html（3D 平面 + 发光环 + 翻转落下的卡 + 折弯彩带 + 排除法）。
几何（镜头、卡的位置、彩带三段的长度和折角、连线和箭头、环的倾角）都在这里算好，写成静态 HTML；
文案、颜色、时间点都在下面几张表里，改完重跑：python3 -I tools/build_tree.py > compositions/tree.html
只用 CSS 3D（perspective + rotateX/rotateZ + preserve-3d）和 SVG，不用 WebGL。

所有东西在同一个平面上，但分三份 3D（三份一模一样的镜头，GSAP 同一条补间同时驱动），按 DOM 顺序从下往上画，
这样贴地的东西不会和地面打架、卡片永远压在环和连线上面：
  F 地面层：地面贴图、卡片影子、细连线、小标签、注释（都贴地）
  R 环层：发光环、同心细圆、环里的字
  C 卡片层：卡片（有厚度，翻转落下）和彩带（三段折弯）
"""
import math

import numpy as np
from scipy.optimize import least_squares

# ---------------- 镜头（1440p 下的 CSS 像素） ----------------
# 按原作参考帧反推（C1 第 3.5 秒）：三张卡（国会、专家会议、监护委员会）上沿都是 15.5–16°、侧边都斜 40–41°，几乎没有近大远小，是长焦；
# 环拟合成椭圆是高宽比 0.63、长轴往右下斜 25°，说明镜头还“歪着头”（roll）。三个角度一起解：倾角 51°、平面内转 −54°、歪头 25°。
PERSP = 20000         # 长焦：整幅画面里卡的角度只差 ±1.5°（原作 ±0.5°）
PHI = 51.07           # 平面倾角 rotateX
ROT_MID = -54.22      # 平面内转角 rotateZ（卡片网格的方向）
ROLL = 24.77          # 镜头歪头 rotateZ（在倾斜之后转）
ROT0, ROT1 = ROT_MID - 1.0, ROT_MID + 1.0   # 整场平面慢转 2°
S1 = 1.16             # 收尾时推近到 1.16 倍（用 translateZ 推，不用 scale：GSAP 的 scale 不管 z，彩带会被压扁）
ZC1 = PERSP * (1 - 1 / S1)
RING_AT = (1331, 715)  # 开场环心在画面 (52%W, 49.7%H)，和原作参考帧一样（椭圆拟合的圆心）
HERO_AT = (1640, 640)  # 收尾时“会员费”卡中心落在这里
DUR = 8.0
PAN_T0 = 2.6          # 平移从“抵掉”这一刻才开始（之前只有慢转和慢推），排除法那几秒整张图都在画面里
T_LAYOUT = 1.4        # 按这一刻的镜头摆卡（卡都落地了）

# ---------------- 发光环（R 层） ----------------
RING_R = 341          # 亮环半径（平面像素）：投影后是高宽比 0.63、长轴往右下斜 25° 的椭圆；亮带拟合长轴 ≈ 28%W（原作 28.1%W）
RING_IMG = 990        # 环图贴图尺寸（1800 px 图里亮环半径 620 → 0.55 倍）
RING_EDGE = 366       # 彩带、连线从亮环外沿这个半径接出去
RING_PSI = 5.32       # 环里的字在平面内比卡片网格多转 5.3°：原作环里字的基线斜 11°，比卡片上沿的 16° 平一点
HALO_R = [455, 540, 660, 820, 1010]   # 同心细圆
OFF = 2400            # 平面容器 4800×4800，环心在 (2400, 2400)

# ---------------- 卡片（C 层） ----------------
# id, 中文, 英文, 配色, 目标画面中心（像素；默认是 T_LAYOUT 时刻，写成 (x, y, t) 就是 t 时刻）, 宽, 高, 注释大字, 注释小字, 注释位置, 对齐
# 排法照原作参考帧的格局：左上“国会”位、上方“专家会议”位、右边“监护委员会”位、左边“内阁”位、左下“基金会”位、右上出画的一张；
# “金星会员”开场在画外右边，镜头推过去才露出来，收尾时在“会员费”右边
# 尺寸按原作反推（平面像素）：监护委员会 617×435，专家会议 506×357，国会 427×296，长宽比都是 1.42
CARDS = [
    ("c1", "商品毛利", "Merchandise Margin", "teal", (1010, 235), 506, 357, "300.3 亿", "净销售额 − 商品成本", "right", "left"),
    ("c2", "运营开支", "SG&amp;A Expenses", "maroon", (440, 850), 506, 357, "249.7 亿", "销售、管理和一般费用", "above", "left"),
    ("c3", "会员费", "Membership Fees", "green", (2074, 518), 617, 435, "53.2 亿", "占营业利润 51%", "above", "center"),
    ("c4", "净销售额", "Net Sales", "teal", (330, 345), 427, 296, "2699 亿", "", "above", "left"),
    ("c5", "净利润", "Net Income", "green", (680, 1115), 427, 296, "81.0 亿", "", "right", "left"),
    ("c6", "金星会员", "Gold Star", "purple", (2250, 1000, 8.0), 427, 296, "$65 / 年", "美国、加拿大", "below", "center"),
    ("c7", "行政会员", "Executive", "purple", (2500, 250), 427, 296, "$130 / 年", "美国、加拿大", "below", "center"),
]
CARD_T = 14           # 卡片厚度
COLORS = {            # 卡面渐变（左上 → 右下）、侧边颜色、卡边颜色。取色：原作参考帧卡面中位色（青 #3A5D70，酒红 #541A30，绿 #395642→#2B493F）
    "teal": ("#4a7a82", "#2f5770", "#253f60", "#16283a", "#d9e5cf"),     # 原作青卡的边 #DBE6CD、#CEDCDD：偏青白
    "maroon": ("#6a1c46", "#55163a", "#3e0f28", "#24081a", "#dcc2b2"),   # 原作酒红卡的边 #D5BDAF：偏粉白
    "green": ("#44705a", "#355d47", "#284a3b", "#16291f", "#dfe6c8"),
    "purple": ("#2a1a4a", "#1c1236", "#120c24", "#0b0716", "#d9cfe2"),
}

# ---------------- 彩带（C 层，环 → 三张主卡） ----------------
RIBBONS = [("r1", "c1"), ("r2", "c2"), ("r3", "c3")]
RIB_W = 116           # 带宽
RIB_H = 110           # 拱起高度
RIB_BETA = 62         # 起落段和地面的夹角

# ---------------- 细连线和小标签（F 层） ----------------
# id, 起点（卡或 ring）, 终点卡, 标签, 虚线, 弯曲（垂直于连线的偏移）, 标签在线上的位置（0 起点 – 1 终点）
LINKS = [
    ("l1", "c4", "c1", "减商品成本", False, 0, 0.56),
    ("l2", "ring", "c5", "税 / <em>利息</em>", False, 0, 0.2),
    ("l3", "c6", "c3", "年费", False, 0, 0.3),
    ("l4", "c7", "c3", "年费", False, 0, 0.42),
    ("l5", "c2", "c1", "抵掉 <em>83%</em>", True, 0, 0.5),
]

# ---------------- 时间点（场景内秒；配音 v6 在 0.30 开口，v7 在 3.80） ----------------
DROP = {"c1": 0.00, "c2": 0.15, "c3": 0.30, "c4": 0.45, "c5": 0.60, "c6": 0.75, "c7": 0.90}
RIB_T = {"r1": 0.35, "r2": 0.50, "r3": 0.65}
LINK_T = {"l1": 0.95, "l2": 1.10, "l3": 1.25, "l4": 1.40, "l5": 1.55}
EXCLUDE = 2.60        # “抵掉”：商品毛利、运营开支变灰、打叉
EXCLUDED = ["c1", "c2"]
HERO = 3.90           # “会员费”：亮金边、抬起、彩带变亮
ARC = 5.60            # “撑起了营业利润的一半”：亮环外面一圈，从会员费彩带的接口起，画出 51% 的薄荷绿弧（和会员费卡同色系）
ARC_R = RING_R + 52
SHARE = 5.75          # 注释第二行“占营业利润 51%”（全片最后一行字，至少要在屏幕上停 2 秒）


# ---------------- 投影（和 CSS 一样的算法） ----------------
def Rz(d):
    a = math.radians(d)
    return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])


def Rx(d):
    a = math.radians(d)
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def ease(p):
    return -(math.cos(math.pi * p) - 1) / 2


def project(P, th, zc, pan):
    """和 CSS 一样：平面坐标 + 平移 → 平面内转 th → 倾斜 PHI → 歪头 ROLL → 往镜头推 zc → 透视"""
    x, y, z = Rz(ROLL) @ Rx(PHI) @ Rz(th) @ (np.asarray(P, float) + np.array([pan[0], pan[1], 0.0]))
    k = PERSP / (PERSP - z - zc)
    return np.array([1280 + x * k, 720 + y * k])


def solve_pan(pt, at, th, zc):
    f = lambda q: project(pt, th, zc, q) - np.array(at)
    return least_squares(f, [0, 0]).x


PAN0 = solve_pan((0, 0, 0), RING_AT, ROT0, 0.0)
PAN1 = PAN0.copy()


def cam(t):
    e = ease(min(max(t / DUR, 0), 1))
    ep = ease(min(max((t - PAN_T0) / (DUR - PAN_T0), 0), 1))
    return ROT0 + (ROT1 - ROT0) * e, ZC1 * e, PAN0 + (PAN1 - PAN0) * ep


def inv(at, t, Z=CARD_T):
    th, zc, pan = cam(t)
    f = lambda q: project((q[0], q[1], Z), th, zc, pan) - np.array(at)
    return least_squares(f, [0, 0]).x


# 先用开场镜头把卡摆好，再定收尾镜头（会员费落在 HERO_AT）；摆卡的时刻离开场很近，迭代几次就稳了
for _ in range(4):
    POS = {c[0]: inv(c[4][:2], c[4][2] if len(c[4]) > 2 else T_LAYOUT) for c in CARDS}
    PAN1 = solve_pan((POS["c3"][0], POS["c3"][1], CARD_T), HERO_AT, ROT1, ZC1)


def card(cid):
    return next(c for c in CARDS if c[0] == cid)


def cpos(cid):
    return (0.0, 0.0) if cid == "ring" else tuple(POS[cid])


def edge_point(cx, cy, w, h, dx, dy):
    tx = (w / 2) / abs(dx) if dx else 1e9
    ty = (h / 2) / abs(dy) if dy else 1e9
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def ring_exit(ux, uy):
    """沿 (ux, uy) 方向从亮环外沿接出去：返回半径和这一点在环层自己坐标里的角度（环层多转了 RING_PSI）"""
    return RING_EDGE, math.degrees(math.atan2(uy, ux)) - RING_PSI


def P(x, y):
    return x + OFF, y + OFF


out = []
w = out.append
w("""<template>
  <style>
    /* 概念卡树（3D）：由 tools/build_tree.py 生成，别手改几何；文案、配色、时间点改脚本里的表再重跑。
       镜头：perspective %(PERSP)dpx（长焦，近似平行投影），平面 rotateZ(%(ROT0).1f° → %(ROT1).1f°)、rotateX(%(PHI).2f°)、歪头 %(ROLL).2f°，推近到 %(S1).2f 倍；按原作参考帧反推 */
    @font-face {
      font-family: "HeiHeavy";
      src: local("Lantinghei SC Heavy"), local("FZLTTHK--GBK1-0");
      font-weight: 800;
    }
    @font-face {
      font-family: "HeiSemi";
      src: local("PingFang SC Semibold"), local("PingFangSC-Semibold");
      font-weight: 600;
    }
    #root { position: absolute; inset: 0; overflow: hidden; background: #0d0b0a; }
    #t-cam { position: absolute; left: 0; top: 0; width: 2560px; height: 1440px; perspective: %(PERSP)dpx; perspective-origin: 1280px 720px; }
    .t-world, .t-spin { position: absolute; left: 0; top: 0; width: 2560px; height: 1440px; transform-style: preserve-3d; transform-origin: 1280px 720px; }
    .t-pan { position: absolute; left: -1120px; top: -1680px; width: 4800px; height: 4800px; transform-style: preserve-3d; }
    #t-floor { position: absolute; left: 0; top: 0; width: 4800px; height: 4800px; }
    /* 发光环：同心细圆（SVG）+ 圆盘、能量丝、亮点三张离线 PNG + 环里的字；整组在平面内多转 RING_PSI，让字的基线和原作一样平一点 */
    #t-ring { position: absolute; left: %(GL)dpx; top: %(GL)dpx; width: %(GS)dpx; height: %(GS)dpx; transform-origin: 50%% 50%%; transform: %(RING_CSS)s; }
    #t-ring > svg.halo { position: absolute; left: 0; top: 0; width: %(GS)dpx; height: %(GS)dpx; }
    #t-ring .ri { position: absolute; left: %(RI)dpx; top: %(RI)dpx; width: %(RING_IMG)dpx; height: %(RING_IMG)dpx; }
    #t-ringtxt { position: absolute; left: %(RI)dpx; top: %(RI)dpx; width: %(RING_IMG)dpx; height: %(RING_IMG)dpx; text-align: center; }
    #t-ringtxt b { position: absolute; left: 0; right: 0; top: 404px; font-family: "HeiHeavy", sans-serif; font-weight: 800; font-size: 96px; line-height: 1; letter-spacing: 0.06em;
      background: linear-gradient(180deg, #ffffff 0%%, #e9e4da 45%%, #a9a092 56%%, #f4efe6 100%%); -webkit-background-clip: text; background-clip: text; color: transparent; }
    #t-ringtxt i { position: absolute; left: 0; right: 0; top: 520px; font-style: normal; font-family: "Montserrat", sans-serif; font-weight: 600; font-size: 32px; letter-spacing: 0.12em; color: #d9d2c4; }
    #t-ringtxt em { position: absolute; left: 0; right: 0; top: 590px; font-style: normal; font-family: "Oswald", sans-serif; font-weight: 700; font-size: 60px; line-height: 1; color: #f3dfa0; }
    #t-ringtxt em small { font-family: "HeiHeavy", sans-serif; font-size: 40px; margin-left: 10px; color: #e8d6a0; }
    /* 卡片：容器 preserve-3d（翻转、落下、抬起），面在上面 %(CARD_T)dpx，四条侧边做厚度，地上一块软影子 */
    .t-card { position: absolute; transform-style: preserve-3d; }
    .t-face { position: absolute; left: 0; top: 0; width: 100%%; height: 100%%; border-radius: 10px; overflow: hidden; transform: translateZ(%(CARD_T)dpx); }
    .t-bg { position: absolute; inset: 0; }
    .t-rim { position: absolute; inset: 0; border-radius: 10px; border: 4px solid #e8dcae; box-shadow: 0 0 22px rgba(225, 232, 210, 0.32), inset 0 0 18px rgba(240, 245, 225, 0.12); }
    .t-rim::after { content: ""; position: absolute; inset: 9px; border-radius: 5px; border: 1.5px solid rgba(232, 220, 174, 0.38); }
    .t-txt { position: absolute; left: 0; right: 0; text-align: center; }
    .t-glow, .t-ttl { position: absolute; left: 0; right: 0; font-family: "HeiHeavy", sans-serif; font-weight: 800; line-height: 1; letter-spacing: 0.06em; white-space: nowrap; }
    .t-glow { color: transparent; text-shadow: 0 0 16px rgba(255, 214, 120, 0.55), 0 3px 2px rgba(40, 24, 6, 0.7); }
    .t-ttl { background: linear-gradient(180deg, #fffbe9 0%%, #f6e3a2 50%%, #d9b763 100%%); -webkit-background-clip: text; background-clip: text; color: transparent; }
    .t-en { position: absolute; left: 0; right: 0; font-family: "Montserrat", sans-serif; font-weight: 700; letter-spacing: 0.05em; color: #f4f1e6; white-space: nowrap; }
    .t-orn { position: absolute; left: 0; top: 0; width: 100%%; height: 100%%; }
    .t-grey { position: absolute; inset: 0; background: linear-gradient(135deg, #4b4643 0%%, #35302d 60%%, #2a2624 100%%); opacity: 0; }
    .t-xb { position: absolute; left: 50%%; top: 50%%; height: 0; width: 0; }
    .t-xb i { position: absolute; display: block; left: 0; top: 0; background: rgba(150, 142, 134, 0.42); }
    .t-hi { position: absolute; inset: -2px; border-radius: 12px; border: 6px solid #fff0b8; box-shadow: 0 0 46px 10px rgba(255, 214, 120, 0.85), inset 0 0 40px rgba(255, 226, 150, 0.55); opacity: 0; }
    .t-side { position: absolute; }
    .t-shadow { position: absolute; border-radius: 16px; background: rgba(0, 0, 0, 0.6); box-shadow: 0 0 60px 34px rgba(0, 0, 0, 0.55); opacity: 0; }
    /* 彩带：一条带子三段（起、平、落），段和段之间折一下；每段里面一层做展开（scaleX） */
    .t-rib { position: absolute; transform-style: preserve-3d; transform-origin: 0 50%%; }
    .t-seg { position: absolute; left: 0; top: 0; height: %(RIB_W)dpx; transform-origin: 0 50%%; transform-style: preserve-3d; }
    .t-sin { position: absolute; inset: 0; transform-origin: 0 50%%; }
    .t-sin .f, .t-sin .g, .t-sin .h, .t-sin .s { position: absolute; inset: 0; }
    .t-sin .f { border-top: 5px solid #fff4a6; border-bottom: 5px solid #fff4a6; box-shadow: 0 0 18px rgba(255, 236, 140, 0.65); }
    .t-sin .g { inset: -6px 0; background: #2e2a28; opacity: 0; }
    .t-sin .h { border-top: 7px solid #fffbe0; border-bottom: 7px solid #fffbe0; box-shadow: 0 0 34px 6px rgba(255, 230, 140, 0.9); opacity: 0; }
    /* 细连线和小标签：奶油色细线 + 三角箭头；小签深底、3 px 奶油色描边 */
    .t-link { position: absolute; overflow: visible; }
    .t-lab { position: absolute; }
    .t-lab span { display: block; transform: translate(-50%%, -50%%); padding: 10px 20px 9px; border-radius: 9px; background: rgba(17, 15, 12, 0.94); border: 3px solid #dcd8c0;
      font-family: "HeiHeavy", sans-serif; font-weight: 800; font-size: 54px; line-height: 1; letter-spacing: 0.08em; color: #f4efdc; white-space: nowrap; }
    .t-lab em { font-style: normal; color: #d6ea78; }
    /* 注释：白色大字 + 细横线 + 灰色小字（原作“12人 / 立法、监督、候选人筛选”那种） */
    .t-ann { position: absolute; white-space: nowrap; }
    .t-ann b { display: block; font-family: "HeiHeavy", sans-serif; font-weight: 800; font-size: 46px; line-height: 1; color: #fbf6ea; }
    .t-ann hr { border: 0; height: 2px; background: rgba(214, 204, 180, 0.6); margin: 12px 0 10px; width: 330px; }
    .t-ann i { display: block; font-style: normal; font-family: "HeiSemi", sans-serif; font-weight: 600; font-size: 29px; line-height: 1; color: #b9ae98; letter-spacing: 0.04em; }
    /* 圆形主持人小窗（2D，压在 3D 画面上）：原作参考帧实测圆心 (11.5%%W, 79.0%%H)，直径 30.1%%H */
    #t-host { position: absolute; left: 77px; top: 921px; width: 434px; height: 434px; border-radius: 50%%; overflow: hidden; border: 4px solid #d2c8a0; box-shadow: 0 0 14px 3px rgba(210, 200, 160, 0.55); background: #2a2326; }
    #t-host img, #t-host svg { position: absolute; left: 0; top: 0; width: 100%%; height: 100%%; object-fit: cover; }
    #t-host .tag { position: absolute; left: 0; right: 0; top: 300px; text-align: center; font-family: "HeiSemi", sans-serif; font-size: 34px; line-height: 1; color: rgba(255, 255, 255, 0.82); }
    #t-vig { position: absolute; inset: 0; background: radial-gradient(ellipse 75%% 80%% at 52%% 52%%, rgba(0, 0, 0, 0) 55%%, rgba(0, 0, 0, 0.55) 100%%); }
    #t-src { position: absolute; right: 69px; top: 1370px; padding: 8px 14px; border-radius: 6px; background: rgba(8, 7, 6, 0.72); font-family: "HeiSemi", sans-serif; font-size: 26px; line-height: 1; color: rgba(255, 255, 255, 0.6); }
  </style>
""" % dict(PERSP=PERSP, PHI=PHI, ROT0=ROT0, ROT1=ROT1, ROLL=ROLL, S1=S1, GL=OFF - (HALO_R[-1] + 40), GS=2 * (HALO_R[-1] + 40), RI=HALO_R[-1] + 40 - RING_IMG // 2,
           RING_IMG=RING_IMG, CARD_T=CARD_T, RIB_W=RIB_W,
           RING_CSS=f"rotate({RING_PSI}deg)"))


def chain_open(k):
    return f'      <div class="t-world" id="t-w{k}">\n        <div class="t-spin" id="t-s{k}">\n          <div class="t-pan" id="t-p{k}">'


CHAIN_CLOSE = '          </div>\n        </div>\n      </div>'

w('  <div id="root" data-composition-id="tree" data-width="2560" data-height="1440" data-layout-allow-overflow data-layout-allow-overlap>')
w('    <div id="t-cam">')

# ======== F 地面层 ========
w(chain_open("f"))
w('            <img id="t-floor" src="assets/tex/tree_floor.jpg" alt="" />')
for cid, cn, en, col, at, cw, chh, *_ in CARDS:
    cx, cy = POS[cid]
    x, y = P(cx - cw / 2 + 26, cy - chh / 2 + 34)
    w(f'            <div class="t-shadow" id="{cid}-sh" style="left:{x:.0f}px;top:{y:.0f}px;width:{cw}px;height:{chh}px"></div>')


def anchor(cid, toward):
    if cid == "ring":
        dx, dy = toward
        L = math.hypot(dx, dy)
        r, _ = ring_exit(dx / L, dy / L)
        return dx / L * (r + 14), dy / L * (r + 14)
    _, _, _, _, _, cw, chh, *_ = card(cid)
    cx, cy = POS[cid]
    return edge_point(cx, cy, cw + 24, chh + 24, toward[0] - cx, toward[1] - cy)


links_meta = {}
labels = []     # 小签放到卡片层最后画：压在环、彩带、卡上面（原作“控制”“任命6人”这些签都压在环的光晕上）
for lid, a, b, lab, dashed, bend, lt in LINKS:
    ca, cb = cpos(a), cpos(b)
    s = anchor(a, cb)
    e = anchor(b, ca)
    mx, my = (s[0] + e[0]) / 2, (s[1] + e[1]) / 2
    L = math.hypot(e[0] - s[0], e[1] - s[1])
    nx, ny = -(e[1] - s[1]) / L, (e[0] - s[0]) / L
    q = (mx + nx * bend, my + ny * bend)
    tx, ty = e[0] - q[0], e[1] - q[1]
    tl_ = math.hypot(tx, ty)
    tx, ty = tx / tl_, ty / tl_
    e2 = (e[0] - tx * 14, e[1] - ty * 14)
    ah = [(e[0] + tx * 12, e[1] + ty * 12), (e[0] - tx * 22 + ty * 15, e[1] - ty * 22 - tx * 15), (e[0] - tx * 22 - ty * 15, e[1] - ty * 22 + tx * 15)]
    xs = [s[0], e[0], q[0]] + [p[0] for p in ah]
    ys = [s[1], e[1], q[1]] + [p[1] for p in ah]
    x0, y0 = min(xs) - 40, min(ys) - 40
    W_, H_ = max(xs) - x0 + 40, max(ys) - y0 + 40

    def lp(p):
        return f"{p[0] - x0:.1f},{p[1] - y0:.1f}"

    def bez(t):
        return ((1 - t) ** 2 * s[0] + 2 * (1 - t) * t * q[0] + t ** 2 * e2[0], (1 - t) ** 2 * s[1] + 2 * (1 - t) * t * q[1] + t ** 2 * e2[1])

    d = f"M{lp(s)} Q{lp(q)} {lp(e2)}"
    plen = sum(math.dist(bez(i / 60), bez((i + 1) / 60)) for i in range(60))
    X0, Y0 = P(x0, y0)
    poly = " ".join(lp(p) for p in ah)
    if dashed:
        w(f'            <svg class="t-link" id="{lid}" style="left:{X0:.0f}px;top:{Y0:.0f}px;width:{W_:.0f}px;height:{H_:.0f}px" viewBox="0 0 {W_:.0f} {H_:.0f}" aria-hidden="true">'
          f'<defs><mask id="{lid}-m" maskUnits="userSpaceOnUse"><path id="{lid}-mp" d="{d}" fill="none" stroke="#fff" stroke-width="30" stroke-dasharray="{plen:.0f}" stroke-dashoffset="{plen:.0f}" /></mask></defs>'
          f'<path d="{d}" fill="none" stroke="#f1e6bd" stroke-width="7" stroke-linecap="round" stroke-dasharray="0.1 17" mask="url(#{lid}-m)" />'
          f'<polygon id="{lid}-ah" points="{poly}" fill="#f1e6bd" opacity="0" /></svg>')
    else:
        w(f'            <svg class="t-link" id="{lid}" style="left:{X0:.0f}px;top:{Y0:.0f}px;width:{W_:.0f}px;height:{H_:.0f}px" viewBox="0 0 {W_:.0f} {H_:.0f}" aria-hidden="true">'
          f'<path id="{lid}-p" d="{d}" fill="none" stroke="#e8dcae" stroke-width="4.5" stroke-linecap="round" stroke-dasharray="{plen:.0f}" stroke-dashoffset="{plen:.0f}" />'
          f'<polygon id="{lid}-ah" points="{poly}" fill="#e8dcae" opacity="0" /></svg>')
    lx, ly = bez(lt)
    LX, LY = P(lx, ly)
    labels.append(f'            <div class="t-lab" id="{lid}-lab" style="left:{LX:.0f}px;top:{LY:.0f}px"><span>{lab}</span></div>')
    links_meta[lid] = plen

for cid, cn, en, col, at, cw, chh, big, small, where, align in CARDS:
    cx, cy = POS[cid]
    ann_h = 46 + (24 + 29 if small else 0)
    ax, ay = {"right": (cw / 2 + 34, -chh / 2 + 40), "left": (-cw / 2 - 34, -chh / 2 + 40), "below": (0, chh / 2 + 34),
              "above": ({"left": -cw / 2 + 10, "center": 0, "right": cw / 2 - 10}[align], -chh / 2 - (84 if cid == "c3" else 34) - ann_h)}[where]   # 会员费最后会抬高、发光，注释多让开 50 px
    AX, AY = P(cx + ax, cy + ay)
    tx = {"left": "0", "center": "-50%", "right": "-100%"}[align]
    hr = '<hr />' if small else ''
    sm = (f'<i id="{cid}-ann2" style="color:#c9ffd9;font-size:36px">{small}</i>' if cid == "c3" else f'<i id="{cid}-ann2">{small}</i>') if small else ''
    w(f'            <div class="t-ann" id="{cid}-ann" style="left:{AX:.0f}px;top:{AY:.0f}px;text-align:{align}"><div style="transform:translateX({tx})"><b id="{cid}-ann1">{big}</b>{hr}{sm}</div></div>')
w(CHAIN_CLOSE)

# ======== R 环层 ========
C_ARC = 2 * math.pi * ARC_R
gs = 2 * (HALO_R[-1] + 40)
gc = gs / 2
rc = RING_IMG / 2
rib_exit = {}
for rid, cid in RIBBONS:
    cx, cy = POS[cid]
    L0 = math.hypot(cx, cy)
    rib_exit[rid] = ring_exit(cx / L0, cy / L0)
ARC0 = rib_exit["r3"][1]        # 会员费彩带接到环上的那个角度（环层自己的坐标）
halo = "".join(f'<circle cx="{gc}" cy="{gc}" r="{r}" stroke-width="{w_}" stroke-opacity="{o}" />' for r, w_, o in zip(HALO_R, [4, 3, 3.5, 3, 2.5], [0.55, 0.4, 0.45, 0.3, 0.22]))
w(chain_open("r"))
w(f'''            <div id="t-ring">
              <svg class="halo" viewBox="0 0 {gs} {gs}" aria-hidden="true"><g fill="none" stroke="#6a2a24">{halo}</g></svg>
              <img class="ri" src="assets/tex/tree_disc.png" alt="" />
              <img class="ri" id="t-ring-glow" src="assets/tex/tree_ring.png" alt="" />
              <img class="ri" id="t-ring-spark" src="assets/tex/tree_spark.png" alt="" />
              <svg class="ri" viewBox="0 0 {RING_IMG} {RING_IMG}" aria-hidden="true">
                <g transform="rotate({ARC0:.1f} {rc} {rc})" fill="none" stroke-linecap="round">
                  <circle id="t-arc-w" cx="{rc}" cy="{rc}" r="{ARC_R}" stroke="#53d68b" stroke-opacity="0.45" stroke-width="46" stroke-dasharray="{C_ARC:.1f}" stroke-dashoffset="{C_ARC:.1f}" />
                  <circle id="t-arc" cx="{rc}" cy="{rc}" r="{ARC_R}" stroke="#c9ffd9" stroke-width="16" stroke-dasharray="{C_ARC:.1f}" stroke-dashoffset="{C_ARC:.1f}" />
                </g>
                <g fill="none" stroke="#d8d0c0" stroke-width="2.4" stroke-linecap="round" opacity="0.85">
                  <path d="M{rc - 120} 376 H{rc - 22} M{rc + 22} 376 H{rc + 120} M{rc - 22} 376 L{rc} 356 L{rc + 22} 376 L{rc} 394 Z M{rc - 64} 376 q 12 -16 24 0 M{rc + 40} 376 q 12 -16 24 0" />
                  <path d="M{rc - 120} 700 H{rc - 22} M{rc + 22} 700 H{rc + 120} M{rc - 22} 700 L{rc} 682 L{rc + 22} 700 L{rc} 718 Z M{rc - 64} 700 q 12 16 24 0 M{rc + 40} 700 q 12 16 24 0" />
                </g>
              </svg>
              <div id="t-ringtxt"><b>营业利润</b><i>OPERATING INCOME</i><em>103.8<small>亿美元</small></em></div>
            </div>''')
w(CHAIN_CLOSE)

# ======== C 卡片层 ========
w(chain_open("c"))
seg_grad = [
    "linear-gradient(90deg, #ffe874 0%, #ffcf62 100%)",
    "linear-gradient(90deg, #ffcf62 0%, #f7915f 35%, #e8567f 75%, #d8428f 100%)",
    "linear-gradient(90deg, #d8428f 0%, #b9389c 100%)",
]
seg_shade = [0.10, 0.0, 0.28]   # 起、平、落三段的明暗：平段朝上最亮，落段背光
for rid, cid in RIBBONS:
    _, _, _, _, _, cw, chh, *_ = card(cid)
    cx, cy = POS[cid]
    L0 = math.hypot(cx, cy)
    ux, uy = cx / L0, cy / L0
    r0 = rib_exit[rid][0]
    sx, sy = ux * r0, uy * r0
    ex, ey = edge_point(cx, cy, cw, chh, -ux, -uy)
    L = math.hypot(ex - sx, ey - sy)
    ang = math.degrees(math.atan2(ey - sy, ex - sx))
    b = math.radians(RIB_BETA)
    la = RIB_H / math.sin(b)
    ha = la * math.cos(b)
    lc = (RIB_H - CARD_T) / math.sin(b)
    hc = lc * math.cos(b)
    lb = L - ha - hc
    X, Y = P(sx, sy - RIB_W / 2)
    segs = [
        (la, f"rotateY(-{RIB_BETA}deg)"),
        (lb, f"translate3d({ha:.1f}px, 0, {RIB_H}px)"),
        (lc, f"translate3d({ha + lb:.1f}px, 0, {RIB_H}px) rotateY({RIB_BETA}deg)"),
    ]
    w(f'            <div class="t-rib" id="{rid}" style="left:{X:.0f}px;top:{Y:.0f}px;width:{L:.0f}px;height:{RIB_W}px;transform:rotate({ang:.2f}deg)">')
    for k, (ln, tf) in enumerate(segs):
        w(f'              <div class="t-seg" style="width:{ln:.1f}px;transform:{tf}"><div class="t-sin" id="{rid}-s{k}" style="background:{seg_grad[k]}">'
          f'<div class="s" style="background:rgba(30,6,20,{seg_shade[k]})"></div><div class="f"></div><div class="h"></div><div class="g"></div></div></div>')
    w('            </div>')


def ornament(cw, chh):
    m = cw / 2
    return (f'<svg class="t-orn" viewBox="0 0 {cw} {chh}" aria-hidden="true"><g fill="none" stroke="#efe2b4" stroke-width="2" stroke-linecap="round" opacity="0.75">'
            f'<path d="M{m - 92} 40 H{m - 16} M{m + 16} 40 H{m + 92} M{m - 16} 40 L{m} 26 L{m + 16} 40 L{m} 52 Z M{m - 8} 30 L{m} 16 L{m + 8} 30" />'
            f'<path d="M22 {chh - 64} q 0 42 42 42 M22 {chh - 40} q 18 0 18 18" />'
            f'<path d="M{cw - 22} {chh - 64} q 0 42 -42 42 M{cw - 22} {chh - 40} q -18 0 -18 18" />'
            f'</g></svg>')


for cid, cn, en, col, at, cw, chh, big, small, where, align in CARDS:
    cx, cy = POS[cid]
    c0, c1_, c2, side, rim = COLORS[col]
    x, y = P(cx - cw / 2, cy - chh / 2)
    fs = round(min(0.75 * cw / (len(cn) * 1.06), 92))   # 中文标题：画面上约 55 px 高（原作 55–57 px），宽不超过卡宽 75%
    efs = round(min(cw * 0.055, 30))                    # 英文小字：画面上 13–17 px（原作 13–18 px）
    ttl_top = chh / 2 - fs * 0.78
    en_top = chh / 2 + fs * 0.42
    diag = math.hypot(cw, chh) * 0.92
    xang = math.degrees(math.atan2(chh, cw))
    band = chh * 0.2
    sides = (
        f'<div class="t-side" style="left:0;top:{chh}px;width:{cw}px;height:{CARD_T}px;background:{side};transform-origin:50% 0;transform:rotateX(90deg)"></div>'
        f'<div class="t-side" style="left:0;top:-{CARD_T}px;width:{cw}px;height:{CARD_T}px;background:{side};transform-origin:50% 100%;transform:rotateX(-90deg)"></div>'
        f'<div class="t-side" style="left:-{CARD_T}px;top:0;width:{CARD_T}px;height:{chh}px;background:{side};transform-origin:100% 50%;transform:rotateY(90deg)"></div>'
        f'<div class="t-side" style="left:{cw}px;top:0;width:{CARD_T}px;height:{chh}px;background:{side};transform-origin:0 50%;transform:rotateY(-90deg)"></div>'
    )
    w(f'            <div class="t-card" id="{cid}" style="left:{x:.0f}px;top:{y:.0f}px;width:{cw}px;height:{chh}px">')
    w(f'              {sides}')
    w('              <div class="t-face">')
    w(f'                <div class="t-bg" style="background:linear-gradient(135deg, {c0} 0%, {c1_} 55%, {c2} 100%)"></div>')
    w(f'                <div class="t-grey" id="{cid}-grey"></div>')
    w(f'                {ornament(cw, chh)}')
    w(f'                <div class="t-txt" id="{cid}-txt" style="top:0;height:{chh}px">'
      f'<div class="t-glow" style="top:{ttl_top:.0f}px;font-size:{fs}px">{cn}</div><div class="t-ttl" style="top:{ttl_top:.0f}px;font-size:{fs}px">{cn}</div>'
      f'<div class="t-en" style="top:{en_top:.0f}px;font-size:{efs}px">{en}</div></div>')
    if cid in EXCLUDED:
        for k, sgn in ((1, 1), (2, -1)):
            w(f'                <div class="t-xb" style="transform:rotate({sgn * xang:.1f}deg)"><i id="{cid}-x{k}" style="width:{diag:.0f}px;height:{band:.0f}px;margin-left:-{diag / 2:.0f}px;margin-top:-{band / 2:.0f}px"></i></div>')
    w(f'                <div class="t-rim" id="{cid}-rim" style="border-color:{rim}"></div>')
    w('              </div>')
    w(f'              <div class="t-hi" id="{cid}-hi" style="transform:translateZ({CARD_T + 1}px)"></div>')
    w('            </div>')
for x in labels:
    w(x)
w(CHAIN_CLOSE)
w('    </div>')

# ======== 2D 叠层 ========
w('''    <div id="t-vig"></div>
    <!-- 主持人圆窗有意压在图上（原作也是）：收尾时“净利润”的注释和“税 / 利息”小签会滑到它下面 -->
    <div id="t-host" data-layout-allow-occlusion>
      <img src="assets/tex/set.png" alt="" />
      <svg viewBox="830 60 900 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <path d="M1118 600 C1060 640 980 660 880 690 C700 740 610 820 590 1000 L560 1440 L2000 1440 L1970 1000 C1950 820 1860 740 1680 690 C1580 660 1500 640 1442 600 Z" fill="#4d4549" />
        <rect x="1205" y="500" width="150" height="150" rx="40" fill="#5a5256" />
        <ellipse cx="1280" cy="330" rx="165" ry="229" fill="#6e666a" />
      </svg>
      <div class="tag">本人出镜位</div>
    </div>
    <div id="t-src">单位：美元，2025 财年　来源：Costco 业绩公告</div>
  </div>''')

# ======== 时间线 ========
js = []
J = js.append
J('      // 贴地的影子、注释、小签各抬高一点点，免得和地面打架（GSAP 管它们的 transform，所以 z 也交给 GSAP）')
J('      gsap.set(".t-shadow", { z: 0.5 });')
J('      gsap.set(".t-ann", { z: 1 });')
J('      gsap.set(".t-lab", { z: 3 });')
J('      const tl = gsap.timeline({ paused: true });')
J(f'      // 镜头（三层同一条补间）：倾角 {PHI}°、歪头 {ROLL}° 固定；平面内慢转 {ROT0:.1f}° → {ROT1:.1f}°、往镜头推 {ZC1:.0f} px（≈ 放大 {S1} 倍），整场 {DUR} 秒 sine.inOut；{PAN_T0} 秒起平移到“会员费”')
J(f'      tl.fromTo(".t-world", {{ z: 0, rotation: {ROLL}, rotationX: {PHI} }}, {{ z: {ZC1:.0f}, rotation: {ROLL}, rotationX: {PHI}, duration: {DUR}, ease: "sine.inOut" }}, 0);')
J(f'      tl.fromTo(".t-spin", {{ rotation: {ROT0:.2f} }}, {{ rotation: {ROT1:.2f}, duration: {DUR}, ease: "sine.inOut" }}, 0);')
J(f'      tl.fromTo(".t-pan", {{ x: {PAN0[0]:.1f}, y: {PAN0[1]:.1f} }}, {{ x: {PAN1[0]:.1f}, y: {PAN1[1]:.1f}, duration: {DUR - PAN_T0}, ease: "sine.inOut" }}, {PAN_T0});')
J('      // 环：能量丝慢转、亮点反向转、亮度呼吸（有限次）')
J(f'      tl.fromTo("#t-ring-glow", {{ rotation: 0 }}, {{ rotation: 14, duration: {DUR}, ease: "none" }}, 0);')
J(f'      tl.fromTo("#t-ring-spark", {{ rotation: 0 }}, {{ rotation: -10, duration: {DUR}, ease: "none" }}, 0);')
J('      tl.fromTo("#t-ring-glow", { opacity: 0.82 }, { opacity: 1, duration: 1, ease: "sine.inOut", yoyo: true, repeat: 7 }, 0);')
J('      tl.fromTo("#t-ringtxt", { opacity: 0 }, { opacity: 1, duration: 0.25, ease: "none" }, 0.05);')
J('      // 卡片：每隔 0.15 秒落下一张，rotateY 90° → 0（0.5 秒，back.out），同时从 220 px 高处落到地上，影子跟着变深')
for cid, *_ in CARDS:
    t = DROP[cid]
    J(f'      tl.set("#{cid}", {{ visibility: "hidden" }}, 0);')
    J(f'      tl.set("#{cid}", {{ visibility: "visible" }}, {t:.2f});')
    J(f'      tl.fromTo("#{cid}", {{ rotationY: 90, z: 220 }}, {{ rotationY: 0, z: 0, duration: 0.5, ease: "back.out(1.4)" }}, {t:.2f});')
    J(f'      tl.fromTo("#{cid}-sh", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.5, ease: "power2.in" }}, {t:.2f});')
    J(f'      tl.fromTo("#{cid}-ann", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.3, ease: "power2.out" }}, {t + 0.45:.2f});')
J('      // 彩带：卡落地后，起、平、落三段依次展开（0.12 + 0.22 + 0.14 秒）')
for rid, _ in RIBBONS:
    t = RIB_T[rid]
    J(f'      tl.fromTo("#{rid}-s0", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.12, ease: "none" }}, {t:.2f});')
    J(f'      tl.fromTo("#{rid}-s1", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.22, ease: "none" }}, {t + 0.12:.2f});')
    J(f'      tl.fromTo("#{rid}-s2", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.14, ease: "power2.out" }}, {t + 0.34:.2f});')
J('      // 细连线画出来（0.45 秒），箭头和小签随后弹出（scale 0.9 → 1，0.3 秒，back.out）')
for lid, a, b, lab, dashed, bend, lt in LINKS:
    t = LINK_T[lid]
    plen = links_meta[lid]
    tgt = f"#{lid}-mp" if dashed else f"#{lid}-p"
    J(f'      tl.fromTo("{tgt}", {{ attr: {{ "stroke-dashoffset": {plen:.0f} }} }}, {{ attr: {{ "stroke-dashoffset": 0 }}, duration: 0.45, ease: "power1.inOut" }}, {t:.2f});')
    J(f'      tl.fromTo("#{lid}-ah", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.1, ease: "none" }}, {t + 0.4:.2f});')
    J(f'      tl.fromTo("#{lid}-lab", {{ opacity: 0, scale: 0.9 }}, {{ opacity: 1, scale: 1, duration: 0.3, ease: "back.out(1.7)" }}, {t + 0.25:.2f});')
J('      // 排除法：“抵掉”时商品毛利、运营开支变灰（0.4 秒），两道宽斜带打叉（各 0.3 秒），它们的彩带也变灰；净销售额压暗')
for i, cid in enumerate(EXCLUDED):
    t = EXCLUDE + i * 0.1
    J(f'      tl.fromTo("#{cid}-grey", {{ opacity: 0 }}, {{ opacity: 0.9, duration: 0.4, ease: "power2.out" }}, {t:.2f});')
    J(f'      tl.fromTo("#{cid}-txt", {{ opacity: 1 }}, {{ opacity: 0.45, duration: 0.4, ease: "power2.out" }}, {t:.2f});')
    J(f'      tl.fromTo("#{cid}-rim", {{ opacity: 1 }}, {{ opacity: 0.35, duration: 0.4, ease: "power2.out" }}, {t:.2f});')
    J(f'      tl.fromTo("#{cid}-x1", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.3, ease: "power2.out" }}, {t + 0.15:.2f});')
    J(f'      tl.fromTo("#{cid}-x2", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 0.3, ease: "power2.out" }}, {t + 0.3:.2f});')
    J(f'      tl.fromTo("#{cid}-ann", {{ opacity: 1 }}, {{ opacity: 0.4, duration: 0.4, ease: "power2.out", immediateRender: false }}, {t:.2f});')
for rid in ["r1", "r2"]:
    J(f'      tl.fromTo(["#{rid}-s0 .g", "#{rid}-s1 .g", "#{rid}-s2 .g"], {{ opacity: 0 }}, {{ opacity: 0.8, duration: 0.4, ease: "power2.out" }}, {EXCLUDE:.2f});')
J(f'      tl.fromTo("#c4-grey", {{ opacity: 0 }}, {{ opacity: 0.75, duration: 0.4, ease: "power2.out" }}, {EXCLUDE + 0.1:.2f});')
J(f'      tl.fromTo("#c4-txt", {{ opacity: 1 }}, {{ opacity: 0.5, duration: 0.4, ease: "power2.out" }}, {EXCLUDE + 0.1:.2f});')
J('      // 落到会员费：亮金边、卡抬高 36 px、影子拉开、彩带变亮、数字放大')
J(f'      tl.fromTo("#c3-hi", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.4, ease: "power2.out" }}, {HERO:.2f});')
J(f'      tl.fromTo("#c3", {{ z: 0 }}, {{ z: 36, duration: 0.5, ease: "power2.out", immediateRender: false }}, {HERO:.2f});')
J(f'      tl.fromTo("#c3-sh", {{ x: 0, y: 0, scale: 1 }}, {{ x: 18, y: 24, scale: 1.06, duration: 0.5, ease: "power2.out" }}, {HERO:.2f});')
J(f'      tl.fromTo(["#r3-s0 .h", "#r3-s1 .h", "#r3-s2 .h"], {{ opacity: 0 }}, {{ opacity: 1, duration: 0.4, ease: "power2.out" }}, {HERO + 0.1:.2f});')
J(f'      tl.fromTo("#c3-ann1", {{ scale: 1 }}, {{ scale: 1.18, transformOrigin: "50% 100%", duration: 0.3, ease: "back.out(2)" }}, {HERO + 0.55:.2f});')
J('      // “一半”：环上从会员费彩带的接口起画出 51% 的亮弧（0.7 秒），注释第二行“占营业利润 51%”出现')
J(f'      tl.fromTo(["#t-arc", "#t-arc-w"], {{ attr: {{ "stroke-dashoffset": {C_ARC:.1f} }} }}, {{ attr: {{ "stroke-dashoffset": {C_ARC * (1 - 0.513):.1f} }}, duration: 0.7, ease: "power2.out" }}, {ARC:.2f});')
J(f'      tl.fromTo("#c3-ann2", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3, ease: "power2.out" }}, {SHARE:.2f});')
J('      window.__timelines["tree"] = tl;')

w('  <script>\n    (function () {\n' + "\n".join(js) + '\n    })();\n  </script>\n</template>')
print("\n".join(out))
