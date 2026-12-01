# Couverture 9:16 : python3 cover.py img/00.jpg out.jpg "LIGNE1" "LIGNE2" "LIGNE3" "SOUS-TITRE"
import sys
from PIL import Image,ImageDraw,ImageFont,ImageEnhance
src,out,l1,l2,l3,sub=sys.argv[1:7];W,H=1080,1920
im=Image.open(src).convert('RGB');r=max(W/im.width,H/im.height);im=im.resize((int(im.width*r)+1,int(im.height*r)+1))
l=(im.width-W)//2;t=(im.height-H)//2;im=ImageEnhance.Brightness(im.crop((l,t,l+W,t+H))).enhance(0.45).convert('RGBA');d=ImageDraw.Draw(im)
F=lambda s:ImageFont.truetype('/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf',s)
def c(t,y,s,fill,st=6):d.text((W//2,y),t,font=F(s),fill=fill,anchor='mm',stroke_width=st,stroke_fill=(0,0,0))
c(l1,700,190,(255,255,255));c(l2,900,190,(34,211,238));c(l3,1100,190,(230,45,55));c(sub,1300,52,(255,255,255),4)
d.rounded_rectangle((250,1380,830,1450),radius=35,fill=(230,45,55));c('DÉCRYPTAGE EXPRESS',1415,36,(255,255,255),0)
im.convert('RGB').save(out,quality=92)
