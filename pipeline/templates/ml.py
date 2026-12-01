import json,subprocess,time,os,hashlib,glob,sys
UA="DecryptageExpress/1.0 (https://decryptageexpress.com)"
used={hashlib.md5(open(f,'rb').read()).hexdigest() for f in glob.glob('/home/claude/*/img/*.jpg')}
pages=[('en','Camp_Nou'),('en','Parc_des_Princes'),('en','Vila_Belmiro'),('en','Santos_FC'),('en','Barcelona'),('en','Paris'),('en','Santos,_São_Paulo'),('en','Riyadh'),('en','Kingdom_Centre'),('en','Al-Awwal_Park'),('en','Maracanã_Stadium'),('en','São_Paulo'),('en','Eiffel_Tower'),('en','Sagrada_Família'),('en','Rio_de_Janeiro'),('en','Paris_Saint-Germain_F.C.'),('en','FC_Barcelona'),('en','Brazil'),('en','Football'),('en','Estádio_do_Morumbi')]
n=len(glob.glob('img/*.jpg'));seen=set()
for lang,p in pages:
    if n>=19:break
    j=None
    for att in range(4):
        r=subprocess.run(["curl","-s","-m","25","-A",UA,f"https://{lang}.wikipedia.org/api/rest_v1/page/media-list/{p}"],capture_output=True,text=True).stdout
        try:j=json.loads(r);break
        except:time.sleep(8)
    if not j:print(p,'fail',flush=True);continue
    got=0
    for it in j.get('items',[]):
        if it.get('type')!='image':continue
        ss=it.get('srcset') or []
        if not ss:continue
        u=ss[-1]['src'];u='https:'+u if u.startswith('//') else u
        t=it.get('title','')
        if not t.lower().endswith(('.jpg','.jpeg')) or t in seen:continue
        seen.add(t);out=f"img/{n:02d}.jpg"
        subprocess.run(["curl","-s","-m","40","-A",UA,"-o",out,u])
        if os.path.exists(out) and os.path.getsize(out)>40000:
            from PIL import Image
            try:
                w,h=Image.open(out).size
            except:os.remove(out);continue
            hh=hashlib.md5(open(out,'rb').read()).hexdigest()
            if w<700 or h<700 or hh in used:os.remove(out);continue
            used.add(hh);open('credits.txt','a').write(t+' ('+p+')\n');n+=1;got+=1;print(p,t,w,h,flush=True)
        elif os.path.exists(out):os.remove(out)
        time.sleep(1)
        if got>=4:break
    time.sleep(2)
print('total',n)
