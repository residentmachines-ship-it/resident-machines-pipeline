#!/usr/bin/env bash
# compose.sh LIVE.mp4 CLIPS_DIR OUT_DIR
# Builds RM-S001 "mixed": the live Short with four scenes swapped for Remotion clips,
# keeps the live audio and the live burned captions (band y 1190..1345 copied over each clip),
# then a side-by-side comparison (live left, mixed right).
set -euo pipefail
LIVE="$1"; CLIPS="$2"; OUT="$3"; mkdir -p "$OUT"
# start,end (s) of each swapped scene in the live render, and its Remotion clip
SCENES=("0:4.3667:hook.mp4" "17.4667:23.5667:boil.mp4" "23.5667:29.3333:loop.mp4" "29.3333:36.3667:cop.mp4")
inputs=(-i "$LIVE"); fc=""; n=1
for s in "${SCENES[@]}"; do IFS=: read a b f <<<"$s"; inputs+=(-i "$CLIPS/$f"); done
# live video with each Remotion clip laid over its time range, live caption band on top
fc="[0:v]split=2[base][cap];[cap]crop=1080:155:0:1190[band];[base]null[v0]"
k=0
for s in "${SCENES[@]}"; do IFS=: read a b f <<<"$s"; k=$((k+1))
  fc+=";[$k:v]setpts=PTS-STARTPTS+${a}/TB[c$k];[v$((k-1))][c$k]overlay=0:0:enable='between(t,${a},${b}-0.001)':eof_action=pass[v$k]"
done
fc+=";[v$k][band]overlay=0:1190:enable='between(t,0,4.3667)+between(t,17.4667,36.3667)'[vout]"
ffmpeg -v error -y "${inputs[@]}" -filter_complex "$fc" -map "[vout]" -map 0:a -c:v libx264 -crf 18 -preset medium \
  -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -c:a copy -movflags +faststart "$OUT/RM-S001_mixed.mp4"
ffmpeg -v error -y -i "$LIVE" -i "$OUT/RM-S001_mixed.mp4" -filter_complex \
  "[0:v]scale=540:960[l];[1:v]scale=540:960[r];[l][r]hstack[v]" -map "[v]" -map 0:a -c:v libx264 -crf 20 -preset medium \
  -pix_fmt yuv420p -c:a copy -movflags +faststart "$OUT/RM-S001_side_by_side.mp4"
echo done
