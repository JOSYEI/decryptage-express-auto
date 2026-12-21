#!/bin/bash
# Variables attendues : SLOTS, FENETRE, GH_TOKEN, secrets de publication. Lancé depuis la racine du dépôt.
set +e
git config user.name "de-auto"; git config user.email "de-auto@users.noreply.github.com"
mkdir -p work; PUB=0
for SA in ${SLOTS//,/ }; do
  export SCHEDULE_AT=$SA
  rm -rf work/out work/brief.json
  (cd work && python3 ../pipeline/sport/brief.py) || { echo "veille en échec : créneau ignoré"; continue; }
  grep -q '"status": *"ok"' work/brief.json || { echo "Aucun sujet vérifié pour ce créneau : rien à publier."; continue; }
  (cd work && python3 ../pipeline/sport/build_short.py) || { echo "montage en échec : créneau ignoré"; continue; }
  D=$(ls -d work/out/*-short 2>/dev/null | tail -1)
  [ -n "$D" ] && [ -f "$D/video.mp4" ] || { echo "Pas de vidéo."; continue; }
  if [ -z "$YT_REFRESH_TOKEN" ]; then   # pas de programmation par l'API : on attend l'heure pile (Make publie aussitôt)
    NOW=$(date +%s); [ "$SA" -gt "$NOW" ] && [ $((SA-NOW)) -lt 5400 ] && sleep $((SA-NOW))
  fi
  PUB=$((PUB+1))
  TAG="sport-$(date +%Y%m%d-%H%M%S)"
  gh release create "$TAG" "$D/video.mp4" "$D/cover.jpg" "$D/meta.json" --title "$TAG" --notes "Short sport automatique"
  B="https://github.com/$GITHUB_REPOSITORY/releases/download/$TAG"
  YT=false; python3 publish.py "$D" && YT=true || echo "YouTube direct non publié"
  FB=false; python3 publish_meta.py "$D" fb "$B/video.mp4" && FB=true || echo "Facebook direct non publié"
  if { [ "$YT" = false ] || [ "$FB" = false ]; } && [ -n "$HOOK" ]; then
    [ "$FB" = true ] && FULL=false || FULL=true
    jq -n --argjson full "$FULL" --argjson skip "$YT" --arg v "$B/video.mp4" --arg c "$B/cover.jpg" --slurpfile m "$D/meta.json" \
      '{full:$full, ig_metricool:true, skip_youtube:$skip, mode:"short", video_url:$v, cover_url:$c, title:$m[0].title, description:$m[0].description, tags:$m[0].tags, fb_text:($m[0].description[0:2000]), ig_text:"", pinned_comment:$m[0].pinned_comment}' \
      | curl -sS -X POST -H "Content-Type: application/json" -d @- "$HOOK"
  fi
  python3 publish_tiktok.py "$D" "$B/video.mp4" || echo "TikTok non publié"
  python3 blog.py "$D" >/dev/null 2>&1 || echo "blog non mis à jour"
  git add sport_history.json used_images.json docs 2>/dev/null || true
  git commit -m "Journal Short sport" || true
  git pull --rebase -q || true; git push || true
done
echo "$PUB" > work/pub_count

