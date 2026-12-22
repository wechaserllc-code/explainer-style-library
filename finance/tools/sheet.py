"""联系表：按固定间隔抽帧，左上角印原片时间码，拼成网格（本机 ffmpeg 没有 drawtext，用 PIL 画字）。
用法: python3 -I sheet.py <clip> <原片起点秒> <间隔秒> <列> <行> <输出jpg> [片段内起点秒=0] [格宽=426]
"""
import glob
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont


def main():
    clip, off, step, cols, rows, out = sys.argv[1:7]
    off, step, cols, rows = float(off), float(step), int(cols), int(rows)
    ss = float(sys.argv[7]) if len(sys.argv) > 7 else 0.0
    tw = int(sys.argv[8]) if len(sys.argv) > 8 else 426
    n = cols * rows
    with tempfile.TemporaryDirectory() as td:
        # 取每个间隔的第一帧：t = ss + k*step
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(ss), "-i", clip, "-an",
                        "-vf", f"fps=1/{step}:start_time=0:round=down,scale={tw}:-2", "-frames:v", str(n),
                        os.path.join(td, "f%04d.png")], check=True)
        files = sorted(glob.glob(os.path.join(td, "f*.png")))
        if not files:
            sys.exit("no frames")
        w, h = Image.open(files[0]).size
        pad = 4
        sheet = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad) + pad), "white")
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 20)
        for i, f in enumerate(files[:n]):
            im = Image.open(f).convert("RGB")
            t = off + ss + i * step
            d = ImageDraw.Draw(im)
            label = f"{int(t // 60)}:{t % 60:04.1f}"
            d.rectangle([0, 0, 78, 24], fill=(0, 0, 0))
            d.text((4, 2), label, font=font, fill=(255, 230, 0))
            sheet.paste(im, (pad + (i % cols) * (w + pad), pad + (i // cols) * (h + pad)))
        sheet.save(out, quality=82)
    print(out, sheet.size, len(files), "frames")


if __name__ == "__main__":
    main()
