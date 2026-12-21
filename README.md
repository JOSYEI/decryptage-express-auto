# Décryptage Express — production automatique

Média d'actualité sportive **multisport** : Shorts verticaux d'environ 22 secondes, faits vérifiés, une question à deux camps, appel à l'abonnement à la fin.

Le rugby n'est plus la seule cible : football, F1, tennis, basket, cyclisme, hand, judo… Tous les sports.

## Ce qui tourne

Un seul flux automatique : **`sport.yml`**.

```
sport.yml (cron 17 * * * * + manuel)
└── pipeline/sport/boucle.sh          boucle de 5 h 40, un passage par minute
    ├── porte.py                      heure de Paris -> quel bloc traiter maintenant
    ├── brief.py                      veille RSS + tendances, rédaction, vérification
    ├── build_short.py                voix, sous-titres, montage, cover
    ├── publish.py                    YouTube
    ├── publish_meta.py fb|ig         Facebook Reel, Instagram Reel
    └── publish_tiktok.py             TikTok via Buffer
```

- **Plan du jour** : une fois par jour entre 5h30 et midi, `brief.py` en mode `plan` écrit `plan_jour.json` (6 sujets maximum).
- **Créneaux** : un par sujet, calculés à partir de l'heure de création du plan, entre 6h et 23h45.
- **État** : `sport_state.json` est le fichier de vérité (`<jour>-plan`, `<jour>-s00`… avec `publiees`).

## Réglages (Settings > Secrets and variables > Actions)

| Secret | Usage |
|---|---|
| `OPENROUTER_API_KEY` | Modèles gratuits, première tentative de rédaction |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | Publication YouTube directe |
| `FB_PAGE_ID`, `FB_PAGE_TOKEN` | Facebook Reel (et Instagram si `IG_USER_ID`) |
| `BUFFER_API_KEY` | TikTok |
| `MAKE_WEBHOOK_URL` | Secours quand YouTube ou Facebook échoue |

Sans `OPENROUTER_API_KEY`, la rédaction tombe sur Pollinations (souvent payant, erreur 402) puis sur le modèle local `qwen3:4b` du runner.

## Autres workflows

- `blog.yml` : articles et vidéos intégrées dans `docs/` (GitHub Pages).
- `bilan.yml` : analytics quotidiennes.
- `programme.yml` : programmation Facebook/Instagram depuis `planning.json`.
- `plan.yml`, `presentation.yml` : rendus manuels.
- `shorts.yml` : ancien pipeline tech/IA (`collect.py`), **manuel uniquement**.
- `daily.yml.disabled`, `long.yml.disabled` : désactivés volontairement.

## Tester

Onglet Actions > « Short sport (boucle, veille, vidéo, publication…) » > Run workflow > `forcer: true` : un seul passage, publication dans 20 minutes.

## Documentation

`AGENTS.md` décrit le projet en détail : pipeline, règles éditoriales, pannes connues, routine de vérification et garde-fous.
