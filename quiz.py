#!/usr/bin/env python3
"""Décryptage Express - mode QUIZ. Même machine que produce.py (voix, musique, montage), contenu = questions.
Sortie : OUT_DIR/DATE/long.mp4 (quiz de 8 questions), short_1..3.mp4 (1 question chacun), meta.json."""
import datetime, json, os, re, shutil, subprocess, sys, urllib.request
from PIL import Image, ImageDraw
import produce as P

THEMES = ["football", "culture générale", "drapeaux et pays du monde", "anime et manga", "cinéma", "musique", "sciences et nature"]
QPROMPT = """Tu écris un quiz pour la chaîne YouTube française « Décryptage Express », thème : {theme}.
Donne {n} questions à 3 choix (A, B, C), ton fun, tutoiement, accessibles au grand public.
RÈGLES STRICTES : uniquement des faits établis, stables et vérifiables (pas d'actualité récente, pas de
chiffres incertains) ; UNE seule bonne réponse sans ambiguïté ; difficulté croissante ; pas de piège
de formulation ; si tu as un doute sur un fait, ne pose pas la question.
Réponds UNIQUEMENT en JSON : {{"title": "titre viral avec mots-clés (max 90 car.)",
"description": "2 phrases", "hashtags": ["#..."] (8 à 12 bien nichés),
"hook": "phrase d'accroche de 8 mots max, ex: 90% des gens échouent à la 3e",
"questions": [{{"q": "...", "options": ["...", "...", "..."], "answer": 0, "fact": "explication courte, 1 phrase"}}]}}"""

DEMO = {"title": "Quiz culture générale : arriveras-tu à 5/5 ?", "description": "Quiz d'exemple.",
        "hashtags": ["#quiz", "#cultureg", "#quizfrancais", "#testtesconnaissances", "#decryptageexpress"],
        "hook": "Seulement 1 personne sur 10 fait 4/4",
        "questions": [
            {"q": "Quelle est la capitale de l'Australie ?", "options": ["Sydney", "Canberra", "Melbourne"], "answer": 1, "fact": "Sydney est plus grande, mais c'est bien Canberra la capitale."},
            {"q": "Combien de joueurs sont sur le terrain pour une équipe de football ?", "options": ["10", "11", "12"], "answer": 1, "fact": "Gardien compris, ça fait onze joueurs."},
            {"q": "Quelle planète est la plus proche du Soleil ?", "options": ["Vénus", "Mercure", "Mars"], "answer": 1, "fact": "Mercure tourne autour du Soleil en seulement 88 jours."},
            {"q": "De quelle couleur est le drapeau du Japon ?", "options": ["Un cercle rouge sur fond blanc", "Un cercle blanc sur fond rouge", "Un soleil jaune sur fond bleu"], "answer": 0, "fact": "Un disque rouge au centre d'un fond blanc."}]}


def llm_quiz(theme, n):
    key = P.ENV.get("LLM_API_KEY")
    if not key:
        sys.exit("LLM_API_KEY manquante")
    base = (P.ENV.get("LLM_BASE_URL") or "https://api.deepseek.com").rstrip("/")
    body = json.dumps({"model": P.ENV.get("LLM_MODEL") or "deepseek-chat", "temperature": 0.5,
                       "response_format": {"type": "json_object"},
                       "messages": [{"role": "user", "content": QPROMPT.format(theme=theme, n=n)}]}).encode()
    req = urllib.request.Request(base + "/chat/completions", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    txt = json.load(urllib.request.urlopen(req, timeout=180))["choices"][0]["message"]["content"]
    d = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
    d["questions"] = [q for q in d["questions"] if len(q["options"]) == 3 and q["answer"] in (0, 1, 2)]
    return d


def card(path, w, h, qn, total, q, state, count=None, n=0, hook=None):
    """state : 'ask' (question), 'count' (compte à rebours), 'answer' (réponse en vert)."""
    bg, accent = P.PALETTES[n % len(P.PALETTES)]
    img = Image.new("RGB", (w, h)); d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=tuple(int(b + 40 * y / h) for b in bg))
    vert = h > w
    d.rectangle([0, 0, w, 20 if vert else 14], fill=accent)
    ft = P.font(int(w * (0.058 if vert else 0.04)))
    lines = P.wrap(d, q["q"], ft, w * 0.86)
    lh = int(ft.size * 1.25); y = int(h * (0.13 if vert else 0.1))
    tag = P.font(int(w * (0.04 if vert else 0.026)))
    label = f"QUESTION {qn}/{total}" if total > 1 else (hook or "QUIZ EXPRESS")
    d.text((int(w * 0.07), int(h * 0.05)), label, font=tag, fill=accent)
    for l in lines:
        d.text(((w - d.textlength(l, font=ft)) / 2, y), l, font=ft, fill=(255, 255, 255), stroke_width=max(3, w // 350), stroke_fill=(0, 0, 0))
        y += lh
    fo = P.font(int(w * (0.05 if vert else 0.032)))
    bh = int(h * (0.1 if vert else 0.12)); gap = int(h * 0.025)
    y0 = int(h * (0.42 if vert else 0.4))
    for i, o in enumerate(q["options"]):
        top = y0 + i * (bh + gap)
        col = (255, 255, 255); fill = (255, 255, 255, 30); outline = accent
        if state == "answer":
            ok = (i == q["answer"]); outline = (60, 220, 120) if ok else (90, 90, 100)
        box = [int(w * 0.07), top, int(w * 0.93), top + bh]
        d.rounded_rectangle(box, radius=26, fill=(0, 0, 0) if state != "answer" else ((20, 90, 50) if i == q["answer"] else (25, 25, 30)),
                            outline=outline, width=6)
        txt = f"{'ABC'[i]}.  {o}"
        while d.textlength(txt, font=fo) > w * 0.8 and len(txt) > 8:
            txt = txt[:-2]
        d.text((int(w * 0.1), top + (bh - fo.size) // 2 - 4), txt, font=fo, fill=col if state != "answer" or i == q["answer"] else (150, 150, 160))
    if state == "count":
        fc = P.font(int(w * (0.22 if vert else 0.14)))
        s = str(count); d.text(((w - d.textlength(s, font=fc)) / 2, int(h * (0.72 if vert else 0.74))), s, font=fc, fill=accent,
                               stroke_width=6, stroke_fill=(0, 0, 0))
    if state == "answer":
        fa = P.font(int(w * (0.045 if vert else 0.028)))
        t = "✔ " + q["fact"]
        for k, l in enumerate(P.wrap(d, t, fa, w * 0.86)[:3]):
            d.text((int(w * 0.07), int(h * (0.76 if vert else 0.78)) + k * int(fa.size * 1.3)), l, font=fa, fill=(210, 255, 225))
    small = P.font(int(w * (0.03 if vert else 0.02)))
    d.text((int(w * 0.07), h - int(h * 0.05)), P.BRAND, font=small, fill=accent)
    img.save(path)


def tick(path, secs=5):
    """Compte à rebours sonore discret (un bip doux par seconde)."""
    import numpy as np, wave
    sr = 44100; out = np.zeros(int(sr * secs))
    for k in range(secs):
        t = np.arange(int(sr * 0.12)) / sr
        out[int(k * sr):int(k * sr) + len(t)] += 0.35 * np.sin(2 * np.pi * (660 if k < secs - 1 else 990) * t) * np.exp(-t * 25)
    w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((out * 32767).astype(np.int16).tobytes()); w.close()


def seg(png, aud, out, dur=None):
    P.run([P.FFMPEG, "-y", "-loop", "1", "-i", png, "-i", aud, "-vf", "format=yuv420p,fps=25", "-c:v", "libx264",
           "-preset", (P.ENV.get("PRESET") or "veryfast"), "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", out])


def build_question(q, qn, total, w, h, work, tag, n, hook=None):
    parts = []
    # 1) question + choix lus à voix haute
    txt = q["q"] + " " + " ".join(f"{'ABC'[i]}, {o}." for i, o in enumerate(q["options"]))
    a1 = os.path.join(work, f"{tag}_a1.mp3"); P.voice(txt, a1)
    p1 = os.path.join(work, f"{tag}_c1.png"); card(p1, w, h, qn, total, q, "ask", n=n, hook=hook)
    s1 = os.path.join(work, f"{tag}_s1.mp4"); seg(p1, a1, s1); parts.append(s1)
    # 2) compte à rebours 5 s : un chiffre par seconde
    tk = os.path.join(work, "tick.wav")
    if not os.path.exists(tk):
        tick(tk)
    for c in range(5, 0, -1):
        pc = os.path.join(work, f"{tag}_cd{c}.png"); card(pc, w, h, qn, total, q, "count", count=c, n=n)
        sc = os.path.join(work, f"{tag}_cd{c}.mp4")
        P.run([P.FFMPEG, "-y", "-loop", "1", "-i", pc, "-ss", str(5 - c), "-t", "1", "-i", tk, "-vf", "format=yuv420p,fps=25",
               "-t", "1", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-ar", "44100", sc])
        parts.append(sc)
    # 3) réponse
    ans = q["options"][q["answer"]]
    a3 = os.path.join(work, f"{tag}_a3.mp3"); P.voice(f"La bonne réponse : {'ABC'[q['answer']]}, {ans}. {q['fact']}", a3)
    p3 = os.path.join(work, f"{tag}_c3.png"); card(p3, w, h, qn, total, q, "answer", n=n)
    s3 = os.path.join(work, f"{tag}_s3.mp4"); seg(p3, a3, s3); parts.append(s3)
    out = os.path.join(work, f"{tag}.mp4"); P.concat(parts, out, work)
    return out


def main():
    day = datetime.date.today().isoformat()
    theme = P.ENV.get("QUIZ_THEME") or THEMES[datetime.date.today().toordinal() % len(THEMES)]
    quiz = DEMO if P.ENV.get("DEMO") == "1" or P.MOCK else llm_quiz(theme, 8)
    qs = quiz["questions"]
    out = os.path.join(P.OUT_DIR, day); work = os.path.join(out, "_tmp"); os.makedirs(work, exist_ok=True)
    longs = [build_question(q, i + 1, len(qs), 1920, 1080, work, f"L{i}", i) for i, q in enumerate(qs)]
    P.concat(longs, os.path.join(out, "long.mp4"), work)
    for k in range(min(3, len(qs))):
        q = qs[k]
        sh = build_question(q, 1, 1, 1080, 1920, work, f"S{k}", k + 2, hook=quiz.get("hook", "").upper()[:30])
        shutil.copy(sh, os.path.join(out, f"short_{k + 1}.mp4"))
    if not P.MOCK:
        for f in ["long.mp4"] + [f"short_{k}.mp4" for k in range(1, min(3, len(qs)) + 1)]:
            try:
                P.add_music(os.path.join(out, f), work, vol=0.07)
            except Exception as e:
                print("Musique ignorée :", e)
    tags = " ".join(quiz["hashtags"])
    desc = (quiz["description"] + f"\n\nThème : {theme}. Réponds en commentaire avec ton score !\nPlus de quiz : {P.BRAND}\n\n"
            "Quiz créé avec l'aide de l'IA (voix de synthèse). " + tags)
    json.dump({"date": day, "title": quiz["title"], "description": desc, "hashtags": quiz["hashtags"], "long": "long.mp4",
               "shorts": [f"short_{k}.mp4" for k in range(1, min(3, len(qs)) + 1)], "theme": theme, "ai_content": True},
              open(os.path.join(out, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    shutil.rmtree(work, ignore_errors=True)
    print("OK ->", out)


if __name__ == "__main__":
    main()
