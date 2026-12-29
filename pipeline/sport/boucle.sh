#!/bin/bash
# Boucle de surveillance : tourne ~5 h 40, vérifie l'heure chaque minute, produit et publie chaque bloc à son heure
# (rattrape les retards de GitHub), puis relance sa suite avant de s'arrêter. Une relance horaire sert de filet de sécurité.
set +e
git config user.name "de-auto"; git config user.email "de-auto@users.noreply.github.com"
sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg && pip install -q pillow edge-tts 'opencv-python-headless<5' numpy "opencv-python-headless<5"
FIN=$(( $(date +%s) + 340*60 ))
while true; do
  git pull --rebase -q 2>/dev/null || true
  SORTIE=$(python3 pipeline/sport/porte.py)
  GO=$(echo "$SORTIE" | sed -n 's/^go=//p'); export FENETRE=$(echo "$SORTIE" | sed -n 's/^fenetre=//p')
  CLE=$(echo "$SORTIE" | sed -n 's/^cle=//p'); export SLOTS=$(echo "$SORTIE" | sed -n 's/^slots=//p')
  export SUJET=$(echo "$SORTIE" | sed -n 's/^sujet=//p')
  if [ "$GO" = "true" ]; then
    echo "== Bloc $CLE : veille $FENETRE, créneaux $SLOTS, sujet $SUJET"
    rm -f work/pub_count
    if [[ "$CLE" == *-plan ]]; then
      mkdir -p work; rm -f work/plan_jour.json
      (cd work && MODE=plan python3 ../pipeline/sport/brief.py)
      if [ -f work/plan_jour.json ]; then cp work/plan_jour.json plan_jour.json; git add plan_jour.json; git commit -qm "Plan du jour"; echo 1 > work/pub_count; fi
    else
      bash pipeline/sport/produire.sh
    fi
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
