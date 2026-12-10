#!/usr/bin/env bash
set -euo pipefail

shopt -s nullglob
parts=(partes/parte-*.mp4)
test "${#parts[@]}" -eq 20
python3 - <<'PYTHON' > partes.txt
import json
import subprocess
from pathlib import Path

print("ffconcat version 1.0")
for path in sorted(Path("partes").glob("parte-*.mp4")):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=nb_frames", "-of", "json", str(path)
    ])
    frame_count = int(json.loads(result)["streams"][0]["nb_frames"])
    print(f"file '{path}'")
    print(f"duration {frame_count / 60:.9f}")
PYTHON

target=cruzamento-final_celular.mp4
ffmpeg -v error -f concat -safe 0 -i partes.txt -i locucao.wav \
    -map 0:v:0 -map 1:a:0 -c:v copy \
    -af 'loudnorm=I=-16:TP=-1.5:LRA=7:measured_I=-21.26:measured_TP=-1.91:measured_LRA=3.20:measured_thresh=-31.84:offset=0.46' \
    -c:a aac -b:a 160k -ar 44100 -ac 2 -movflags +faststart -metadata:s:a:0 language=eng "$target"

ffprobe -v error -show_streams -of json "$target" > verificacao.json
python - <<'PY'
import json

video, audio = json.load(open("verificacao.json"))["streams"]
timeline = json.load(open("montagem.json"))
expected = timeline[-1]["end_frame"]
assert video["codec_name"] == "h264"
assert (video["width"], video["height"], video["r_frame_rate"]) == (1920, 1080, "60/1")
assert video["avg_frame_rate"] == "60/1"
assert int(video["nb_frames"]) == expected, (video["nb_frames"], expected)
assert audio["codec_name"] == "aac" and audio["sample_rate"] == "44100"
assert abs(float(video["duration"]) - float(audio["duration"])) < 1 / 60
assert float(video["start_time"]) == float(audio["start_time"]) == 0
print(f"{expected} frames; duration {video['duration']} s; {len(timeline)} visual beats")
PY
ffmpeg -v error -xerror -i "$target" -f null -
