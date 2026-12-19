#!/usr/bin/env python3
"""Couverture animee + audio + paroles (LRC) -> out/clip.mp4"""
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
A, OUT = ROOT / "assets", ROOT / "out"
OUT.mkdir(exist_ok=True)
cfg = json.loads((ROOT / "config.json").read_text()) if (ROOT / "config.json").exists() else {}
W, H = (1080, 1920) if cfg.get("format", "portrait") == "portrait" else (1920, 1080)
FPS = 30

def find(exts):
    for e in exts:
        for p in sorted(A.glob("*" + e)):
            return p
    sys.exit("Fichier manquant dans assets/ : " + str(exts))

audio, cover = find([".mp3", ".wav", ".m4a", ".flac"]), find([".png", ".jpg", ".jpeg"])
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
      "format=duration", "-of", "csv=p=0", str(audio)]).strip())

def ts(t):
    return "%d:%02d:%05.2f" % (int(t // 3600), int(t % 3600 // 60), t % 60)

def clean(s):
    return s.replace("{", "(").replace("}", ")").replace("\n", " ").strip()

ev = []
if cfg.get("title"):
    ev.append("Dialogue: 0,%s,%s,Titre,,0,0,0,,%s" % (ts(0), ts(dur), clean(cfg["title"])))
if cfg.get("subtitle"):
    ev.append("Dialogue: 0,%s,%s,SousTitre,,0,0,0,,%s" % (ts(0), ts(dur), clean(cfg["subtitle"])))

lines = []
lrc = A / "lyrics.lrc"
if lrc.exists():
    for raw in lrc.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)", raw.strip())
        if m:
            lines.append((int(m.group(1)) * 60 + float(m.group(2)), m.group(3)))
    lines.sort()
for i, (t, txt) in enumerate(lines):
    end = lines[i + 1][0] if i + 1 < len(lines) else dur
    if txt.strip():
        ev.append("Dialogue: 0,%s,%s,Paroles,,0,0,0,,%s" % (ts(t), ts(min(end, dur)), clean(txt)))

head = """[Script Info]
ScriptType: v4.00+
PlayResX: %d
PlayResY: %d
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Paroles,DejaVu Sans,%d,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,80,80,%d,1
Style: Titre,DejaVu Sans,%d,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,2,0,1,3,1,8,60,60,%d,1
Style: SousTitre,DejaVu Sans,%d,&H00C8C8C8,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,2,1,8,60,60,%d,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" % (W, H, int(H*.035), int(H*.22), int(H*.045), int(H*.06), int(H*.022), int(H*.10))
(ROOT / "lyrics.ass").write_text(head + "\n".join(ev) + "\n", encoding="utf-8")

wh, bw, bh = int(H*.09), int(W*1.25), int(H*1.25)
fc = (
 "[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,fps=%d,"
 "zoompan=z='min(1+0.00035*on,1.20)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=%dx%d:fps=%d[bg];"
 "[1:a]showwaves=s=%dx%d:mode=cline:rate=%d:colors=0xFFFFFF@0.8[w];"
 "[bg][w]overlay=0:%d[bgw];"
 "[bgw]ass=lyrics.ass,fade=t=in:st=0:d=1,fade=t=out:st=%.2f:d=2[v];"
 "[1:a]afade=t=in:st=0:d=1,afade=t=out:st=%.2f:d=2[a]"
) % (bw, bh, bw, bh, FPS, W, H, FPS, W, wh, FPS, H - wh - int(H*.05), max(dur-2, 0), max(dur-2, 0))

subprocess.run(["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1",
 "-i", str(cover), "-i", str(audio), "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
 "-t", "%.2f" % dur, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
 "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k",
 "-movflags", "+faststart", str(OUT / "clip.mp4")], check=True, cwd=ROOT)
print("OK ->", OUT / "clip.mp4", "%.1f s" % dur)
