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
    if i in brk or sum(len(words[j][0]) for j in cur)+len(cur)>=15:
        chunks.append(cur);cur=[]
if cur:chunks.append(cur)
def subtitle(d,T):
    for ci,c in enumerate(chunks):
        s=words[c[0]][1]-0.05
        e=words[c[-1]][2]+0.12
        if ci+1<len(chunks) and (c[-1] not in brk):e=max(e,words[chunks[ci+1][0]][1]-0.02)
        if s<=T<e:
            txt=' '.join(words[j][0] for j in c).upper()
            fs=122
            while d.textlength(txt,font=fo(fs))>960:fs-=6
            pop=1+0.12*ease(1-(T-s)/0.15)
            f=fo(int(fs*pop));cx,cy=W//2,1010
            # per-word color highlight
            parts=[(words[j][0].upper(),words[j][1]<=T) for j in c]
            tot=d.textlength(txt,font=f);x=cx-tot/2
            sp_=d.textlength(' ',font=f)
            for t,on in parts:
                d.text((x,cy),t,font=f,fill=CY if (on and words[c[[p[0] for p in parts].index(t)]][1]<=T<words[c[[p[0] for p in parts].index(t)]][2]+0.05) else WH,anchor='lm',stroke_width=9,stroke_fill=(0,0,0))
                x+=d.textlength(t,font=f)+sp_
            return
def cta(d,T):
    s=CFG.get('cta',VOE-2.0)
    if T<s:return
    lt=T-s;e=ease(lt/0.5);cx=W//2;y=1330
    pill(d,cx,y,720,160,RD);tx(d,"S'ABONNER",(cx-30,y),70,WH)
    bx=cx+300;d.ellipse((bx-46,y-46,bx+46,y+46),fill=WH)
    d.pieslice((bx-20,y-28,bx+20,y+12),180,360,fill=NAVY);d.polygon([(bx-20,y-8),(bx+20,y-8),(bx+27,y+14),(bx-27,y+14)],fill=NAVY);d.ellipse((bx-6,y+14,bx+6,y+26),fill=NAVY)
    k=ease((lt-1.5)/0.3)
    if 0<k<1:d.ellipse((cx-70-70*k,y-70*k,cx+70+70*k,y+70*k),outline=WH,width=5)
def header(d):
    tx(d,'DÉCRYPTAGE EXPRESS',(W//2,150),44,CY,2);d.line((W//2-250,185,W//2+250,185),fill=CY,width=3)
    tx(d,"Images : Wikimedia Commons (licences libres)",(W//2,1780),24,(200,210,230))
def frame(n):
    T=n/FPS
    im=Image.fromarray(photo(T));d=ImageDraw.Draw(im,'RGBA')
    header(d);widget(d,T);subtitle(d,T);cta(d,T)
    return np.asarray(im).tobytes()
if __name__=='__main__':
    # Make Free limite les fichiers à 5 Mio. Conserver le rendu HD pour l’API directe.
    limit = [] if os.getenv('YT_REFRESH_TOKEN') else ['-maxrate','1320k','-bufsize','1320k']
    p=sp.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','audio5.wav','-c:v','libx264','-preset','veryfast','-crf','21',*limit,'-pix_fmt','yuv420p','-c:a','aac','-b:a','96k' if limit else '192k','-movflags','+faststart','-shortest','out.mp4'],stdin=sp.PIPE)
    with Pool(2) as pool:
        for b in pool.imap(frame,range(NF),chunksize=6):p.stdin.write(b)
    p.stdin.close()
    if p.wait():
        raise RuntimeError('Encodage vidéo impossible')
    if limit and os.path.getsize('out.mp4') > 5242880:
        raise RuntimeError('Short trop volumineux pour Make')
    print('done',TOTAL,NS)
