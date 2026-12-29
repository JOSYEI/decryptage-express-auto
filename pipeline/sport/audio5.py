import json,os,numpy as np,subprocess as sp,wave
SR=44100;w=json.load(open('vo_full.json'));VOE=w[-1][2];TOT=VOE+2.6;N=int(TOT*SR);t=np.arange(N)/SR
rng=np.random.default_rng(11)
b=sp.check_output(['ffmpeg','-v','error','-i','vo_full.mp3','-f','f32le','-ac','1','-ar',str(SR),'-'])
v=np.frombuffer(b,dtype=np.float32).copy();v=v/np.abs(v).max()*0.9
voice=np.zeros(N,dtype=np.float32);s0=int(0.0*SR);voice[s0:s0+len(v)]=v[:N-s0]
# Musique cinématique propre à chaque vidéo : tonalité, suite d'accords, tempo et instrument sont tirés du texte de la voix
# (même texte = même musique, autre sujet = autre musique).
import hashlib
g=np.random.default_rng(int(hashlib.sha256(' '.join(x[0] for x in w).encode()).hexdigest()[:12],16))
MIN,MAJ=(0,3,7,12),(0,4,7,12)
SUITES=[[(0,MIN),(-4,MAJ),(3,MAJ),(-5,MAJ)],[(0,MIN),(5,MIN),(-4,MAJ),(-5,MAJ)],[(0,MIN),(-2,MAJ),(-4,MAJ),(-2,MAJ)],
        [(0,MIN),(3,MAJ),(-2,MAJ),(5,MIN)],[(0,MAJ),(-5,MAJ),(-3,MIN),(5,MAJ)],[(0,MAJ),(-3,MIN),(5,MAJ),(7,MAJ)],
        [(0,MIN),(-5,MIN),(-4,MAJ),(-2,MAJ)],[(0,MIN),(8,MAJ),(3,MAJ),(10,MAJ)]]
STYLES=['nappes','pulsation','arpege','piano','marche']
base=146.83*2**(int(g.integers(-5,6))/12);suite=SUITES[int(g.integers(len(SUITES)))]
style=STYLES[int(g.integers(len(STYLES)))];bpm=int(g.integers(72,108));beat=60/bpm;bar=4*beat
m=np.zeros(N)
def note(t0,dur,fq,amp,att,decay,harm):
    s=int(t0*SR)
    if s>=N: return
    n=min(int(dur*SR),N-s);tt=np.arange(n)/SR
    env=np.minimum(1,tt/att)*np.minimum(1,(dur-tt)/min(dur/3,0.6))*np.exp(-tt*decay)
    m[s:s+n]+=sum(a_*np.sin(2*np.pi*fq*h*tt) for h,a_ in harm)*env*amp
def drum(t0,fq,amp,decay):
    s=int(t0*SR)
    if s>=N: return
    n=min(int(0.4*SR),N-s);tt=np.arange(n)/SR
    m[s:s+n]+=np.sin(2*np.pi*fq*tt)*np.exp(-tt*decay)*amp
DOUX=[(1,1),(2,0.3)];CLAIR=[(1,1),(2,0.5),(3,0.25),(4,0.1)]
for k in range(int(TOT/bar)+1):
    t0=k*bar;off,qual=suite[k%4];root=base*2**(off/12);notes=[root*2**(i/12) for i in qual]
    fond={'nappes':1.0,'pulsation':0.45,'arpege':0.5,'piano':0.35,'marche':0.55}[style]
    for fq in notes[:3]:
        for d_ in (0.997,1.003): note(t0,bar+0.8,fq*d_,0.016*fond,0.7,0.05,DOUX)
    note(t0,bar,root/2,0.06,0.15,0.15,DOUX)  # basse
    if style=='nappes':
        note(t0+2*beat,2*beat,notes[3]*2,0.012,0.8,0.2,DOUX)
    elif style=='pulsation':
        for i in range(8): note(t0+i*beat/2,beat/2,root,0.055 if i%2==0 else 0.035,0.01,6,CLAIR)
    elif style=='arpege':
        motif=[0,1,2,3,2,1,2,3]
        for i in range(8): note(t0+i*beat/2,beat,notes[motif[i]]*2,0.038,0.005,5,CLAIR)
    elif style=='piano':
        for i in (0,1.5,2,3): 
            for fq in notes[:3]: note(t0+i*beat,beat*1.6,fq*2,0.02,0.008,3,CLAIR)
    else:
        for i in range(4):
            drum(t0+i*beat,55,0.12,10)
            if i%2: drum(t0+i*beat+beat/2,110,0.05,18)
        for fq in notes[:3]:
            for i in (0,2): note(t0+i*beat,beat,fq,0.022,0.04,2,CLAIR)
m*=np.minimum(1,np.minimum(t/1.2,(TOT-t)/2.0)).clip(0)
m*=0.055/max(1e-6,float(np.sqrt(np.mean(m**2))))  # même volume de fond quel que soit le style
print('musique',style,f'{base:.0f}Hz',bpm,'bpm, suite',SUITES.index(suite))
env=np.convolve(np.abs(voice),np.ones(2205)/2205,'same');duck=1-0.55*np.clip(env*7,0,1)
m=m*(1-0.35*np.clip(env*7,0,1))*1.6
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
