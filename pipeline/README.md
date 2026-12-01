# Pipeline Décryptage Express (Short / Reel) — qualité de référence

Dossier de travail : /home/claude/v<sujet>/ (copier pipeline/templates/*). Ordre exact :
1. tts.py  — éditer la variable T (voix off = faits vérifiés, finit par « Dis-le en commentaire ! »). Génère vo_full.mp3/json (mots + timings). Imprimer les indices des mots.
2. ml.py   — éditer la liste `pages` (pages Wikipédia de LIEUX/objets, jamais de photos de personnalités publiques) → img/*.jpg (dédoublonnées contre /home/claude/*/img). Prendre ceil(total/1.5) images, les copier dans img3/ (ordre mélangé).
3. v5.py   — éditer WID (chips d'info : (début,fin,'chip',(texte,couleur)) calés sur les mots) et brk (indices de FIN DE PHRASE : fin de phrase = fin du sous-titre). Le script lit img3/*.jpg.
4. audio5.py — musique cinématique, À LANCER AVANT v5.py. Aucun bruitage aux changements de scène.
5. python3 v5.py → out.mp4 (1080x1920, 24 fps, 1,5 s/image, durée = fin de voix + 2,6 s ; doit être 16–26 s sinon raccourcir la voix off).
6. cover.py → cover_<nom>.jpg ; desc.txt ; tags.txt (≤500 caractères).
7. Contrôler 2 images (ffmpeg -ss) : sous-titres centrés, chips corrects.
Publication : voir PUBLISH.md.
