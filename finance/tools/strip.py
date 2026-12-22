"""动画条：每行一段，按很短的间隔连续抽帧，看元素怎么进场、转场怎么走。
用法: python3 -I strip.py <输出jpg> <格宽> <clip>:<片段起点(原片秒)>:<片段内起秒>:<间隔秒>:<帧数> [...]
"""
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont


def grab(clip, t, w):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "f.png")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.3f}", "-i", clip,
                        "-frames:v", "1", "-vf", f"scale={w}:-2", p], check=True)
        return Image.open(p).convert("RGB")


def main():
    out, w = sys.argv[1], int(sys.argv[2])
    specs = [s.split(":") for s in sys.argv[3:]]
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 16)
    rows = []
    for clip, off, a, step, n in specs:
        off, a, step, n = float(off), float(a), float(step), int(n)
        rows.append([(grab(clip, a + k * step, w), off + a + k * step) for k in range(n)])
    h = rows[0][0][0].height
    cols = max(len(r) for r in rows)
    sheet = Image.new("RGB", (cols * (w + 3) + 3, len(rows) * (h + 3) + 3), "white")
    for i, r in enumerate(rows):
        for j, (im, t) in enumerate(r):
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 64, 18], fill=(0, 0, 0))
            d.text((3, 1), f"{int(t // 60)}:{t % 60:05.2f}", font=font, fill=(255, 230, 0))
            sheet.paste(im, (3 + j * (w + 3), 3 + i * (h + 3)))
    sheet.save(out, quality=85)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
