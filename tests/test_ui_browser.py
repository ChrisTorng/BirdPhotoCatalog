"""Optional real-browser UI regression test using synthetic API responses only.

Run with BIRD_TEST_BROWSER pointing to Edge or Chromium; no photos or tokens used.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

STATIC = Path(__file__).resolve().parents[1] / 'static'
PHOTO = {'id':'a','captured':'2026-06-21 15:25:29','reviewed':0,'shared':0,'model':'fixture','blur_suggested':False,
         'boxes':[{'code':'blabul1','name':'紅嘴黑鵯','english':'Black Bulbul','short':'紅嘴','sci':'Hypsipetes leucocephalus','box':[.3,.25,.3,.4],'candidates':[]}]}
ROWS = [PHOTO,{**PHOTO,'id':'b','boxes':[]},{**PHOTO,'id':'c','blur_suggested':True,'boxes':[]}]
CHECK = {'id':'S1','location':'Fixture park','start':'2026-06-21 15:10:00','end':'2026-06-21 15:34:00'}
PICTURE = b'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"><rect width="800" height="600" fill="#557766"/></svg>'
SCRIPT = r'''
document.addEventListener('DOMContentLoaded',async()=>{
 const pause=()=>new Promise(r=>setTimeout(r,30));
 const ready=async(fn)=>{for(let i=0;i<80;i++){if(fn())return;await pause()}throw Error('Timed out')};
 const expect=(v,m)=>{if(!v)throw Error(m)};
 const q=s=>document.querySelector(s);
 try{
 await ready(()=>q('[data-folder-key="1:Bird/2026-06-21"]'));
 q('[data-folder-key="1:Bird/2026-06-21"]').click();
 await ready(()=>q('#selection').textContent.includes('2026-06-21')&&q('#grid .card .muted')?.textContent.startsWith('15:25'));
 expect(q('[data-folder-key="1:Bird/2026-06-21"]').getAttribute('aria-current')==='true','Folder highlight');
 expect(document.querySelectorAll('.photo-check:checked').length===1,'Only possible blur is selected');
 expect(q('.no-bird-badge'),'No-bird indicator is separate');
 q('#grid .card').click();
 await ready(()=>q('#detail').open&&q('#bigPicture').complete&&q('#bigPicture').naturalWidth);
 expect(q('#detailContext a').href.endsWith('/atlastw/checklist/S1'),'Checklist link');
 expect(q('#detailContext').textContent.includes('15:10:00 – 15:34:00'),'No second date on same-day checklist');
 expect(q('#boxList a').href.endsWith('/species/blabul1'),'Species link');
 expect(getComputedStyle(q('#overlay')).pointerEvents==='none','Right-click hits image not overlay');
 expect(q('#openOriginal').textContent.includes('Open original'),'Open original action');
 expect(q('#detailPrev').disabled,'First photo cannot go back');
 await ready(()=>getComputedStyle(q('.box-label')).visibility==='visible');
 const a=q('.box-label').getBoundingClientRect(), b=q('.rectangle').getBoundingClientRect();
 expect(a.bottom<=b.top||a.top>=b.bottom||a.right<=b.left||a.left>=b.right,'Label is outside bird box');
 q('#toggleBoxes').click();expect(q('#overlay').classList.contains('hide-boxes'),'Toggle boxes');
 q('#toggleBoxes').click();
 q('#detailNext').click();await ready(()=>q('#detailPosition').textContent==='2 / 3');
 q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));await ready(()=>q('#detailPosition').textContent==='3 / 3');
 expect(q('#detailNext').disabled,'Last photo cannot go forward');
 q('#detailPrev').click();await ready(()=>q('#detailPosition').textContent==='2 / 3');
 expect(q('#save').getBoundingClientRect().top<innerHeight,'Save is accessible near top');
 document.body.setAttribute('data-ui-test','passed');
 }catch(e){document.body.setAttribute('data-ui-test','failed:'+e.message)}
});
'''
class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/':
            payload=(STATIC/'index.html').read_text(encoding='utf-8').replace('</body>','<script>'+SCRIPT+'</script></body>').encode()
            return self.send(payload,'text/html; charset=utf-8')
        if path.startswith('/assets/'):
            name=path.split('/')[-1]
            return self.send((STATIC/name).read_bytes(),'application/javascript; charset=utf-8' if name.endswith('.js') else 'text/css; charset=utf-8')
        if path.startswith('/api/image/'):
            return self.send(PICTURE,'image/svg+xml')
        if path=='/api/status':
            data={'role':'owner','jobs':{},'scan':{'state':'idle'},'roots':[{'id':1,'label':'Fixture'}]}
        elif path=='/api/folders':
            data=[{'root':1,'folder':'Bird/2026-06-21','count':3}]
        elif path=='/api/photos':
            data={'items':ROWS,'more':False}
        elif path=='/api/locations':
            data={'locations':[],'aliases':[]}
        elif path.startswith('/api/photo/'):
            row=next(r for r in ROWS if r['id']==path.rsplit('/',1)[1])
            data={**row,'width':800,'height':600,'context':{'basis':'checklist','candidates':row['boxes']},'archive_links':[{'status':'matched','checklists':[CHECK]}]}
        else:
            data={}
        return self.send(json.dumps(data).encode(),'application/json')
    def send(self,payload,kind):
        self.send_response(200)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

@unittest.skipUnless(os.environ.get('BIRD_TEST_BROWSER'),'Set BIRD_TEST_BROWSER to Edge/Chromium to run')
class BrowserTest(unittest.TestCase):
    def test_gallery_and_detail(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),FixtureHandler)
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:
            for size in ('1365,768','390,844'):
                with self.subTest(size=size),tempfile.TemporaryDirectory(prefix='bird-ui-') as profile:
                    r=subprocess.run([os.environ['BIRD_TEST_BROWSER'],'--headless=new','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=7000','--dump-dom',f'http://127.0.0.1:{server.server_port}/'],capture_output=True,timeout=45)
                    html=r.stdout.decode('utf-8',errors='replace')
                    self.assertIn('data-ui-test="passed"',html,(html[-4000:] or r.stderr.decode(errors='replace') or 'Browser did not emit a DOM'))
        finally:
            server.shutdown()
            server.server_close()
