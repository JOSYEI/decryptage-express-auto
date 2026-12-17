#!/bin/bash
# Boucle de surveillance : tourne ~5 h 40, vérifie l'heure chaque minute, produit et publie chaque bloc à son heure
# (rattrape les retards de GitHub), puis relance sa suite avant de s'arrêter. Une relance horaire sert de filet de sécurité.
set +e
git config user.name "de-auto"; git config user.email "de-auto@users.noreply.github.com"
sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg fonts-noto-color-emoji && pip install -q pillow edge-tts numpy
FIN=$(( $(date +%s) + 340*60 ))
while true; do
  git pull --rebase -q 2>/dev/null || true
  # Une seule série, aux dates autorisées. Indépendante des blocs d'actualité.
  if [ "$FORCER" != "true" ] && [[ "$(date -u +%Y%m%d-%H%M)" =~ ^202612(1[4-9]|2[0-5])-(095[7-9]|100[0-9])$ ]]; then
    timeout 300 python3 pipeline/sport/quiz_facebook.py --live || echo "::warning::Contrôler le journal du quiz Facebook"
  fi
  SORTIE=$(python3 pipeline/sport/porte.py)
  GO=$(echo "$SORTIE" | sed -n 's/^go=//p'); export FENETRE=$(echo "$SORTIE" | sed -n 's/^fenetre=//p')
  CLE=$(echo "$SORTIE" | sed -n 's/^cle=//p'); export SLOTS=$(echo "$SORTIE" | sed -n 's/^slots=//p')
  if [ "$GO" = "true" ]; then
    echo "== Bloc $CLE : veille $FENETRE, créneaux $SLOTS"
    rm -f work/pub_count
    bash pipeline/sport/produire.sh
    if [ "$CLE" != "forcer" ]; then
      CLE="$CLE" python3 pipeline/sport/memoriser.py
      git add sport_state.json && git commit -qm "État Short sport" || true
      git pull --rebase -q || true; git push || true
    fi
  fi
  [ "$FORCER" = "true" ] && exit 0
  [ "$(date +%s)" -ge "$FIN" ] && break
  sleep 60
done
gh workflow run sport.yml --ref main && echo "relance programmée"
