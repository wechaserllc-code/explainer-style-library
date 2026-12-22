"""Seedream 静帧 → 深度图（Depth-Anything-V2-Small，transformers）。模型缓存放 test/dl/hf（不随仓库发布）。
用法: python3 -I depth.py <输入.png> <输出深度.png(16 位，越亮越近)>
"""
import os
import sys

import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dl", "hf")
os.environ["HF_HOME"] = os.path.abspath(cache)
import torch  # noqa: E402
from transformers import AutoImageProcessor, AutoModelForDepthEstimation  # noqa: E402

name = "depth-anything/Depth-Anything-V2-Small-hf"
proc = AutoImageProcessor.from_pretrained(name, cache_dir=os.environ["HF_HOME"])
model = AutoModelForDepthEstimation.from_pretrained(name, cache_dir=os.environ["HF_HOME"]).eval()
im = Image.open(src).convert("RGB")
with torch.no_grad():
    inp = proc(images=im, return_tensors="pt")
    pred = model(**inp).predicted_depth  # 相对逆深度：越大越近
    pred = torch.nn.functional.interpolate(pred.unsqueeze(1), size=im.size[::-1], mode="bicubic", align_corners=False)[0, 0]
d = pred.numpy()
d = (d - d.min()) / (d.max() - d.min())
Image.fromarray((d * 65535).astype(np.uint16)).save(out)
print(out, d.shape, "min/max 0..1")
