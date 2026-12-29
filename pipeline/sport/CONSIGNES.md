# Consignes éditoriales — Shorts sport Décryptage Express

Règles validées par Josy le 29/12/2026. Elles sont appliquées dans le code (`brief.py`, `build_short.py`, `images.py`, `v5_auto.py`) et ne doivent pas être retirées.

## Validation avant publication
- Aucune vidéo n'est publiée sans l'accord de Josy : chaque Short est d'abord fabriqué puis montré en aperçu (vidéo, couverture, titre, description, sources).
- L'automatisation `sport.yml` reste en pause tant que le mode « aperçu puis publication sur validation » n'est pas en place.

## Modèle de référence : la vidéo Ramos (règle validée par Josy le 29/12/2026)
Toutes les vidéos copient, quel que soit le sport, la vidéo « XV de France : Thomas Ramos cash sur son accrochage avec Eben Etzebeth » (01/12/2026, fichier `tmp_media/ramos.mp4` du commit ff10d87, modèle d'origine `pipeline/templates/` du commit a88861c). Seule différence voulue : les images montrent les personnes du sujet (voir plus bas).

### Ce qui avait cassé (ne pas le refaire)
- 12/12/2026 (commits « Rugby : intégrer les corrections de montage… », écrits avec ChatGPT) : relecture logique de la voix supprimée, sous-titres réduits à 3 mots avec emojis et placés au milieu exact, couverture collée en première seconde de la vidéo, vitesse de lecture modifiée (0,92 à 1,05) et vidéo coupée net à 26 s, images remplacées par des plans de rugby génériques répétés.
- 21/12/2026 (commit « Nouveau habillage des Shorts ») : tout l'habillage refait. Marque en petit en haut à gauche, barre de progression, petites étiquettes, sous-titres en bas, images désaturées et bleutées, assombries vers le bas ; la carte d'information du début a disparu.
- 29/12/2026 : format de 40 à 55 s avec question finale. C'est abandonné au profit du modèle Ramos.

### Narration (110 à 125 mots, voix d'environ 40 s : demandé par Josy le 29/12/2026)
Style dépêche à la troisième personne, en 4 temps :
1. le contexte : l'événement d'origine avec le chiffre clé (score, montant, date, lieu), puis la tension (« Après …, la tension ne retombe pas. ») ;
2. le personnage et le fait : qui, présenté par sa qualité (« la star sud-africaine »), ce qu'il a dit ou fait et quand, avec une citation courte si possible ;
3. la phrase de récit, nominale et forte (« Récit d'un choc au sommet entaché de chambrages et de déclarations poivrées. ») ;
4. exactement « Abonne-toi à Décryptage Express. »
Pas de question dans la voix : elle va dans le commentaire épinglé. Voix Denise, vitesse +8 %.

### Titre, description, couverture
- Titre : « Équipe ou compétition : Prénom Nom + qualificatif fort (cash, sans filtre…) + sur + l'objet », 50 à 85 caractères, sans emoji ni hashtag.
- Description : la voix réécrite en un paragraphe (chiffres entre parenthèses), puis « Abonne-toi à Décryptage Express pour l'actu décryptée. », puis « Images d'illustration : Wikimedia Commons (licences libres). », puis 8 hashtags. Aucun emoji. Les crédits des images sont ajoutés à la suite.
- Couverture : photo assombrie, cadre cyan centré, surtitre (équipe ou compétition), NOM / VS en rouge / NOM, sous-titre orange (« L'ACCROCHAGE QUI FÂCHE »), « DÉCRYPTAGE EXPRESS » en cyan en haut.

### Habillage vidéo (`v5_auto.py`, copie du modèle)
- « DÉCRYPTAGE EXPRESS » centré en haut, souligné de cyan ; mention « Images : Wikimedia Commons (licences libres) » en bas.
- Carte d'information pendant les 4 à 6 premières secondes, par exemple « 40 - 34 / FRANCE · AFRIQUE DU SUD / FINALE · TWICKENHAM ».
- Puis une grande étiquette par phrase (rouge, cyan, orange en alternance).
- Gros sous-titres en majuscules au centre de l'écran (2 à 3 mots), mot prononcé en cyan. Aucun emoji.
- Une image toutes les 1,5 s, avec un petit zoom et un flash à chaque coupe, couleurs naturelles.
- Bouton rouge « S'ABONNER » avec cloche sur la dernière phrase, cercle et son de cloche 1,5 s après.
- Musique cinématique différente à chaque vidéo (tonalité, accords, tempo et instrument tirés du texte de la voix, demandé par Josy le 29/12/2026), aucun bruitage aux changements d'image ; vidéo = fin de voix + 2,6 s.

## Images : montrer les personnes et les équipes du sujet
- **Jamais de doublon dans une vidéo (règle de Josy, 29/12/2026)** : chaque image n'apparaît qu'une fois, un seul plan par vidéo source, les images trop ressemblantes sont écartées.
- On est une chaîne d'information sport : les photos et vidéos des sportifs, entraîneurs et clubs dont on parle sont la priorité. L'ancienne règle « jamais de personnes » est supprimée.
- Ordre : personnes du sujet, puis équipes, puis lieux (stade, compétition) en complément seulement.
- Source : Wikimedia Commons et Wikidata (photos et vidéos sous licence libre, par exemple une interview publiée sous CC BY). Les vidéos sont découpées en images fixes.
- Recadrage vertical automatique sur les visages. Une photo de personne sans visage visible est écartée.
- Homonymes écartés (exemple : Wesley Fofana footballeur et Wesley Fofana rugbyman).
- Couleurs naturelles (plus de filtre bleu désaturé). Une image toutes les 1,5 à 3 secondes (selon le nombre d'images différentes), comme dans la vidéo Ramos ; le cadrage reste sur le haut des photos de personnes (visages).
- Crédits (titre du fichier, auteur, licence) ajoutés automatiquement à la description.
- Photos de presse trouvées sur Google (AFP, Getty, Reuters, clubs) : pas en automatique, car elles sont protégées. Une réclamation peut donner un avertissement pour droits d'auteur sur YouTube (trois avertissements entraînent la suppression de la chaîne). Elles ne sont utilisables qu'avec une licence ou une autorisation.
