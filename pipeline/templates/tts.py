import asyncio,edge_tts,json
T="Neymar balance tout ! Sur la chaîne brésilienne Band, l'attaquant de Santos raconte son départ de Barcelone. Selon lui, tout vient d'une prime de fidélité. À Paris, il dit avoir gagné quatre fois plus qu'au Barça. Il revient aussi sur sa rupture avec Mbappé. Qui a raison ? Dis-le en commentaire !"
async def m():
    c=edge_tts.Communicate(T,'fr-FR-DeniseNeural',rate='+8%',boundary='WordBoundary',proxy=__import__('os').environ.get('HTTPS_PROXY'));w=[]
    with open('vo_full.mp3','wb') as f:
        async for ch in c.stream():
            if ch['type']=='audio':f.write(ch['data'])
            elif ch['type']=='WordBoundary':w.append([ch['text'],ch['offset']/1e7,(ch['offset']+ch['duration'])/1e7])
    json.dump(w,open('vo_full.json','w'),ensure_ascii=False);print(len(w),w[-1][2])
asyncio.run(m())
