# Décryptage Express — contexte complet pour tout agent

Ce fichier est la référence. Il décrit ce qu'est le projet, ce qui tourne réellement, ce qui est cassé aujourd'hui, ce qu'un agent doit vérifier chaque jour, et ce qu'il n'a pas le droit de faire. Tout ce qui est marqué « vérifié » a été constaté dans le dépôt ou dans les logs GitHub, avec la preuve citée.

Dernière mise à jour : 20/12/2026, 23h45 (Paris), par audit lecture seule.

---

## 1. Identité du projet

- **Média** : Décryptage Express. Propriétaire : Josy (EI JOSY).
- **Positionnement** : actualité sportive **multisport** (football, rugby, F1, tennis, basket, cyclisme, hand, judo…), format Short vertical sur le modèle de la vidéo Ramos du 01/12/2026 (voix d'environ 40 s, récit en 4 temps, photos des personnes du sujet, aucune publication sans validation de Josy) : voir `pipeline/sport/CONSIGNES.md`, qui fait foi.
- **Direction abandonnée** : le « rugby uniquement » (XV de France, Top 14, Dupont, Ramos, Etzebeth…). Elle a structuré le projet jusqu'à mi-décembre. Elle ne doit pas revenir : ni dans les requêtes de veille, ni dans les bios, ni dans les titres. Un agent qui voit encore « rugby » dans un réglage doit le signaler comme obsolète, pas le réutiliser.
- **Objectif économique** : monétiser l'audience (AdSense sur le blog, liens d'affiliation multisport), faire croître les abonnés, et alimenter le site `decryptageexpress.com`.

## 2. Adresses et comptes

| Canal | Identifiant | État connu |
|---|---|---|
| Dépôt | `github.com/JOSYEI/decryptage-express-auto` (public, branche `main`) | Actif, ~1,1 Go (vidéos et images dans l'historique) |
| Site / blog | `https://decryptageexpress.com` (GitHub Pages depuis `docs/`) | En ligne |
| Email pro | `contact@decryptageexpress.com` | — |
| YouTube | `@DecryptageExpressOfficiel` | ~102 abonnés, ~164 k vues / 30 jours |
| Facebook | Page « Décryptage Express » | ~457 abonnés, publication via Graph API v21.0 |
| Instagram | `decryptageexpress` | ~8 abonnés, bio à finir de passer en multisport |
| TikTok | « Décryptage Express ⚡ » | ~11 abonnés, publication via Buffer |
| X | `@Decryptagesport` (ex-`@DecryptageXV`) | Bio vide, quasi inactif |

Aucune création de compte, aucune saisie de mot de passe, aucune modification de réglage de plateforme ne se fait sans accord explicite de Josy.

## 3. Ce qui tourne réellement (GitHub Actions)

Tous les workflows de production sont **actifs** dans le dépôt. Vérifié le 20/12/2026.

| Workflow | Déclencheur | Rôle | État |
|---|---|---|---|
| `sport.yml` — « Short sport (boucle, veille, vidéo, publication…) » | cron `17 * * * *` + manuel | **C'est le cœur du média.** Boucle de 5 h 40 qui produit et publie les Shorts sport | actif |
| `shorts.yml` — « Short (collecte 1 h avant publication) » | **manuel uniquement** | Ancien pipeline tech/IA (`collect.py` + `render.py`) | actif mais jamais déclenché seul |
| `plan.yml` | manuel | Rend un script écrit à la main, sans publier | actif |
| `presentation.yml` | manuel | Vidéo de présentation de la chaîne | actif |
| `programme.yml` | — | Programmation Facebook/Instagram depuis `planning.json` | actif |
| `blog.yml` — « Blog (articles + vidéos YouTube intégrées) » | cron | Génère le blog dans `docs/` | actif |
| Blog depuis les Shorts | à chaque publication (`produire.sh`) | `blog.py <dossier>` crée une fiche `docs/data/` + la page article, puis reconstruit l'accueil | actif |
| `bilan.yml` | cron | Bilan analytics quotidien | actif |
| `daily.yml.disabled`, `long.yml.disabled` | — | Désactivés volontairement | ne pas réactiver sans accord |

Point important : `shorts.yml` n'a **aucun cron**. Il ne tourne que si on le lance à la main. Le seul flux automatique est `sport.yml`. Si un audit parle de « 6 Shorts par jour toutes les 4 heures » (ce que dit le `README.md`), c'est l'ancien plan : ce n'est plus ce qui tourne.

## 4. Le pipeline sport, étape par étape

`sport.yml` → `pipeline/sport/boucle.sh` → `porte.py` → `produire.sh` → `brief.py` → `build_short.py` → `publish.py` / `publish_meta.py` / `publish_tiktok.py`.

### 4.1 La boucle (`boucle.sh`)

- Installe `ffmpeg`, `pillow`, `edge-tts`, `numpy`, puis tourne **340 minutes** (`timeout-minutes: 355` dans le YAML).
- Toutes les 60 secondes : `git pull --rebase`, appel de `porte.py`, et si `go=true`, production du bloc.
- Après chaque bloc : `memoriser.py` met à jour `sport_state.json`, commit, `git pull --rebase`, `git push`.
- À la fin : `gh workflow run sport.yml --ref main` pour relancer la boucle suivante. Le cron horaire est le filet de sécurité.
- Conséquence : un run « en cours » pendant plusieurs heures est **normal**. Ne pas le signaler comme bloqué.

### 4.2 La porte horaire (`porte.py`)

- Fuseau `Europe/Paris`.
- **Bloc `plan`** : une fois par jour, à partir de **5h30** (`m >= 330`), si `sport_state.json` ne contient pas déjà `<jour>-plan` terminé. Il produit `plan_jour.json` : la liste des tendances sport du jour.
- **Blocs de publication** : un par sujet du plan. Créneau du sujet *i* : `6h + i × pas`, avec `pas = clamp(1020 / nb_sujets, 15, 60)` minutes. Fenêtre de tolérance : de −30 min à +120 min autour du créneau. Rien après 23h45.
- Les créneaux 6h/10h/14h/18h/22h fixes n'existent plus. Ils sont remplacés par ce calcul.
- **Conséquence critique** : si `plan_jour.json` n'existe pas, aucun bloc de publication n'est jamais armé, et **la journée est perdue**. Et si le plan n'est écrit qu'en fin de journée, tous les créneaux sont déjà hors fenêtre : la journée est perdue aussi. Le plan doit réussir tôt (5h30–8h).

### 4.3 La production (`produire.sh`)

Pour chaque créneau : `brief.py` → vérifie `"status": "ok"` dans `work/brief.json` → `build_short.py` (montage, voix, sous-titres) → `work/out/*-short/video.mp4` → Release GitHub `sport-AAAAMMJJ-HHMMSS` (vidéo + cover + meta.json) → `publish.py` (YouTube) → `publish_meta.py fb` (Facebook) → si l'un des deux échoue et que `MAKE_WEBHOOK_URL` existe, envoi du payload au webhook Make (secours). Puis commit de `sport_history.json` et `used_images.json`.

### 4.4 La veille et la rédaction (`brief.py`)

- Sources RSS : Google Actualités (`polémique sport français`, rugby Top 14, sanction/enquête sport France), Bing News, RMC Sport, Le Monde, France Info, 20 Minutes, Le Figaro, Libération… Plus les tendances Google France (`TOP`), triées par volume de recherche.
- Regroupe les articles qui parlent de la même histoire, exige **au moins deux médias différents**, calcule un score.
- Chaîne de modèles, dans l'ordre : modèles gratuits OpenRouter (si `OPENROUTER_API_KEY` et modèles `:free` DeepSeek/Qwen/Prime-Intellect), puis `text.pollinations.ai` (`openai-fast`, puis `openai`), puis **Ollama local** sur le runner (`qwen3:4b`, conteneur `de-rugby-ollama`, `num_ctx 12288`). Budget total de rédaction : 1200 s.
- Lisibilité : `texte_article()` lit la méta-description et les 8 premiers paragraphes. Si un site refuse l'accès, le texte est vide. Il faut **au moins 2 articles lisibles**, sinon le sujet est écarté (`moins de 2 articles lisibles (0)`). Depuis la PR #65 (fusionnée le 20/12 à 22h51), un repli utilise les titres et les extraits RSS quand les articles sont illisibles.

### 4.5 Les règles de rédaction (dans le prompt de `brief.py`)

- Short de 22 secondes maximum.
- Voix off de 36 à 42 mots (jamais plus de 44), tutoiement, phrases courtes.
- Au moins 4 faits précis venus d'au moins 2 articles de médias différents, dont une citation attribuée quand elle existe.
- Structure en trois temps : ce qui s'est passé → le décryptage (l'enjeu) → une question qui oppose deux camps (« Scandale ou choix justifié ? », « Qui a raison ? »).
- Dernière phrase, exactement : « Dis-le en commentaire et abonne-toi ! »
- Aucun fait, chiffre ou nom absent des articles. Aucun artiste, rappeur, influenceur ou people hors sport.
- Pas de quiz (les quiz Facebook ont été retirés de la ligne éditoriale ; il reste des Reels quiz à nettoyer sur la page).
- `meta.json` alimente la description YouTube et Facebook ; `publish_meta.py` ajoute systématiquement « 📖 Article complet et toutes nos vidéos : https://decryptageexpress.com ».

### 4.6 La publication

| Script | Réseau | Secrets nécessaires |
|---|---|---|
| `publish.py` | YouTube (upload résumable + miniature + commentaire épinglé) | `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` |
| `publish_meta.py fb` | Facebook Reel (Graph API v21.0) | `FB_PAGE_ID`, `FB_PAGE_TOKEN` |
| `publish_meta.py ig` | Instagram Reel | idem + `IG_USER_ID` |
| `publish_tiktok.py` | TikTok via Buffer | `BUFFER_API_KEY` (expire, à renouveler) |
| Webhook Make | Secours quand YouTube ou Facebook échoue | `MAKE_WEBHOOK_URL` |

Si `YT_REFRESH_TOKEN` est absent, `produire.sh` attend l'heure pile avant de publier, et c'est Make qui publie. C'est un mode dégradé, pas un bug.

## 5. Fichiers d'état : qui dit la vérité

| Fichier | Contenu | Autorité |
|---|---|---|
| `sport_state.json` | Blocs traités : `<jour>-plan`, `<jour>-s00`, `<jour>-s01`… avec `tries`, `done`, `publiees` | **Fichier de vérité** pour savoir ce qui est réellement sorti |
| `plan_jour.json` | Sujets du jour et leur ordre | Absent = aucune publication possible ce jour |
| `sport_history.json` | Journal des sujets publiés (sujet, titre, date) | Source pour éviter les doublons |
| `used_images.json`, `used_clips.json` | Médias déjà utilisés | Évite les répétitions visuelles |
| `log.csv` | Journal de l'**ancien pipeline tech/IA** (Nvidia, Jensen Huang, robots…) | Ne concerne pas le sport |
| `journal/quiz-fb/*.txt` | Traces des quiz Facebook (« 2026-12-20 accepte ») | Vestiges à archiver |
| `planning.json`, `modele_publication.json` | Plan de publication Facebook/Instagram (heures, réseaux) | Utilisé par `programme.yml` |

Piège classique : `log.csv` ne prouve rien sur les Shorts sport. Seuls `sport_state.json` et `sport_history.json` font foi.

## 6. État vérifié le 20/12/2026

### 6.1 Ce qui marche

- Les workflows de production sont actifs.
- La boucle tourne : run `50689298328` (dispatch manuel, 20/12 22h34 UTC) en cours ; run `50695358727` (cron 23h33) en attente derrière lui — normal, le groupe de concurrence `sport` ne s'annule pas.
- La veille collecte : log du run `50637913280` → `veille : 42 articles recoupés, 30 retenus, 15 mots tendance`.
- Le modèle local répond : `modèle : qwen3:4b` apparaît dans les logs.
- PR #65 fusionnée (commit `0522e21`, 20/12 22h51) : repli sur titres et extraits RSS quand les articles sont illisibles.

### 6.2 Ce qui ne marche pas — le point le plus important

**Aucun Short sport n'a été publié entre le 14/12 et le 20/12 inclus.** Preuve : dans `sport_state.json`, tous les blocs du 15/12 au 20/12 sont à `"publiees": 0`. Les seules publications récentes sont le 13/12 à 6h, le 14/12 à 14h et le 14/12 à 22h. Le dernier sujet au journal (`sport_history.json`) est « Kolbe avait préparé son contre sur Ramos », le 14/12 à 20h34.

Chaîne causale constatée dans le log du run `50637913280` (20/12, 14h32 UTC) :

```
veille : 42 articles recoupés, 30 retenus, 15 mots tendance
LLM openai-fast HTTPError 400
LLM openai HTTPError 402
modèle : qwen3:4b
SKIP: moins de 2 articles lisibles (0)
Aucun sujet vérifié pour ce créneau : rien à publier.
```

Deux causes, dans cet ordre :

1. **Les fournisseurs LLM distants sont hors service.** Pollinations répond 400 puis **402 (paiement requis)** : l'API gratuite ne suffit plus. OpenRouter n'apparaît pas dans la chaîne, donc soit `OPENROUTER_API_KEY` est absent, soit aucun modèle `:free` ne correspond aux préfixes attendus. Seul le modèle local `qwen3:4b` fonctionne, lentement.
2. **Les articles ne sont pas lisibles.** Les sites d'actualité refusent le robot ou servent du JavaScript : `texte_article()` revient vide, le seuil de 2 articles lisibles n'est pas atteint, le sujet est écarté. C'est exactement ce que la PR #65 corrige, et cette correction n'a pas encore tourné en conditions réelles.

Le même run a aussi montré le bloc `2026-12-20-plan` qui repartait toutes les minutes (22h28, 22h29, 22h30) avant d'être marqué fait : la veille du plan a échoué trois fois, et sans plan, aucune publication n'était possible ce jour-là.

### 6.3 Ce qui n'est pas déterminé

- Pourquoi une partie des runs `sport` sont `cancelled` (ex. `50668718491`, `50653115736`, `50600091690`). Hypothèses : lancement manuel qui remplace un run, concurrence, ou annulation volontaire. Non prouvé : les logs d'annulation ne donnent pas de motif.
- Les runs `pages-build-deployment` annulés sont normaux : un déploiement Pages plus récent remplace le précédent.
- Validité des tokens YouTube, Facebook, Instagram, Buffer : non vérifiable sans déclencher une publication. Seul indice : l'absence de « YouTube direct non publié » dans les logs des rares runs qui ont publié.
- Liens d'affiliation : aucun lien tracké identifié dans `docs/` ni dans les descriptions.

## 7. Routine quotidienne (lecture seule, dans cet ordre)

1. **`sport_state.json`** : quels blocs existent pour aujourd'hui ? `-plan` est-il `done` ? Combien de blocs `-sNN` ? Combien de `publiees: 1` ? Si `-plan` est fait mais `publiees: 0`, la veille du plan a échoué.
2. **`plan_jour.json`** : présent ? combien de sujets ? Sinon, la journée est perdue, il faut le dire tout de suite.
3. **Runs des 24 dernières heures** (`sport.yml`) : identifiant, statut, heure. Un run long est normal. Un `cancelled` doit être signalé sans inventer de cause.
4. **Log du dernier run** : chercher `LLM`, `lisibles`, `Aucun sujet vérifié`, `modèle :`. C'est là que se lit la panne du jour.
5. **Dernières publications réelles** : `sport_history.json` pour la date et le titre, puis la chaîne YouTube pour vérifier la vidéo, la couverture et le CTA final.
6. **Cohérence éditoriale** : les titres récents sont-ils multisport ? Sinon, signaler.

Chaque point doit être rendu avec une preuve : extrait de fichier, identifiant de run, extrait de log, URL. Pas de ✅ sans preuve. Pas de conclusion « ça marche » sur la base d'un run « success » : un run peut réussir en ne publiant rien.

## 8. Routine hebdomadaire

- Vérifier que `README.md` ne raconte plus l'ancien plan (il parle encore de « chaque jour à 6h », de `PEXELS_API_KEY`, de « cible : tout sujet IA »). C'est faux depuis le passage au sport.
- Vérifier la cohérence des bios : multisport partout, plus de « rugby ».
- Lister les Reels Facebook restants et repérer les quiz (titres du type « 01 – 1987 », « 04 – Demi-finale 1999 », « 07 – 2007 »). Les signaler pour validation, ne rien supprimer.
- Archiver `journal/quiz-fb/`.
- Point monétisation : liens d'affiliation actifs ? AdSense en place sur `docs/` ? Sinon, le signaler comme priorité.
- Vérifier que `daily.yml.disabled` et `long.yml.disabled` sont toujours volontairement désactivés.

## 9. Garde-fous

- Ne jamais créer de compte (affiliation, réseau social, outil) sans accord explicite.
- Ne jamais saisir de mot de passe ni contourner une authentification : passer la main à Josy.
- Ne jamais supprimer une vidéo, un post, une branche, un fichier ou un secret sans accord écrit.
- Ne jamais réactiver un workflow `.disabled`.
- Ne jamais réintroduire le rugby-only.
- Ne jamais afficher un token, même partiellement.
- Ne jamais conclure « OK » sans preuve. Si une information n'est pas accessible (API sociale, secrets), écrire « non vérifié » et indiquer où chercher.
- Une tâche à la fois. Un audit quotidien en six points séquentiels reste une seule tâche ; deux chantiers différents dans la même session, non.

## 10. Priorités actuelles, dans l'ordre

1. **Republier.** Vérifier que le premier run contenant la PR #65 produit bien un sujet (log : plus de `moins de 2 articles lisibles (0)`), et que `sport_state.json` passe à `publiees: 1`.
2. **Réparer la chaîne LLM.** Pollinations est payant (402). Il faut soit une clé OpenRouter avec des modèles gratuits effectivement disponibles, soit accepter que `qwen3:4b` local soit le seul moteur et dimensionner les délais en conséquence.
3. **Fiabiliser le plan du jour.** Le plan doit réussir entre 5h30 et 8h. Un plan écrit à 22h ne publie rien. Prévoir un rattrapage explicite.
4. **Corriger l'automatisation OpenHands « Décryptage Express — audit quotidien »** : elle est active, mais son cron est `0 9 * * *` en `America/New_York` (soit 15h à Paris, pas 8h30), son `timeout` est de 600 s (10 min), aucun dépôt n'est attaché (`repos: []`) et aucun budget maximal n'est fixé.
5. **Nettoyer la documentation** : `README.md` obsolète, `journal/quiz-fb` à archiver.
6. **Monétisation** : liens d'affiliation multisport, AdSense.
7. **Bios et présence** : Instagram en multisport, X avec bio et lien.

## 11. Format de rapport attendu

Un tableau, puis une phrase de prochaine action.

| Point | Statut | Preuve | Prochaine action |
|---|---|---|---|
| Plan du jour | ✅ / ⚠️ / ❌ | `sport_state.json` : `2026-12-20-plan` done, `publiees: 0` | Relancer la veille du plan |
| Publication | ❌ | Aucun bloc `-sNN` aujourd'hui | Vérifier le log LLM |

Règles du rapport : une preuve par ligne, « non vérifié » quand ce n'est pas accessible, aucune recommandation destructive, une seule prochaine action concrète.

## 12. Commandes utiles

```bash
# État des workflows
gh api repos/JOSYEI/decryptage-express-auto/actions/workflows/sport.yml --jq '.state'

# Derniers runs sport
gh run list --repo JOSYEI/decryptage-express-auto --workflow=sport.yml --limit 10 \
  --json databaseId,status,conclusion,createdAt,event

# Lire un fichier sans cloner (dépôt volumineux)
gh api repos/JOSYEI/decryptage-express-auto/contents/sport_state.json --jq '.content' | base64 -d

# Chercher la panne dans un run
gh run view <RUN_ID> --repo JOSYEI/decryptage-express-auto --log \
  | grep -iE "LLM|lisibles|modèle|Aucun sujet|plan"
```

Éviter `git clone` complet : le dépôt fait plus d'un gigaoctet à cause des vidéos. Utiliser l'API, ou un clone superficiel avec filtre.

## 13. Idées fausses à ne pas répéter

- « Un run dure 20 minutes » → la boucle est prévue pour 5 h 40. Un run long est normal.
- « Publication à 6h, 10h, 14h, 18h et 22h » → les créneaux sont calculés à partir du plan du jour, un par sujet.
- « `collect.py` est la veille sport » → `collect.py` appartient à l'ancien pipeline tech/IA. La veille sport est dans `pipeline/sport/brief.py`.
- « `log.csv` montre ce qui a été publié » → non, c'est `sport_state.json` et `sport_history.json`.
- « Le run est `success`, donc ça a publié » → un run peut réussir en ne publiant rien. Vérifier `publiees`.
- « Il faut réactiver `daily.yml` pour publier » → non, `sport.yml` suffit.
