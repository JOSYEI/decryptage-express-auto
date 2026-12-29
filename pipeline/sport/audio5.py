import json,os,numpy as np,subprocess as sp,wave
SR=44100;w=json.load(open('vo_full.json'));VOE=w[-1][2];TOT=VOE+2.6;N=int(TOT*SR);t=np.arange(N)/SR
rng=np.random.default_rng(11)
b=sp.check_output(['ffmpeg','-v','error','-i','vo_full.mp3','-f','f32le','-ac','1','-ar',str(SR),'-'])
v=np.frombuffer(b,dtype=np.float32).copy();v=v/np.abs(v).max()*0.9
voice=np.zeros(N,dtype=np.float32);s0=int(0.0*SR);voice[s0:s0+len(v)]=v[:N-s0]
# cinematic music: Dm - Bb - F - A(dom) slow pads w/ detune, sub drone, build
ch=[[146.8,174.6,220,293.7],[116.5,146.8,174.6,233.1],[87.3,130.8,174.6,220],[110,138.6,164.8,220]]
m=np.zeros(N);per=TOT/4
for k,c in enumerate(ch):
    env=np.clip(np.minimum((t-k*per)/2.5,((k+1)*per+2.5-t)/2.5),0,1)
    for fq in c:
        for dt in (0.997,1.0,1.003):
            m+=env*np.sin(2*np.pi*fq*dt*t+np.sin(2*np.pi*0.1*t))*0.018
        m+=env*np.sin(2*np.pi*fq*2*t)*0.006
sub=np.sin(2*np.pi*(36.7+ (t>per)*(-4.9)*0+0)*t)*0.07*(0.7+0.3*np.sin(2*np.pi*0.25*t))
m+=sub
# pulsing cinematic heartbeat
for bt in []:
    n=int(0.35*SR);s=int(bt*SR);tt=np.arange(n)/SR
    m[s:s+n]+=(np.sin(2*np.pi*52*tt)*np.exp(-tt*9)*0.10)[:max(0,min(n,N-s))]
# risers before big moments
def riser(t0,t1,amp):
    s=int(t0*SR);e=int(t1*SR);n=e-s;tt=np.linspace(0,1,n)
    x=rng.standard_normal(n);ph=2*np.pi*np.cumsum(200+1800*tt**2)/SR
    return s,(x*0.35+np.sin(ph))*tt**2*amp
for t0,t1 in []:
    s,r=riser(t0,t1,0.05);m[s:s+len(r)]+=r[:N-s]
def hit(t0,f,amp):
    s=int(t0*SR);n=int(1.8*SR);tt=np.arange(n)/SR
    h=(np.sin(2*np.pi*f*tt*np.exp(-tt*1.5))*np.exp(-tt*2.2)+0.3*rng.standard_normal(n)*np.exp(-tt*7))*amp
    m[s:s+n]+=h[:max(0,min(n,N-s))]
hit(0.0,60,0.2)
m*=np.minimum(1,np.minimum(t/1.2,(TOT-t)/2.0))
env=np.convolve(np.abs(voice),np.ones(2205)/2205,'same');duck=1-0.55*np.clip(env*7,0,1)
m=m*(1-0.35*np.clip(env*7,0,1))*2.6
# sfx: whoosh on each cut (different sweep each), widget pops, bell
sfx=np.zeros(N)
def whoosh(dur,f0,f1,amp):
    n=int(dur*SR);tt=np.linspace(0,1,n);x=rng.standard_normal(n)
    ph=2*np.pi*np.cumsum(np.linspace(f0,f1,n))/SR
    y=(x*0.5+np.sin(ph)*0.6)*np.sin(np.pi*tt)**2
    # crude lowpass moving average varying
    k=int(rng.integers(6,40));y=np.convolve(y,np.ones(k)/k,'same')*1.6
    return y*amp
# modèle Ramos : aucun bruitage aux changements d'image (boucle volontairement vide)
for k in []:
    tc=k*1.5;d=rng.uniform(0.35,0.6);f0=rng.uniform(250,900);f1=rng.uniform(1200,3200)
    if k%2:f0,f1=f1,f0
    x=whoosh(d,f0,f1,0.075);s=int((tc-d*0.6)*SR);
    if s<0:continue
    sfx[s:s+len(x)]+=x[:N-s]
def pop(t0,f):
    s=int(t0*SR);n=int(0.18*SR);tt=np.arange(n)/SR
    x=np.sin(2*np.pi*f*tt*(1+tt*3))*np.exp(-tt*22)*0.03;sfx[s:s+n]+=x[:max(0,min(n,N-s))]
for s,f in zip([0.35,3.7,6.1,9.3,13.8,16.2,18.4,20.2],[620,740,540,880,460,700,500,820]):
    pass
# cloche au moment où le cercle apparaît autour du bouton S'ABONNER (1,55 s après son arrivée)
cfg=json.load(open('cfg.json')) if os.path.exists('cfg.json') else {}
ct=(cfg.get('cta') if cfg.get('cta') is not None else VOE-2.0)+1.5+0.05
for dly,f in [(0,1568),(0.2,2093)]:
    s=int((ct+dly)*SR);n=int(1.4*SR);tt=np.arange(n)/SR
    sfx[s:s+n]+=((np.sin(2*np.pi*f*tt)+0.5*np.sin(2*np.pi*f*2.76*tt))*np.exp(-tt*4)*0.07)[:N-s]
mix=voice*1.0+m+sfx
mix=np.tanh(mix*1.1)*0.95
o=(mix*32767).astype(np.int16)
f=wave.open('audio5.wav','wb');f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes(o.tobytes());f.close();print('audio ok',TOT)
