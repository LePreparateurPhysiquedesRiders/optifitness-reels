#!/usr/bin/env bash
# Ajoute la couverture d'un reel à la fin de la vidéo pour TikTok.
# TikTok (via Buffer) n'accepte pas d'image de couverture, seulement un
# instant de la vidéo (thumbnailOffset). On colle donc la couverture sur
# les COVER_S dernières secondes et on vise le milieu de ce passage.
#
# Usage : tiktok_cover.sh VIDEO.mp4 COVER.jpg SORTIE.mp4
# Affiche sur stdout : thumbnailOffset en millisecondes.
set -euo pipefail
IN="$1"; COVER="$2"; OUT="$3"
COVER_S="${COVER_S:-0.4}"

read -r W H FPS < <(ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height,r_frame_rate -of csv=p=0 "$IN" | tr ',' ' ')
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
HAS_AUDIO=$(ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$IN" | head -1)

if [ -n "$HAS_AUDIO" ]; then
  ffmpeg -v error -y -i "$IN" -loop 1 -framerate "$FPS" -t "$COVER_S" -i "$COVER" \
    -f lavfi -t "$COVER_S" -i anullsrc=r=48000:cl=stereo \
    -filter_complex "[0:v:0]fps=$FPS,scale=$W:$H,setsar=1,format=yuv420p[v0];\
[1:v]scale=$W:$H:force_original_aspect_ratio=increase,crop=$W:$H,fps=$FPS,setsar=1,format=yuv420p[v1];\
[0:a:0]aresample=48000,aformat=channel_layouts=stereo[a0];[2:a]aformat=channel_layouts=stereo[a1];\
[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" \
    -map "[v]" -map "[a]" -c:v libx264 -preset veryfast -crf 18 -c:a aac -b:a 192k \
    -movflags +faststart "$OUT"
else
  ffmpeg -v error -y -i "$IN" -loop 1 -framerate "$FPS" -t "$COVER_S" -i "$COVER" \
    -filter_complex "[0:v:0]fps=$FPS,scale=$W:$H,setsar=1,format=yuv420p[v0];\
[1:v]scale=$W:$H:force_original_aspect_ratio=increase,crop=$W:$H,fps=$FPS,setsar=1,format=yuv420p[v1];\
[v0][v1]concat=n=2:v=1:a=0[v]" \
    -map "[v]" -c:v libx264 -preset veryfast -crf 18 -movflags +faststart "$OUT"
fi

python3 -c "print(int(($DUR + $COVER_S/2) * 1000))"
