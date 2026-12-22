"""统计解说的修辞手法频率，并列出段落转换句的时间点。
用法: python3 -I rhetoric.py <subs_json> <out_txt>
输入是 subs.py 导出的 json。
"""
import json
import re
import sys

PATTERNS = {
    "设问/反问(句末吗呢?)": re.compile(r"(吗|呢|么|？|\?)$"),
    "你猜/你想": re.compile(r"你猜|猜猜|你想想|你想啊|你觉得"),
    "比喻类比": re.compile(r"好比|相当于|打个比方|就像|就好像|就跟.{0,6}似的|类似于|想象一下"),
    "看图指引": re.compile(r"这张图|你看这|我们看|咱们看|你就看|看这个"),
    "第一人称我": re.compile(r"我"),
    "第二人称你": re.compile(r"你"),
    "咱们/我们": re.compile(r"咱们|咱|我们"),
    "口语词(吧呀啊哎嘛)": re.compile(r"[吧呀啊哎嘛]"),
    "数字": re.compile(r"[0-9]|[一二三四五六七八九十百千万亿]{2,}"),
}
TRANSITION = re.compile(
    r"^(首先|接下来|然后咱|那么|好[，, ]?那|好了|说完|我们再来|咱们再来|再来看|"
    r"第[一二三四五]|最后|回到|说回|总结一下|你看我们今天|那问题来了|问题来了|"
    r"那为什么|所以说|时间来到|到了)"
)


def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    cues = data["cues"]
    span_min = (cues[-1]["end"] - cues[0]["start"]) / 60
    counts = {k: 0 for k in PATTERNS}
    for c in cues:
        t = c["text"].strip()
        for k, p in PATTERNS.items():
            counts[k] += len(p.findall(t)) if k in ("第一人称我", "第二人称你", "咱们/我们", "口语词(吧呀啊哎嘛)") else (1 if p.search(t) else 0)
    out = {k: {"total": v, "per_min": round(v / span_min, 2)} for k, v in counts.items()}
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        for c in cues:
            if TRANSITION.search(c["text"].strip()):
                s = c["start"]
                f.write(f"{int(s//60)}:{int(s%60):02d} {c['text']}\n")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
