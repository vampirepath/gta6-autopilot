"""Original background music + effects, different for every video (key, speed, chords and pattern come from the seed)."""
import numpy as np, wave
from scipy.signal import butter, sosfilt
S=48000
def make(path,T,starts,scenes,seed):
    r=np.random.default_rng(seed);n=int(T*S);x=np.zeros(n);t=np.arange(n)/S
    def add(a,at,g=1):
        i=int(at*S)
        if i<0 or i>=n: return
        j=min(n,i+len(a));x[i:j]+=a[:j-i]*g
    bp=lambda d,lo,hi:sosfilt(butter(2,[lo,hi],'band',fs=S,output='sos'),r.normal(0,1,int(d*S)))
    q=lambda d:np.arange(int(d*S))/S
    hit=lambda f=48,d=1.:np.sin(2*np.pi*(f*q(d)+1-np.exp(-q(d)*18)))*np.exp(-q(d)*4.5)
    whoosh=lambda:bp(.4,500,3500)*np.sin(np.pi*np.linspace(0,1,int(.4*S)))**2
    wave_=r.integers(3)
    def note(f,d,k=6):
        u=q(d);p=2*np.pi*f*u
        s=[np.sin(p)+.4*np.sin(2*p),np.sin(p)+.33*np.sin(3*p)+.15*np.sin(5*p),np.sin(p+1.5*np.sin(2*p)*np.exp(-u*5))][wave_]
        return s*np.exp(-u*k)*np.minimum(u/.005,1)
    root=float(110*2**(r.integers(0,9)/12));beat=60/r.integers(92,124)
    prog=[[0,3,7],[8,12,15],[3,7,10],[10,14,17]],[[0,4,7],[7,11,14],[9,12,16],[5,9,12]],[[0,3,7],[5,8,12],[10,14,17],[3,7,10]],[[0,4,7],[5,9,12],[9,12,16],[7,11,14]]
    prog=prog[r.integers(4)];arp=r.permutation(4);kick=r.integers(2)
    for i,b in enumerate(np.arange(0,T-.2,beat*4)):
        c=[root*2**(k/12) for k in prog[i%4]];u=q(beat*4);e=np.minimum(u/.1,1)*np.minimum((beat*4-u)/.3,1)
        add(sum(np.sin(2*np.pi*f*u)+.2*np.sin(4*np.pi*f*u) for f in c)*e,b,.045)
        for k in range(8):
            add(note((c+[c[0]*2])[arp[k%4]]*2,.5),b+k*beat/2,.05)
            add(bp(.05,6000,12000)*np.exp(-q(.05)*80),b+(k+.5)*beat/2,.05)
        for k in ([0,2] if kick else [0,1,2,3]): add(hit(55,.35),b+k*beat,.3)
        for k in (1,3): add(bp(.14,900,5000)*np.exp(-q(.14)*30),b+k*beat,.11)
    for s,k,d in zip(starts,scenes,np.diff(list(starts)+[T])):
        if s: add(whoosh(),s-.18,.2)
        if k in('hook','wall','scan','big','price'): add(hit(),s+(.3 if k=='price' else 0),.55)
        if k=='lic':
            for i in range(9): add(bp(.15,200,2400)*np.exp(-q(.15)*34),s+d*.42+i*.1,.4)
        if k=='shut': add(bp(.9,300,2500),s+d*.45,.13);add(hit(44),s+d*.45+.85,.6)
        if k=='cal':
            for i in range(6): add(note(980,.08,20),s+d*.45+i*d*.075,.16)
        if k=='quiz':
            for i in range(int(d*.55/.5)): add(note(1200,.06,30),s+d*.45+i*.5,.13)
        if k=='ans': add(note(1046.5,.5),s+.05,.2);add(note(1568,.7),s+.17,.2);add(hit(),s,.4)
        if k in('note','spot'): add(hit(),s+.4,.4)
        if k in('price','cta'): add(note(1318,.6),s+.35,.16);add(note(1568,.6),s+.5,.16)
    x*=np.clip((T-t)/.6,0,1);x=np.tanh(x*1.4);x*=.85/np.abs(x).max()
    w=wave.open(str(path),'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(S);w.writeframes((x*32767).astype('<i2').tobytes());w.close()
