import json,math,glob,sys,subprocess as sp,numpy as np
from PIL import Image,ImageDraw,ImageFont
from multiprocessing import Pool
W,H,FPS=1080,1920,24
SC=1.5
words=json.load(open('vo_full.json'))
VOE=words[-1][2];TOTAL=VOE+1.4
NF=int(TOTAL*FPS)
import os
CFG=json.load(open('cfg.json'))
FB=os.environ.get('FONT') or '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf'
def fo(s):return ImageFont.truetype(FB,s)
CY=(34,211,238);WH=(255,255,255);NAVY=(8,16,38);RD=(230,45,55);OR=(255,170,60)
order=sorted(glob.glob('imgs/*.jpg'))
NS=int(math.ceil(TOTAL/SC))
order=order[:NS]
_c={}
def img(k):
    if k not in _c:
        im=Image.open(order[k]).convert('RGB');r=max(2200/im.height,1250/im.width)
        r=min(r,1.0) if im.height>2200 else r
        _c[k]=im.resize((int(im.width*r),int(im.height*r)),Image.BILINEAR)
    return _c[k]
def ease(x):x=max(0,min(1,x));return 1-(1-x)**3
yy=np.linspace(0,1,H)[:,None]
vig=(1-0.55*np.abs(np.linspace(-1,1,W))[None,:]**2*0.6-0.35*(np.abs(yy*2-1)**2))
vig=np.clip(vig,0.35,1)[:,:,None].astype(np.float32)
def photo(T):
    k=min(int(T/SC),NS-1);lt=T-k*SC;a=lt/SC
    im=img(k)
    zin=k%2==0
    z=1.0+0.16*(a if zin else 1-a)+0.06*ease(1-lt/0.12)  # punch on cut
    ch=min(im.height,im.width*H/W)/z;cw=ch*W/H
    dirs=[(0.2,0.8),(0.8,0.2),(0.5,0.5),(0.3,0.3),(0.7,0.7)]
    fx,fy=dirs[k%5]
    fx=fx+(0.5-fx)*0.4*a
    px=(im.width-cw)*fx;py=(im.height-ch)*fy
    c=im.crop((int(px),int(py),int(px+cw),int(py+ch))).resize((W,H),Image.BILINEAR)
    arr=np.asarray(c).astype(np.float32)*0.72*vig
    fl=ease(1-lt/0.1)*0.35  # flash on cut
    arr=arr+fl*255
    return np.clip(arr,0,255).astype(np.uint8)
def pill(d,cx,cy,w,h,fill,outline=None,r=None,wd=4):
    d.rounded_rectangle((cx-w//2,cy-h//2,cx+w//2,cy+h//2),radius=r or h//2,fill=fill,outline=outline,width=wd if outline else 0)
def tx(d,t,xy,s,fill,stroke=0):d.text(xy,t,font=fo(s),fill=fill,anchor='mm',stroke_width=stroke,stroke_fill=(0,0,0))
# widgets: (start,end,kind,args)
COL=[(230,45,55),(34,211,238),(255,170,60)]
WID=[(a,b,'chip',(t,COL[i%3])) for i,(a,b,t) in enumerate(CFG['chips'])]
def widget(d,T):
    for s,e,kind,a in WID:
        if s<=T<e+0.25:
            lt=T-s;inn=ease(lt/0.35);out=ease((e+0.25-T)/0.25) if T>e else 1
            p=min(inn,out);off=int((1-p)*-120);cx=W//2;cy=520+off
            if kind=='score':
                pill(d,cx,cy+60,900,330,(10,24,60,235),CY,r=50)
                tx(d,a[1]+' - '+a[2],(cx,cy+30),170,WH,3);tx(d,a[0]+'  ·  '+a[3],(cx,cy+135),40,CY);tx(d,a[4],(cx,cy+190),30,(170,190,230))
            elif kind=='count':
                v=int(a[0]*ease(lt/1.3)+0.5);t=f"{v:,}".replace(',',' ')+'+'
                pill(d,cx,cy+60,860,330,(10,24,60,235),CY,r=50)
                tx(d,t,(cx,cy+20),170,WH,3);tx(d,a[1],(cx,cy+130),44,CY);tx(d,a[2],(cx,cy+185),30,(170,190,230))
                bw=int(700*ease(lt/1.3));d.rounded_rectangle((cx-350,cy+215,cx-350+bw,cy+225),radius=5,fill=CY)
            else:
                fs_=58
                while d.textlength(a[0],font=fo(fs_))>780:fs_-=4
                f=fo(fs_);w=int(d.textlength(a[0],font=f))+90
                pill(d,cx,cy+60,w,120,(10,24,60,235),a[1],r=60)
                d.ellipse((cx-w//2+28,cy+48,cx-w//2+52,cy+72),fill=a[1])
                tx(d,a[0],(cx+14,cy+60),fs_,WH)
# subtitle chunks
brk=set(CFG['brk'])
chunks=[];cur=[]
for i,w in enumerate(words):
    cur.append(i)
    if len(cur)>=3 or i in brk or sum(len(words[j][0]) for j in cur)+len(cur)>=15:
        chunks.append(cur);cur=[]
if cur:chunks.append(cur)
EMO_FONT=os.getenv("EMOJI_FONT") or next(iter(glob.glob('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf')),None)
_emc={}
def emoji_img(ch,size):
    """Emoji couleur Noto (bitmap 109 px) mis à l'échelle ; None si la police est absente."""
    if not EMO_FONT:return None
    k=(ch,size)
    if k not in _emc:
        try:
            f=ImageFont.truetype(EMO_FONT,109);im=Image.new('RGBA',(136,128),(0,0,0,0))
            ImageDraw.Draw(im).text((0,0),ch,font=f,embedded_color=True)
            _emc[k]=im.resize((size,int(size*128/136)),Image.LANCZOS)
        except Exception:_emc[k]=None
    return _emc[k]
KW=[(('scandale','polémique','blague','colère','honte','injust'),'🔥'),(('meilleur','titre','trophée','élu','sacré','victoire','gagn'),'🏆'),
    (('france','bleus','français'),'🇫🇷'),(('rugby','xv','mêlée','essai'),'🏉'),(('blessure','absent','fracture','opération'),'🚑'),
    (('selon','affirme','dénonce','déclare'),'🎤'),(('?',),'🤔')]
ROT=['🏉','🔥','💥','⚡','🎯','😱','👀']
def emo_for(ci,txt):
    t=txt.lower()
    for ks,e in KW:
        if any(k in t for k in ks):return e
    return ROT[ci%len(ROT)]
def subtitle(d,T,im=None):
    for ci,c in enumerate(chunks):
        s=words[c[0]][1]-0.05
        e=words[c[-1]][2]+0.12
        if ci+1<len(chunks) and (c[-1] not in brk):e=max(e,words[chunks[ci+1][0]][1]-0.02)
        if s<=T<e:
            txt=' '.join(words[j][0] for j in c).upper()
            fs=122
            while d.textlength(txt,font=fo(fs))>940:fs-=6
            base=fo(fs);cx,cy=W//2,H//2   # centré exactement au milieu de l'écran
            lt=T-s;pop=1+0.22*ease(1-lt/0.2)  # rebond d'entrée
            sp_=d.textlength(' ',font=base)*1.15
            items=[]
            for j in c:
                wd=words[j][0].upper();act=words[j][1]<=T<words[j][2]+0.05
                f=fo(int(fs*(1.14 if act else 1)*(pop if lt<0.2 else 1))) if (act or lt<0.2) else base
                items.append((j,wd,act,f,d.textlength(wd,font=f)))
            tot=sum(i[4] for i in items)+sp_*(len(items)-1)
            while tot>1010 and fs>60:  # jamais coupé sur les bords
                fs-=6;base=fo(fs);sp_=d.textlength(' ',font=base)*1.15
                items=[(j,wd,act,fo(int(fs*(1.14 if act else 1))),d.textlength(wd,font=fo(int(fs*(1.14 if act else 1))))) for j,wd,act,_,_ in items]
                tot=sum(i[4] for i in items)+sp_*(len(items)-1)
            x=cx-tot/2
            for j,wd,act,f,wl in items:
                past=words[j][1]<=T
                col=CY if act else (WH if past else (190,200,220))
                mx=x+wl/2
                d.text((mx,cy+9),wd,font=f,fill=(0,0,0,170),anchor='mm',stroke_width=11,stroke_fill=(0,0,0,170))
                d.text((mx,cy),wd,font=f,fill=col,anchor='mm',stroke_width=9,stroke_fill=(0,0,0))
                x+=wl+sp_
            if ci%2==0 and im is not None:  # un emoji tous les deux sous-titres
                em=emoji_img(emo_for(ci,txt),int(170*(1+0.25*ease(1-lt/0.25))))
                if em:im.alpha_composite(em,(cx-em.width//2,cy-fs-em.height//2-70))
            return
def cta(d,T,im=None):
    s=CFG.get('cta',VOE-2.0);click=CFG.get('click',s+1.2)
    if T<s:return
    lt=T-s;e=ease(lt/0.35);cx=W//2;y=1480
    off=int((1-e)*260)  # le bouton monte du bas de l'écran
    pill(d,cx,y+off,720,160,RD);tx(d,"S'ABONNER",(cx-30,y+off),70,WH)
    bx=cx+300;d.ellipse((bx-46,y+off-46,bx+46,y+off+46),fill=WH)
    d.pieslice((bx-20,y+off-28,bx+20,y+off+12),180,360,fill=NAVY);d.polygon([(bx-20,y+off-8),(bx+20,y+off-8),(bx+27,y+off+14),(bx-27,y+off+14)],fill=NAVY);d.ellipse((bx-6,y+off+14,bx+6,y+off+26),fill=NAVY)
    # le doigt 👆 arrive vers le bouton, appuie au moment du « abonne-toi », puis reste
    ta=click-0.9
    if T>=ta and im is not None:
        k=ease((T-ta)/0.8);tap=1-0.22*ease(1-abs(T-click)/0.12) if abs(T-click)<0.12 else 1
        hx=int(cx+420-(420-120)*k);hy=int(y+330-(330-60)*k)
        sz=int(190*tap);em=emoji_img('👆',sz)
        if em:im.alpha_composite(em,(hx-em.width//2,hy))
        else:d.ellipse((hx-45,hy,hx+45,hy+90),fill=WH,outline=NAVY,width=6)
    if T>=click:
        r=ease((T-click)/0.45)
        if r<1:d.ellipse((cx-70-110*r,y-70*r-55*r,cx+70+110*r,y+70*r+55*r),outline=WH,width=int(7*(1-r))+1)
def header(d):
    tx(d,'DÉCRYPTAGE EXPRESS',(W//2,150),44,CY,2);d.line((W//2-250,185,W//2+250,185),fill=CY,width=3)
    tx(d,"Images d’illustration • Wikimedia Commons",(W//2,1780),24,(200,210,230))
def frame(n):
    T=n/FPS
    im=Image.fromarray(photo(T)).convert('RGBA');d=ImageDraw.Draw(im,'RGBA')
    header(d);widget(d,T);subtitle(d,T,im);cta(d,T,im)
    return np.asarray(im.convert('RGB')).tobytes()
if __name__=='__main__':
    p=sp.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','audio5.wav','-c:v','libx264','-preset','veryfast','-crf','21','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-shortest','out.mp4'],stdin=sp.PIPE)
    with Pool(2) as pool:
        for b in pool.imap(frame,range(NF),chunksize=6):p.stdin.write(b)
    p.stdin.close();
    if p.wait():raise RuntimeError("Échec du rendu ffmpeg")
    print('done',TOTAL,NS)
