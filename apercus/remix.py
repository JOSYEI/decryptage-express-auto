# Remplace uniquement le son des aperçus : même voix, mêmes images.
import json, os, shutil, subprocess as sp, sys
src = open("pipeline/sport/build_short.py").read()
voix = src[src.index("# 1) voix"):src.index("TOTAL = words[-1][2]")]
root = os.getcwd()
for n in ("fofana", "turpin"):
    os.chdir(root); shutil.rmtree("work", ignore_errors=True); os.makedirs("work"); os.chdir("work")
    b = json.load(open(f"{root}/apercus/briefs/{n}.json"))
    g = {"b": b, "asyncio": __import__("asyncio"), "json": json, "os": os, "sp": sp}
    exec(voix, g); w = g["words"]
    cta = [x[1] for x in w if x[0].lower().startswith("abonne")][-1]
    json.dump({"cta": cta}, open("cfg.json", "w"))
    sp.check_call([sys.executable, f"{root}/pipeline/sport/audio5.py"])
    v = f"{root}/apercus/{n}/video.mp4"
    sp.check_call(["ffmpeg", "-v", "error", "-y", "-i", v, "-i", "audio5.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", "out.mp4"])
    shutil.move("out.mp4", v)
