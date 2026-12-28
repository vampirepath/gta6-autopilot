"""python -m medstore.check  -> checks every script in scripts.json (structure, risky words, layout). Prints problems, or "ALL OK"."""
import json, os, re, subprocess, sys
from pathlib import Path
os.environ['MED_MODE']='local'
import medstore.make as m
SC={'hook','quiz','wall','scan','num','lic','shut','cal','note','rows','cmp','chat','big','spot','qr','demo'}
NEWS=re.compile(r'[Ss]uspend|[Nn]otice (mila|gaya)|Rampur|Lucknow|Amroha|सस्पेंड|निरस्त|रद्द|नोटिस मिला|नोटिस गया|चेतावनी|लखनऊ|अमरोहा|रामपुर')
def main():
    bank=json.loads((m.HERE/'scripts.json').read_text());bad=[];ids=[s['id'] for s in bank['scripts']];only=set(sys.argv[1:])
    if len(ids)!=len(set(ids)): bad.append('two scripts share an id')
    if len({s['title'] for s in bank['scripts']})!=len(ids): bad.append('two scripts share a title')
    todo=[s for s in bank['scripts'] if s['id'] in only] if only else bank['scripts']
    for i,s in enumerate(todo):
        if any(len(b)<4 for b in s['beats']): bad.append(s['id']+': every beat needs the Hindi spelling (4th item) for the backup voice')
        if re.search('[\u0900-\u097f]',s['title']+json.dumps([b[2] for b in s['beats']],ensure_ascii=False)): bad.append(s['id']+': screen text must be Roman')
        w=lambda x:bad.append(f"{s['id']}: {x}")
        n=sum(len(b[0]) for b in s['beats'])
        if not 200<=n<=470: w(f'{n} spoken characters (200-470)')
        if s['beats'][0][1] not in('hook','wall','scan') or not 3<=len(s['beats'])<=6: w('needs 2-5 beats, first one hook, wall or scan')
        if {b[1] for b in s['beats']}-SC: w('unknown scene')
        if len(s['title'])>95: w('title too long')
        for t,c,p,*_ in s['beats']:
            if re.search('सब(का|के) लाइसेंस|हर दुकान का लाइसेंस|ज़रूर रद्द|सरकारी वेबसाइट|FSDA से मंज़ूर|गारंटी',t+json.dumps(p,ensure_ascii=False)): w('claim that is not true')
            if c in('num','lic','shut','note') and not p.get('src'): w(f'{c} scene needs a source (src)')
        if NEWS.search(' '.join(b[0] for b in s['beats'])) and not any(b[2].get('src') for b in s['beats']) and s['kind']!='myth': w('news without a source on screen')
        # layout: one picture near the end of every beat
        d=Path('/tmp/medcheck')/s['id'];real=subprocess.Popen
        class Skip:
            def wait(self): return 1
        m.subprocess.Popen=lambda a,*x,**k:Skip() if 'render.py' in str(a) else real(a,*x,**k)
        try: m.film(s,i,bank,d)
        except RuntimeError: pass
        finally: m.subprocess.Popen=real
        T=','.join(str(round(b['start']+b['dur']*.86,2)) for b in json.loads((d/'plan.json').read_text())['beats'])
        r=subprocess.run([sys.executable,str(m.HERE/'render.py'),'still',str(d),T],capture_output=True,text=True)
        if 'WIDE' in r.stdout or r.returncode: w((r.stdout+r.stderr)[-300:])
    print('\n'.join(bad) or f'ALL OK ({len(todo)} scripts). Pictures: /tmp/medcheck/<id>/st*.jpg')
    sys.exit(bool(bad))
if __name__=='__main__': main()
