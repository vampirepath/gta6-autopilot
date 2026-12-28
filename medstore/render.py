"""Film the page: python render.py <work dir> <first frame> <last frame> <port> | still <work dir> <times>"""
import functools,http.server,json,subprocess,sys,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
def main(still,work,a,z,port):
    work=Path(work);threading.Thread(target=http.server.ThreadingHTTPServer(('127.0.0.1',port),functools.partial(Q,directory=str(HERE))).serve_forever,daemon=True).start()
    D=json.loads((work/'plan.json').read_text())
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chrome') if Path('/usr/bin/google-chrome').exists() else p.chromium.launch();g=b.new_page(viewport={'width':1080,'height':1920},timezone_id='Asia/Kolkata');err=[]
        g.on('pageerror',lambda e:err.append(str(e)));g.route('**/fonts.g*/**',lambda r:r.abort())
        g.clock.set_fixed_time(D['now']);g.goto(f'http://127.0.0.1:{port}/film.html');wide=g.evaluate('d=>boot(d)',D)
        if wide: print('WIDE',wide)
        if still:
            for i,t in enumerate(still): g.evaluate('t=>{seek(t)}',t);g.screenshot(path=str(work/f'st{i}.jpg'),type='jpeg',quality=85)
        else:
            f=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','-','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-r','30',str(work/f'p{a:05d}.mp4')],stdin=subprocess.PIPE)
            for n in range(a,z): g.evaluate('t=>{seek(t)}',n/30);f.stdin.write(g.screenshot(type='jpeg',quality=92))
            f.stdin.close()
            if f.wait(): raise SystemExit('ffmpeg failed')
        b.close()
        if err: raise SystemExit('page error: '+err[0])
if __name__=='__main__':
    if sys.argv[1]=='still': main([float(x) for x in sys.argv[3].split(',')],sys.argv[2],0,0,9700)
    else: main(None,sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]))
