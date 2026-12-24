"""Optional real-browser UI regression test using synthetic API responses only.

Run with BIRD_TEST_BROWSER pointing to Edge or Chromium; no photos or tokens used.
"""
import copy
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
PHOTO = {'id':'a','captured':'2026-06-21 15:25:29','reviewed':0,'shared':0,'model':'fixture','blur_suggested':False,'job_state':'done','reviewable':True,'result_version':'v1','revision':0,
         'boxes':[{'code':'blabul1','name':'紅嘴黑鵯','english':'Black Bulbul','short':'紅嘴','sci':'Hypsipetes leucocephalus','box':[.3,.25,.3,.4],'candidates':[{'code':'blabul1','name':'紅嘴黑鵯','short':'紅嘴','score':.7,'in_checklist':True,'global_rank':2},{'code':'dollarb1','name':'佛法僧','short':'佛法僧','score':.8,'in_checklist':False,'global_rank':1}]}]}
ROWS = [PHOTO,{**PHOTO,'id':'b','boxes':[],'reviewable':False},{**PHOTO,'id':'c','blur_suggested':True,'boxes':[],'reviewable':False}]
CHECK = {'id':'S1','location':'Fixture park','start':'2026-06-21 15:10:00','end':'2026-06-21 15:34:00'}
PICTURE = b'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"><rect width="800" height="600" fill="#557766"/></svg>'
SCRIPT = r'''
document.addEventListener('DOMContentLoaded',async()=>{
 const pause=()=>new Promise(r=>setTimeout(r,30));
 const ready=async(fn)=>{for(let i=0;i<80;i++){if(fn())return;await pause()}throw Error('Timed out')};
 const expect=(v,m)=>{if(!v)throw Error(m)};
 const q=s=>document.querySelector(s);
 const restoring=new URLSearchParams(location.search).get('photo')==='a';
 window.confirm=()=>true; // exercise explicitly synthetic actions only
 try{
 if(restoring){
  await ready(()=>q('#detail').open&&q('#bigPicture').complete&&q('#bigPicture').naturalWidth);
  expect(q('#selection').textContent.includes('2026-06-21'),'Folder restored');
  expect(q('#pageInfo').textContent.includes('Page 2'),'Page restored');
  expect(q('#filters [name="min_birds"]').value==='1','Filter restored');
  expect(q('#birdNames').value==='full','Name preference restored');
  expect(q('#detailPosition').textContent==='1 / 3','Photo restored');
  expect(!q('#filterPanel').open,'Active filters can remain collapsed');
  document.body.setAttribute('data-ui-test','passed');return;
 }
 await ready(()=>q('[data-folder-key="1:Bird/2026-06-21"]'));
 expect(!q('#filterPanel').open,'Filters collapsed initially');
 q('[data-folder-key="1:Bird/2026-06-21"]').click();
 await ready(()=>q('#selection').textContent.includes('2026-06-21')&&q('#grid .card .muted')?.textContent.startsWith('15:25'));
 expect(new URLSearchParams(location.search).get('folder')==='Bird/2026-06-21','Folder encoded in URL');
 expect(q('[data-folder-key="1:Bird/2026-06-21"]').getAttribute('aria-current')==='true','Folder highlight');
 expect(document.querySelectorAll('.photo-check:checked').length===1,'Only possible blur is selected');
 expect(q('.no-bird-badge'),'No-bird indicator is separate');
 const original=q('#grid .card'),image=original.querySelector('img');
 original.focus();original.dispatchEvent(new KeyboardEvent('keydown',{key:' ',bubbles:true}));
 expect(original.querySelector('.photo-check').checked,'Space selects focused thumbnail');
 expect(q('#confirmSelected').textContent.includes('(1)'),'Only reviewable selected item eligible');
 await gallery({poll:true});expect(q('#grid .card')===original&&q('#grid .card img')===image,'Polling preserves existing image and card');
 expect(document.activeElement===original,'Polling preserves thumbnail focus');
 original.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));expect(document.activeElement===q('#grid .card:nth-child(2)'),'Arrow navigates thumbnails');
 q('#grid .card').click();
 await ready(()=>q('#detail').open&&q('#bigPicture').complete&&q('#bigPicture').naturalWidth);
 expect(q('#detailContext a').href.endsWith('/atlastw/checklist/S1'),'Checklist link');
 expect(q('#detailContext').textContent.includes('15:10 – 15:34'),'No seconds or second date on same-day checklist');
 expect(new URLSearchParams(location.search).get('photo')==='a','Open photo encoded in URL');
 expect(!q('#detailTitle').textContent.includes('15:25:29'),'No capture seconds');
 expect(q('#boxList a').href.endsWith('/species/blabul1'),'Species link');
 expect(q('.candidate-choice a').href.endsWith('/species/dollarb1'),'Candidates sorted by raw score');
 expect(q('.candidate-choice.chosen a').href.endsWith('/species/blabul1'),'Checklist selection distinct from global rank');
 expect(q('.candidate-choice a')!==q('.candidate-choice button'),'Species link distinct from select button');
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
 q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true}));
 await ready(()=>q('#detailPosition').textContent==='3 / 3'&&q('#grid .card:nth-child(2)').classList.contains('reviewed-card'));
 expect(new URLSearchParams(location.search).get('photo')==='c','Save advances immediately');
 q('#detail [data-close]').click();await ready(()=>!q('#detail').open);
 expect(q('#confirmSelected').textContent.includes('(1)'),'Bulk eligibility still excludes blur');
 q('#confirmSelected').click();
 await ready(()=>q('#grid .card').classList.contains('reviewed-card')&&q('#confirmSelected').disabled);
 expect(q('#grid .card:nth-child(3) .photo-check').checked,'Blurred selection preserved, not confirmed');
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
            data={'items':self.server.rows,'more':False}
        elif path=='/api/locations':
            data={'locations':[],'aliases':[]}
        elif path.startswith('/api/photo/'):
            row=next(r for r in self.server.rows if r['id']==path.rsplit('/',1)[1])
            data=self.detail(row)
        else:
            data={}
        return self.send(json.dumps(data).encode(),'application/json')
    def detail(self,row):
        return {**row,'width':800,'height':600,'context':{'basis':'checklist','candidates':row['boxes']},'archive_links':[{'status':'matched','checklists':[CHECK]}]}
    def read_body(self):
        return json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
    def do_PUT(self):
        body=self.read_body()
        self.server.saves.append((self.path,body))
        row=next(r for r in self.server.rows if r['id']==self.path.rsplit('/',1)[1])
        row.update(reviewed=1,reviewable=False,revision=1,result_version='v2',boxes=body['boxes'])
        self.send(json.dumps(self.detail(row)).encode(),'application/json')
    def do_POST(self):
        body=self.read_body()
        self.server.confirmations.append((self.path,body))
        confirmed=[]
        for row in self.server.rows:
            if row['id'] in body.get('ids',[]) and row['reviewable']:
                row.update(reviewed=1,reviewable=False,revision=1,result_version='v2')
                confirmed.append(row['id'])
        self.send(json.dumps({'confirmed':confirmed,'skipped':[]}).encode(),'application/json')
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
            for size,query in [('1365,768',''),('390,844',''),('1365,768','?root=1&folder=Bird%2F2026-06-21&page=1&min_birds=1&names=full&photo=a')]:
                with self.subTest(size=size,query=query),tempfile.TemporaryDirectory(prefix='bird-ui-') as profile:
                    server.rows=copy.deepcopy(ROWS)
                    server.saves=[]
                    server.confirmations=[]
                    r=subprocess.run([os.environ['BIRD_TEST_BROWSER'],'--headless=new','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=7000','--dump-dom',f'http://127.0.0.1:{server.server_port}/{query}'],capture_output=True,timeout=45)
                    html=r.stdout.decode('utf-8',errors='replace')
                    self.assertIn('data-ui-test="passed"',html,(html[-4000:] or r.stderr.decode(errors='replace') or 'Browser did not emit a DOM'))
                    if not query:
                        self.assertEqual(len(server.saves),1)
                        self.assertEqual(server.saves[0][0],'/api/photo/b')
                        self.assertEqual(server.saves[0][1]['result_version'],'v1')
                        self.assertEqual(server.saves[0][1]['revision'],0)
                        self.assertEqual(server.confirmations,[('/api/photos/confirm',{'ids':['a'],'versions':{'a':'v1'}})])
        finally:
            server.shutdown()
            server.server_close()
