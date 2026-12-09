#!/usr/bin/env bash
# 生成用于界面截图 / 功能测试的演示视频（仅开发用）
set -e
cd "$(dirname "$0")/.."
FF=$(.venv/bin/python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
OUT=${1:-/tmp/opencode/vt-demo}
mkdir -p "$OUT"

make_video () {
    local name="$1" source="$2" seconds="$3"
    if [ -f "$OUT/$name" ]; then
        return
    fi
    "$FF" -hide_banner -loglevel error -y \
        -f lavfi -i "$source" \
        -f lavfi -i "sine=frequency=440:duration=$seconds" \
        -t "$seconds" -c:v libx264 -preset ultrafast -pix_fmt yuv420p \
        -c:a aac -b:a 96k "$OUT/$name"
}

make_video "R- 2026年12月08日22时31分-60.618-86.810.mp4" \
    "gradients=size=1280x720:rate=30:duration=12:speed=0.02:c0=0x1b2b4d:c1=0x4b6cc7" 12
make_video "R- 2026年12月07日19时02分-120.4-158.2.mp4" \
    "mandelbrot=size=1280x720:rate=30" 16
make_video "R- 2026年12月06日20时15分-301.2-349.8.mp4" \
    "testsrc2=size=1280x720:rate=30" 9
make_video "R- 2026年12月05日21时44分-88.1-131.5.mp4" \
    "smptebars=size=1280x720:rate=30" 20
make_video "Steam Deck 串流测试.mp4" \
    "cellauto=size=1280x720:rate=30" 7
echo "演示视频已生成: $OUT"
ls -lh "$OUT"
