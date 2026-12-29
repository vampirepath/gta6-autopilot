"""Medical store website promo Shorts: one video per run.

pick a script -> Viraj voice (ElevenLabs) -> film -> Telegram (Post / Skip, posts by itself after 10 min) -> YouTube (Medical Store Guru)
Learns: view counts of posted videos decide which kind of script comes next, Claude adds new scripts every day (see GUIDE.md); Gemini only steps in when almost none are left.
MED_MODE: post (normal) | test (Telegram only, nothing goes to YouTube) | local (no voice, for checking the picture)
"""
import base64, json, math, os, random, re, subprocess, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np, requests
from medstore.slots import open_slots
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;STATE=HERE/'state';STATE.mkdir(exist_ok=True)
IST=timezone(timedelta(hours=5,minutes=30));MODE=os.getenv('MED_MODE','post')
env=lambda k,d='':(os.getenv(k) or d).strip()
SITES=['dukaan','parcha','strip','pramaan','board','chehra','capsule','dabba','sidebar','akhbaar','raat']
VOICE='P1bg08DkjqiVEzOn76yG'   # ElevenLabs "Viraj - Rich and Soft"
WAIT_MIN=10
def load(p,d): return json.loads(p.read_text()) if p.exists() else d
def save(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=1))

# ---------- telegram ----------
def tg(m,**kw):
    try: return requests.post(f"https://api.telegram.org/bot{env('TELEGRAM_BOT_TOKEN')}/{m}",timeout=180,**kw).json()
    except Exception as e: print('telegram',m,type(e).__name__);return {}
def say(t): tg('sendMessage',data={'chat_id':env('TELEGRAM_CHAT_ID'),'text':t,'disable_web_page_preview':'true'})
def review(video,cap,key,on_timeout='post'):
    """'post', 'skip', or 'unsent' when Telegram never showed him the video."""
    chat=env('TELEGRAM_CHAT_ID');u=tg('getUpdates',data={'offset':-1,'timeout':0}).get('result',[]);off=u[-1]['update_id']+1 if u else 0
    d={'chat_id':chat,'caption':cap[:1000],'supports_streaming':'true'}
    if MODE=='post': d['reply_markup']=json.dumps({'inline_keyboard':[[{'text':'✅ Theek hai, schedule karo','callback_data':'mp:'+key},{'text':'🗑 Mat daalo','callback_data':'ms:'+key}]]})
    for i in range(3):          # one lost connection must not cost a post time (it did on 29 Dec 2026)
        with open(video,'rb') as f: r=tg('sendVideo',data=d,files={'video':f})
        if r: break             # any answer from Telegram, also a refusal, ends the tries
        time.sleep(15)
    if not r.get('ok'): print('sendVideo failed',str(r)[:200]);return 'unsent'
    if MODE!='post': return 'skip'
    end=time.time()+WAIT_MIN*60
    while time.time()<end:
        for u in tg('getUpdates',data={'offset':off,'timeout':40,'allowed_updates':'["callback_query"]'}).get('result',[]):
            off=u['update_id']+1;c=u.get('callback_query')
            if c and str(c['message']['chat']['id'])==chat and c.get('data','')[3:]==key:
                ok=c['data'][:2]=='mp';tg('answerCallbackQuery',data={'callback_query_id':c['id'],'text':'Post ho raha hai' if ok else 'Nahi daala'});return 'post' if ok else 'skip'
        time.sleep(1)
    return on_timeout

# ---------- youtube ----------
def yt(tok):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    return build('youtube','v3',cache_discovery=False,credentials=Credentials(None,refresh_token=env(tok),token_uri='https://oauth2.googleapis.com/token',client_id=env('YT_CLIENT_ID'),client_secret=env('YT_CLIENT_SECRET')))
def upload(video,title,desc,tags,slot=None):
    from googleapiclient.http import MediaFileUpload
    s={'privacyStatus':'public','selfDeclaredMadeForKids':False,'containsSyntheticMedia':True}
    if slot:
        w=datetime.fromisoformat(slot).replace(tzinfo=IST)
        if w-datetime.now(IST)>timedelta(minutes=3): s|={'privacyStatus':'private','publishAt':w.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
    q=yt('YT_REFRESH_TOKEN').videos().insert(part='snippet,status',media_body=MediaFileUpload(str(video),chunksize=-1,resumable=True),body={
        'snippet':{'title':title[:100],'description':desc,'tags':tags,'categoryId':'22','defaultLanguage':'hi','defaultAudioLanguage':'hi'},
        'status':s})
    r=None
    while r is None: _,r=q.next_chunk()
    return r['id'],r['snippet'].get('channelTitle',''),r['status']['privacyStatus'],r['snippet'].get('channelId','')
def refresh_views(st):
    """View counts from the channel's public feed (newest 15 videos), so no extra YouTube permission is needed."""
    if not st.get('channel'): return 'no channel yet'
    try:
        r=requests.get('https://www.youtube.com/feeds/videos.xml',params={'channel_id':st['channel']},timeout=30);r.raise_for_status()
        V={m[1]:int(m[2]) for e in r.text.split('<entry>')[1:] if (m:=re.search(r'<yt:videoId>([\w-]+)</yt:videoId>.*?<media:statistics views="(\d+)"',e,re.S))}
        for p in st['posted']:
            if p.get('yt') in V: p['views']=V[p['yt']]
        for p in st['posted'][-20:]:          # the feed can stay empty on a new channel: then read the video's own page
            if p.get('yt') and p['yt'] not in V and p['t']<time.time():
                m=re.search(r'"viewCount":"(\d+)"',requests.get('https://www.youtube.com/watch',params={'v':p['yt']},headers={'User-Agent':'Mozilla/5.0','Accept-Language':'en'},timeout=30).text)
                if m: V[p['yt']]=p['views']=int(m[1])
        return f'{len(V)} videos read'
    except Exception as e: print('views failed:',type(e).__name__,str(e)[:120]);return 'failed'

def report(st):
    """What the public really sees, without logging in: for each video public or not, and its views. Printed in the job's log (check mode, second line 'views')."""
    H={'User-Agent':'Mozilla/5.0','Accept-Language':'en'};c=st.get('channel','')
    try:
        r=requests.get('https://www.youtube.com/feeds/videos.xml',params={'channel_id':c},timeout=30);print('feed',r.status_code,len(r.text),re.findall(r'<yt:videoId>([\w-]+)</yt:videoId>',r.text))
    except Exception as e: print('feed failed',type(e).__name__)
    ids=dict.fromkeys([p['yt'] for p in st['posted'] if p.get('yt')]+(HERE/'state'/'watch.txt').read_text().split() if (HERE/'state'/'watch.txt').exists() else [p['yt'] for p in st['posted'] if p.get('yt')])
    print('views:',refresh_views(st))
    for v in list(ids)[-30:]:
        try:
            o=requests.get('https://www.youtube.com/oembed',params={'url':'https://www.youtube.com/watch?v='+v,'format':'json'},headers=H,timeout=30)
            h=requests.get('https://www.youtube.com/watch',params={'v':v},headers=H,timeout=30).text
            f=lambda x:(re.search(x,h) or [0,'?'])[1]
            print('video',v,'PUBLIC' if o.status_code==200 else f'not public ({o.status_code})','views',f(r'"viewCount":"(\d+)"'),'published',f(r'"publishDate":"([^"]+)"'),o.json().get('title','')[:60] if o.status_code==200 else '')
        except Exception as e: print('video',v,type(e).__name__)

# ---------- scripts ----------
def rate(posted):
    """average log views per kind, only from videos at least a day old"""
    k={}
    for p in posted:
        if 'views' in p and time.time()-p['t']>86400: k.setdefault(p['kind'],[]).append(math.log1p(p['views']))
    return {a:sum(b)/len(b) for a,b in k.items()}
def pick(bank,st,seed):
    used={p['id'] for p in st['posted']}|set(st.get('skipped',[]));left=[s for s in bank['scripts'] if s['id'] not in used]
    if not left: return None,0
    recent=[p['kind'] for p in st['posted'][-2:]];pool=[s for s in left if s['kind'] not in recent] or left
    pool=[s for s in pool if s.get('new')] or pool      # freshly written ones first
    r=rate(st['posted']);mid=sum(r.values())/len(r) if r else 0;rng=random.Random(seed)
    w=[math.exp(.8*(r.get(s['kind'],mid)-mid)) for s in pool]
    if not r: return pool[0],len(left)-1        # nothing learnt yet: go in the written order
    return rng.choices(pool,w)[0],len(left)-1
BAD=re.compile(r'लाइसेंस\s*(रद्द|निरस्त|कैंसल|सस्पेंड|जाएगा|छिन)|रद्द|निरस्त|कैंसल|सस्पेंड|जेल|जुर्मान|सील|छाप|पुलिस|सरकार|गारंटी|फ़्री|मुफ़्त|पक्का|अधिकृत|FSDA|एफ\s*एस|सबका|सभी मेडिकल|लखनऊ|अमरोहा|रामपुर|मौत|इलाज|नंबर वन|नंबर 1|लाख|करोड़|प्रतिशत|एंटीबायोटिक|लाहेंस|लाहसेंस|%')
def bad_script(s,facts):
    """Returns why a machine-written script is not allowed, or ''. News may only come from the checked facts."""
    try:
        if s['kind'] not in('faq','story','howto','demo','myth','check') or not 10<len(s['title'])<95: return 'kind/title'
        if not 3<=len(s['beats'])<=5: return 'beats'
        if not 130<=sum(len(b['say']) for b in s['beats'] if 'say' in b)<=330: return 'length'
        out=[]
        for i,b in enumerate(s['beats']):
            if 'fact' in b:
                if b['fact'] not in facts: return 'fact'
                out.append(facts[b['fact']]);continue
            c,p,t=b['scene'],b['p'],b['say']
            if (i==0)!=(c=='hook'): return 'hook first'
            allowed={'hook':{'h','art','tag'},'rows':{'h','i','num'},'cmp':{'h','l','r'},'chat':{'h','m'},'big':{'h'},'demo':{'h','v'},'spot':{'h','art'},'qr':{'h'}}
            if c not in allowed or set(p)-allowed[c]: return 'scene '+c
            txt=json.dumps(p,ensure_ascii=False)+t
            if BAD.search(txt) or re.search(r'<|http|\d{3,}|₹',txt): return 'words'
            if len(p['h'])>42 or p['h'].count('*')%2 or re.search('[A-Za-z]{4,}',t): return 'heading'
            if 'art' in p and p['art'] not in('counter','team','consult','night','day','doctor'): return 'art'
            if c=='hook' and 'art' not in p: return 'art'
            if c=='rows' and not(2<=len(p['i'])<=5 and all(len(x)==2 and x[0] in('lic','ph','med','qr','ok','x','rs','cal','') and 0<len(x[1])<=27 for x in p['i'])): return 'rows'
            if c=='cmp' and not all(len(p[k])==4 and all(len(x)<=19 for x in p[k]) for k in 'lr'): return 'cmp'
            if c=='chat' and not(2<=len(p['m'])<=4 and all(x[0] in(0,1) and len(x[1])<=44 for x in p['m'])): return 'chat'
            if c=='demo' and not(p['v'] and set(p['v'])<={'home','lic','ph','stock','find','visit'}): return 'demo'
            out.append([t,c,p])
        s['beats']=out;return '' if not BAD.search(s['title']) and not re.search(r'\d{3,}|<',s['title']) else 'title'
    except Exception as e: return 'format '+type(e).__name__
IDEAS=['customer compares MRP of two shops on the phone before leaving home','new pharmacist joined: what to change on the website the same day','shop name on the board and on the website must match','old customer moved to another area, still finds the shop number on the website','what an elderly customer can read: big text and Hindi button','one Excel sheet of medicines becomes the stock list','medicine is low in stock: the website shows it as low','why a paper stock list on the wall gets old quickly','a customer wants to know if a medicine needs a prescription: the Rx mark','the shop is closed today: timing and phone number on the website','a photo of the owner on the website builds trust','what happens in the first 30 seconds after someone scans the QR','a relative buys medicine for a patient from another city','why the website should open fast on a cheap phone','three things to keep ready before you call us','shop has two counters: put a QR on both','evening rush: ten customers ask for stock at once','how to tell customers that your shop has a website','the QR poster is torn or faded: print it again','a customer searches by salt name and not by brand name']
def learn(bank,st):
    """Emergency only (fewer than 4 scripts left): Gemini writes a few. These are never posted without his tap."""
    if MODE!='check' and pick(bank,st,0)[1]>=3: return ''
    day=datetime.now(IST).strftime('%F')
    done=[p for p in st['posted'] if 'views' in p and time.time()-p['t']>86400]
    if st.get('learnt')==day or len(done)<4: return ''
    done.sort(key=lambda p:-p['views'])
    left=[i for i in IDEAS if i not in bank.setdefault('ideas_used',[])] or IDEAS;ideas=random.Random(day).sample(left,min(4,len(left)))
    show=lambda L:'\n'.join(f"- {p['views']} views | {p['kind']} | {p['title']} | hook: {p['hook']}" for p in L)
    ex=json.dumps([{'kind':s['kind'],'title':s['title'],'beats':[{'say':b[0],'scene':b[1],'p':{k:v for k,v in b[2].items() if v is not None and k!='fs'}} for b in s['beats']]} for s in bank['scripts'] if s['id'] in('d1','s1','c1','m1')],ensure_ascii=False)
    prompt=f"""You write 25-second Hindi YouTube Shorts for owners of medical stores in Uttar Pradesh. They sell a website for the store (licence page, pharmacist page, weekly stock search, Hindi/English, QR poster).
BEST videos so far:\n{show(done[:5])}\nWEAKEST:\n{show(done[-5:])}
Write 4 NEW scripts, one for each of these ideas, with your own new title and words:\n{chr(10).join('- '+i for i in ideas)}\nLearn from the best hooks (what they promise, how short they are) and avoid what the weakest do. The examples below only show the format: never reuse their titles, hooks or sentences.
Rules: spoken text ("say") only in Devanagari, simple everyday Hindi, 150-300 characters in total. No price, no phone number, no ending: these are added later. No news, no claims about licences, punishment, government or numbers of stores: if you want news use a beat {{"fact":"rampur"}} or "amroha","lko","notice","h149" (one at most). Promise nothing the website does not do. Headings max 40 characters, one *highlight*.
Same JSON format and the same scenes as these examples, icons only lic ph med qr ok x rs cal: {ex}
Reply with a JSON list of 4 scripts."""
    try:
        sys.path.insert(0,str(ROOT));from autopilot.llm import ask
        new=json.loads(re.sub(r'^```\w*|```$','',ask(prompt,json_out=True,max_tokens=12000,retries=6).strip()))
        ok=0;titles={s['title'] for s in bank['scripts']};hooks={s['beats'][0][0] for s in bank['scripts']}
        for s in new if isinstance(new,list) else new.get('scripts',[]):
            if not isinstance(s,dict): continue
            s['beats']=[b if isinstance(b,dict) else dict(zip(('say','scene','p'),b)) for b in s.get('beats') or [{}]]
            for b in s['beats']:
                if b.get('scene')!='cmp' and isinstance(b.get('p'),dict): b['p']={k:v for k,v in b['p'].items() if v is not None and k!='fs'}
            why='duplicate' if s.get('title') in titles or str((s.get('beats') or [{}])[0].get('say')) in hooks else bad_script(s,bank['facts'])
            print('new script:',why or 'accepted',str(s.get('title'))[:70],'' if not why else json.dumps(s['beats'],ensure_ascii=False)[:500])
            if not why: bank['scripts'].append({'id':f"g{day.replace('-','')}{ok}",'kind':s['kind'],'title':s['title'],'beats':s['beats']});ok+=1
        if ok: st['learnt']=day;bank['ideas_used']+=ideas
        return f'{ok} naye script likhe' if ok else ''
    except Exception as e: print('learn failed',type(e).__name__,str(e)[:200]);return ''

# ---------- voice ----------
KOKORO='hm_omega'               # free backup voice (Hindi, male); the other one is hm_psi
KFILES='https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
USED={'voice':'Viraj'}
def kokoro(text,work,hindi=None):
    """Free voice for when ElevenLabs can't make one (credits finished, plan, outage). Spoken sentence by sentence, so timing stays right."""
    from kokoro_onnx import Kokoro
    d=Path.home()/'.cache'/'kokoro';d.mkdir(parents=True,exist_ok=True)
    for f in ('kokoro-v1.0.int8.onnx','voices-v1.0.bin'):
        if not (d/f).exists(): subprocess.run(['curl','-sSfL','--retry','4','-o',str(d/(f+'.part')),KFILES+f],check=True);(d/(f+'.part')).rename(d/f)
    K=Kokoro(str(d/'kokoro-v1.0.int8.onnx'),str(d/'voices-v1.0.bin'));W=[];parts=[];t=0.0;sr=24000
    if hindi:                 # Hinglish script: Kokoro reads the Hindi spelling, the screen keeps the Roman words
        o=0
        for shown,read in hindi:
            a,sr=K.create(read,voice=KOKORO,speed=1.10,lang='hi',clause_pause=.03);loud=np.where(np.abs(a)>.012)[0];a=a[max(0,loud[0]-240):loud[-1]+480];dur=len(a)/sr
            ws=[(x[0],o+x.start()) for x in re.finditer(r'\S+',shown)];w=[len(x)+1.5+(3 if x[-1] in ',.?!' else 0) for x,_ in ws];c=0;u=dur/sum(w)
            for (x,p),q in zip(ws,w): W.append([x,t+c*u,t+(c+q-1)*u,p]);c+=q
            parts+=[a,np.zeros(int(.05*sr),a.dtype)];t+=dur+.05;o+=len(shown)+1
        text=''
    for m in re.finditer(r'[^।?!]+[।?!]*',text):
        if not m[0].strip(): continue
        a,sr=K.create(m[0].strip(),voice=KOKORO,speed=1.10,lang='hi',clause_pause=.03);loud=np.where(np.abs(a)>.012)[0];a=a[max(0,loud[0]-240):loud[-1]+480];dur=len(a)/sr
        ws=[(x[0],m.start()+x.start()) for x in re.finditer(r'\S+',m[0])];w=[len(x)+1.5+(3 if x[-1]==',' else 0) for x,_ in ws];c=0;u=dur/sum(w)
        for (x,p),q in zip(ws,w): W.append([x,t+c*u,t+(c+q-1)*u,p]);c+=q
        parts+=[a,np.zeros(int(.05*sr),a.dtype)];t+=dur+.05
    import soundfile as sf
    sf.write(work/'k.wav',np.concatenate(parts),sr);subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(work/'k.wav'),'-ar','48000','-ac','1',str(work/'vo.wav')],check=True)
    USED['voice']='Kokoro (free)';return W,t
def voice(text,work,hindi=None):
    """-> [[word,start,end,char index]] and vo.wav; pauses shortened a little"""
    if env('MED_VOICE')=='kokoro': return kokoro(text,work,hindi)
    if MODE=='local':
        W=[];t=.05
        for m in re.finditer(r'\S+',text): d=.085*len(m[0]);W.append([m[0],t,t+d,m.start()]);t+=d+(.05 if m[0][-1] in '।.?!' else .04)
        subprocess.run(['ffmpeg','-y','-loglevel','error','-f','lavfi','-i',f'sine=220:d={t}','-ar','48000','-ac','1',str(work/'vo.wav')],check=True);return W,t
    why='koi key nahi'
    for k in dict.fromkeys(x for x in (env('PROMO_ELEVENLABS_API_KEY'),env('ELEVENLABS_API_KEY')) if x):
        r=requests.post(f'https://api.elevenlabs.io/v1/text-to-speech/{VOICE}/with-timestamps',params={'output_format':'mp3_44100_128'},headers={'xi-api-key':k},timeout=240,
            json={'text':text,'model_id':'eleven_v4','voice_settings':{'stability':.5,'similarity_boost':.75,'use_speaker_boost':True}})
        if r.status_code==200: break
        try: why=str(r.json()['detail'].get('status') or r.json()['detail'].get('message'))
        except Exception: why=str(r.status_code)
        print('ElevenLabs',r.status_code,why)
    else:
        print('ElevenLabs could not speak:',why,'-> Kokoro');USED['why']=why
        return kokoro(text,work,hindi)
    J=r.json();(work/'raw.mp3').write_bytes(base64.b64decode(J['audio_base64']));a=J['alignment'];C,s,e=a['characters'],a['character_start_times_seconds'],a['character_end_times_seconds']
    if ''.join(C)!=text: print('note: alignment text differs',len(''.join(C)),len(text))
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(work/'raw.mp3'),'-ac','1','-ar','48000','-f','s16le',str(work/'raw.pcm')],check=True)
    x=np.fromfile(work/'raw.pcm','<i2');W=[]
    for m in re.finditer(r'\S+',''.join(C)): W.append([m[0],s[m.start()],e[m.end()-1],m.start()])
    # no gaps: every silent pause is cut down to .06 s, found in the sound itself (the owner wants it this way)
    h=240;lv=np.array([np.abs(x[i:i+h].astype(float)).mean() for i in range(0,len(x)-h,h)]);quiet=lv<max(90,lv.max()*.022);cuts=[];i=0
    while i<len(quiet):
        j=i
        while j<len(quiet) and quiet[j]: j+=1
        if j-i>16: cuts.append((i*h+1440,j*h-1440))      # keeps .03 s on both sides
        i=max(j,i+1)
    keep=np.ones(len(x),bool)
    for p,q in cuts: keep[p:q]=False
    cum=np.concatenate([[0],np.cumsum(keep)]);mp=lambda t:float(cum[min(len(x),max(0,int(t*48000)))])/48000
    x[keep].tofile(work/'cut.pcm');T=1.10
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','s16le','-ar','48000','-ac','1','-i',str(work/'cut.pcm'),'-af',f'atempo={T}','-ar','48000',str(work/'vo.wav')],check=True)
    return [[w,mp(a)/T,mp(b)/T,c] for w,a,b,c in W],keep.sum()/48000/T
SHOW=[('paintalis','45'),('Ek November','1 November'),('nau','9'),('Nau','9'),('बारह घंटे','12 ghante'),('battis','32'),('saat din','7 din'),('unees din','19 din'),('दो हज़ार सत्ताईस','2027'),('एच वन','H1'),('नॉट फ़ॉर सेल','NOT FOR SALE'),('दो हज़ार पच्चीस','2025'),('बाईस सितंबर','22 सितंबर'),('जीएसटी','GST'),('दो प्रतिशत','2%'),('पाँच प्रतिशत','5%'),('अठारह प्रतिशत','18%'),('इकतीस मार्च','31 मार्च'),('तीन सौ','300'),('क्यू आर','QR'),('ओ टी पी','OTP'),('तेईस सौ निन्यानवे रुपये','₹2,399'),('दो हज़ार तीन सौ निन्यानवे','₹2,399'),('एक सौ उनचास','149'),('पैंतालीस','45'),('बत्तीस','32'),('बारह घंटे','12 घंटे')]
def captions(W):
    out=[];i=0
    while i<len(W):                       # spoken words -> what is written on screen
        for k,v in SHOW:
            n=len(k.split());got=' '.join(w[0] for w in W[i:i+n]);tail=re.sub(r'.*?([,.।?!]*)$',r'\1',got)
            if got.rstrip(',.।?!')==k: 
                v+=tail;parts=v.split(' ');a,b=W[i][1],W[i+n-1][2]
                out+=[[p,a+(b-a)*q/len(parts),a+(b-a)*(q+1)/len(parts)] for q,p in enumerate(parts)];i+=n;break
        else: out.append(W[i][:3]);i+=1
    caps=[];cur=[]
    for w in out:
        if cur and (len(' '.join(c[0] for c in cur))+len(w[0])>21 or len(cur)>=4 or cur[-1][0][-1] in '।.?!,' and len(cur)>1 or cur[-1][0][-1] in '।.?!'): caps.append(cur);cur=[]
        cur.append(w)
    if cur: caps.append(cur)
    return [{'s':c[0][1],'e':min(caps[i+1][0][1] if i+1<len(caps) else 1e9,c[-1][2]+.6),'w':c} for i,c in enumerate(caps)]

# ---------- film ----------
def film(script,n,bank,work):
    work.mkdir(parents=True,exist_ok=True);cta=bank['cta'][n%len(bank['cta'])]
    B=script['beats']+[[*bank['price'][n%len(bank['price'])]],[cta[0],'cta',{'h':cta[1],'art':['consult','team','counter','day'][n%4]},cta[2]]]
    text='';at=[]
    for b in B: at.append(len(text));text+=b[0]+' '
    text=text.strip();W,_=voice(text,work,[(b[0],b[3]) for b in B] if all(len(b)>3 for b in B) else None);st=[]
    for c in at: st.append(next(w[1] for w in W if w[3]>=c))
    st=[0]+[max(0,s-.08) for s in st[1:]];T=round(max(W[-1][2]+1.0,st[-1]+(4.2 if B[-1][2].get('soft') else 5.2)),2);D=[b-a for a,b in zip(st,st[1:]+[T])]
    now=datetime.now(IST).replace(hour=11,minute=0,second=0,microsecond=0)
    (HERE/'site_now.html').write_text((HERE/'sites'/(SITES[n%len(SITES)]+'.html')).read_text().replace('2026-12-28',now.strftime('%F')))
    save(work/'plan.json',{'beats':[{'scene':b[1],'p':b[2],'start':s,'dur':d} for b,s,d in zip(B,st,D)],'caps':captions(W),'theme':n*3%7,'style':env('MED_STYLE') or script.get('style') or bank.get('style',''),'seed':n,'now':now.isoformat()})
    N=int(T*30);H=N//2;t0=time.time()
    P=[subprocess.Popen([sys.executable,str(HERE/'render.py'),str(work),str(a),str(z),str(9701+i)]) for i,(a,z) in enumerate(((0,H),(H,N)))]
    if any([p.wait() for p in P]): raise RuntimeError('render failed')
    from medstore.music import make
    make(work/'music.wav',N/30,st,['ans' if b[2].get('r') else 'still' if b[2].get('still') else b[1] for b in B],1000+n)
    (work/'l.txt').write_text(f'file p00000.mp4\nfile p{H:05d}.mp4\n');out=work/f"medical-{script['id']}.mp4"
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-i',str(work/'l.txt'),'-i',str(work/'music.wav'),'-i',str(work/'vo.wav'),'-filter_complex',
        '[2:a]highpass=f=75,loudnorm=I=-16:TP=-2,aresample=48000,apad,asplit[v][k];[1:a]volume=0.42[m];[m][k]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[d];[v][d]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5,aresample=48000[a]',
        '-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','160k','-t',f'{N/30:.3f}','-movflags','+faststart',str(out)],check=True)
    print(f'{out.name} {N/30:.1f}s, {len(text)} characters, rendered in {time.time()-t0:.0f}s');return out,len(text)
DESC="""{t}

Medical store ki poori website + QR poster: ₹2,399, lifetime access.
Licence, pharmacist aur stock ki poori details milne ke 12 ghante mein ready.
Call ya WhatsApp: 87966 40407

Private service, not linked to the government or FSDA. Aapki shop par kaunsa rule lagta hai, apne drug inspector se check karein. Voice computer se bani hai.
{src}
{tags}"""
TAGS=['#medicalstore','#pharmacy','#chemist','#UPFSDA','#uttarpradesh','#qrcode','#pharmacist','#medicalshop','#website','#lucknow','#noida','#smallbusiness']
def nice(slot): return datetime.fromisoformat(slot).strftime('%d %b, %I:%M %p')
def booked(st,slot,d,vid,ch,priv,cid):
    st['channel']=cid or st.get('channel','');st.setdefault('slots',[]).append(slot)
    st['posted'].append({**d,'yt':vid,'slot':slot,'t':datetime.fromisoformat(slot).replace(tzinfo=IST).timestamp()});save(STATE/'state.json',st);print('booked',vid,ch,priv,slot)
    say(f"✅ {ch}: video ready hai. {nice(slot)} par apne aap public hogi.\nhttps://youtube.com/shorts/{vid}")
def from_queue(st,slot):
    """A finished video waiting in medstore/queue (name.mp4 + name.json) goes out before a new one is made."""
    for j in sorted((HERE/'queue').glob('*.json')):
        d=json.loads(j.read_text());v=j.with_suffix('.mp4')
        if not v.exists() or any(p['id']==d['id'] for p in st['posted']) or d['id'] in st.get('skipped',[]): continue
        ans=review(v,f"💊 {d['title']}\n\nPublic hone ka time: {nice(slot)}\n{WAIT_MIN} minute mein jawab nahi diya to schedule ho jayegi.",d['id'])
        if ans=='post':
            booked(st,slot,{k:d[k] for k in ('id','kind','title','hook')},*upload(v,d['title'],d['desc'],d['tags'],slot))
        elif ans=='skip': st['skipped'].append(d['id'])
        save(STATE/'state.json',st);return True
def main():
    if MODE!='post': return one(None)
    slots=open_slots(load(STATE/'state.json',{}));print('open slots:',slots);bad=0
    for slot in slots:
        try: one(slot)
        except Exception as e: print('slot failed',slot,type(e).__name__,str(e)[:300]);bad+=1
    if bad: raise SystemExit(1)
def one(slot):
    bank=load(HERE/'scripts.json',{});st=load(STATE/'state.json',{'n':0,'posted':[],'skipped':[]});n=st['n']
    if MODE=='local': s=next(x for x in bank['scripts'] if x['id']==sys.argv[1]);return print(film(s,int(sys.argv[2]),bank,Path(sys.argv[3])))
    if MODE=='check' and env('MED_ID')=='views': return report(st)
    if MODE=='check':     # free test of the learning part: reads real view counts, writes trial scripts, saves nothing
        h=requests.get('https://www.youtube.com/watch',params={'v':'GRPZA-gl0gw'},timeout=30).text;c=re.search(r'"channelId":"(UC[\w-]{22})"',h) or re.search(r'"(?:externalChannelId|browseId)":"(UC[\w-]{22})"',h)
        P={'channel':c[1] if c else '','posted':[]};print('channel',P['channel'],'views:',refresh_views(P))
        fake={'posted':[{'id':x['id'],'kind':x['kind'],'title':x['title'],'hook':x['beats'][0][0],'yt':'','t':0,'views':v} for x,v in zip(bank['scripts'],(900,300,1500,200,700,120))]}
        print(learn(bank,fake));print(json.dumps(bank['scripts'][21:],ensure_ascii=False));return
    if slot and from_queue(st,slot): return
    stats=refresh_views(st);print('views:',stats);note=learn(bank,st) if MODE=='post' else '';save(HERE/'scripts.json',bank)
    s,left=pick(bank,st,n)
    if left<=3 and s: say(f'📝 Medical store Shorts: sirf {left} script bache hain. Claude ka roz wala kaam check karo.')
    if MODE=='test' and env('MED_ID'): s=next(x for x in bank['scripts'] if x['id']==env('MED_ID'))
    if not s: say('📭 Medical store Shorts: saare script khatam. Claude se naye script likhwao.');save(STATE/'state.json',st);return
    try: video,chars=film(s,n,bank,ROOT/'output'/'medstore'/s['id'])
    except Exception as e:
        t=str(e);say('⚠️ Medical store Short nahi bana: '+t[:300]+'\nAgle slot par phir koshish hogi.');save(STATE/'state.json',st);raise
    title=s['title']+(' #shorts' if len(s['title'])<90 else '');src=sorted({b[2]['src'] for b in s['beats'] if b[2].get('src')})
    tags=random.Random(n).sample(TAGS,6);desc=DESC.format(t=s['title'],src=('Source: '+'; '.join(src)+'\n') if src else '',tags=' '.join(tags))
    tested=[p for p in st['posted'] if 'views' in p];top=max(tested,key=lambda p:p['views'],default=None)
    auto=s['id'].startswith('g')
    cap=f"💊 {title}\n\n"+('Ye script Gemini ne likhi hai: aap ✅ dabaoge tabhi post hogi (10 minute).' if auto and MODE=='post' else f'Public hone ka time: {nice(slot)}\n{WAIT_MIN} minute mein jawab nahi diya to schedule ho jayegi.' if MODE=='post' else 'TEST: ye YouTube par NAHI jayega.')+f'\nScript bache: {left} | awaaz: {USED["voice"]}, {chars} characters'+(f'\n⚠️ Viraj nahi bana ({USED["why"]}), isliye free Kokoro awaaz lagi.' if USED.get('why') else '')+(f'\nAb tak sabse zyada: {top["views"]} views, {top["title"][:50]}' if top else '')+(f'\n{note}' if note else '')
    ans=review(video,cap,f"{s['id']}{n}",'skip' if auto else 'post')
    if MODE!='post': print('test sent:',ans);return
    st['n']=n+1
    if ans=='post':
        booked(st,slot,{'id':s['id'],'kind':s['kind'],'title':s['title'],'hook':s['beats'][0][0]},*upload(video,title,desc,[t[1:] for t in tags]+['medical store website','QR code'],slot))
    elif ans=='skip': st['skipped'].append(s['id'])
    else: print('not posted: the video never reached Telegram')
    save(STATE/'state.json',st)
if __name__=='__main__': main()
