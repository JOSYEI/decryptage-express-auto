# Publication via Chrome (extension Claude in Chrome)
Découpe : split -b 3700000 -d -a 2 out.mp4 up_ ; max 3,8 Mo par file_upload, un appel par morceau (hors browser_batch).
## YouTube Studio
- navigate https://studio.youtube.com/channel/UCUwq8QxrO-DulXvTwH2lT0w/videos/upload?d=ud
- JS : créer 4 <input type=file id=cx0..3> ; find → refs ; file_upload un morceau par input.
- JS (IIFE, sans retourner l'URL) : new File([cx0..cx3 files],'nom.mp4',{type:'video/mp4'}) → DataTransfer sur l'input file de la page (celui sans id cx) + dispatchEvent('change').
- Titre/description : éléments '#textbox' (0 = titre, 1 = description) avec focus + execCommand('selectAll') + insertText.
- Couverture : find « file-loader » (accept image/jpeg) → file_upload cover.
- Public « pas conçue pour les enfants » ; scroller : Catégorie → Sport ; tags (ref « Tags », cliquer, taper avec virgule finale) ; Langue déjà Français.
- Suivant ×3 → Public → Publier. L'ID de la vidéo est dans le lien final (attention l minuscule / I majuscule : tester les deux).
- Commentaire épinglé : ouvrir watch?v=ID, scroller, JS : #simplebox-placeholder click → #contenteditable-root insertText → #submit-button button click. Puis ⋮ → Épingler → confirmer « Épingler ».
## Facebook Reel
- navigate https://www.facebook.com/reels/create ; injecter les 4 inputs ; file_upload ; fusion dans l'input video/* de la page.
- Description : div[role=textbox][contenteditable=true] execCommand. « Choisir une couverture » → file_upload sur l'input de la boîte « Choisir une miniature ».
- Suivant → Publier ; si fenêtre « Vous organisez un évènement ? » → « Publier la publication d'origine ».
- browser_batch : une seule tabId ; navigation vers un autre domaine = appel séparé.
