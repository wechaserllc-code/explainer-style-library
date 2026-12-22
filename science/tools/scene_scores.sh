#!/bin/zsh
# 逐帧场景分数（ffmpeg scene 0~1），每个文件输出 work/scores_<名>.txt：每行 "秒 分数"
# 用法: zsh scene_scores.sh <输出目录> <视频1> [视频2 ...]
out=$1; shift
for f in "$@"; do
  n=${f:t:r}
  ffmpeg -hide_banner -nostats -loglevel error -i "$f" -an \
    -vf "scale=320:-2,select='gte(scene,0)',metadata=print:key=lavfi.scene_score:file=-" \
    -f null - 2>/dev/null | awk '/pts_time/{split($0,a,"pts_time:"); t=a[2]+0} /scene_score/{split($0,b,"="); print t, b[2]}' > "$out/scores_$n.txt"
  echo "$n $(wc -l < $out/scores_$n.txt) frames"
done
