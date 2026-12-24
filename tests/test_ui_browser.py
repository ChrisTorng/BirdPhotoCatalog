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
PHOTO = {'id':'a','captured':'2026-06-21 15:25:29','reviewed':0,'shared':0,'model':'fixture','blur_suggested':False,'job_state':'done','reviewable':True,'result_version':'v1','revision':0,'checklist_id':'S1','brightness':1.4,
         'boxes':[{'code':'blabul1','name':'紅嘴黑鵯','english':'Black Bulbul','short':'紅嘴','sci':'Hypsipetes leucocephalus','box':[.3,.25,.3,.4],'detection':.99,'score':.7,'candidates':[{'code':'blabul1','name':'紅嘴黑鵯','short':'紅嘴','score':.7,'in_checklist':True,'global_rank':2},{'code':'dollarb1','name':'佛法僧','short':'佛法僧','score':.8,'in_checklist':False,'global_rank':1},{'code':'otherbird','name':'Lower outsider','score':.6,'in_checklist':False,'global_rank':3},{'code':'listed2','name':'Listed alternative','score':.5,'in_checklist':True} ]},{'code':'blabul1','name':'紅嘴黑鵯','short':'紅嘴','box':[.72,.15,.15,.2],'candidates':[]} ]}
ROWS = [PHOTO,{**PHOTO,'id':'b','boxes':[],'reviewable':False,'checklist_id':None,'brightness':1.0},{**PHOTO,'id':'c','blur_suggested':True,'boxes':[],'reviewable':False,'checklist_id':'S2','brightness':1.2}]
RED={'code':'blabul1','name':'紅嘴黑鵯','short':'紅嘴','english':'Black Bulbul'}
DOVE={'code':'spodov','name':'珠頸斑鳩','short':'珠頸','english':'Spotted Dove'}
BARBET={'code':'taibar1','name':'五色鳥','short':'五色','english':'Taiwan Barbet'}
GROUPS={
 'S1':{'id':'S1','date':'2026-06-21','time':'06:10:00','duration':24,'location':'Fixture park','identified':0,'total':2,'reviewed':0,'seen':[],'missing':[RED,DOVE,BARBET],'species':[RED,DOVE,BARBET]},
 'S2':{'id':'S2','date':'2026-06-21','time':'08:15:00','duration':15,'location':'Fixture trail','identified':1,'total':1,'reviewed':0,'seen':[BARBET],'missing':[DOVE],'species':[DOVE,BARBET]},
}
CHECK = {'id':'S1','location':'Fixture park','start':'2026-06-21 15:10:00','end':'2026-06-21 15:34:00'}
PICTURE = b'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"><rect width="800" height="600" fill="#557766"/></svg>'
ORIGINAL = b'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1200"><rect width="1600" height="1200" fill="#557766"/></svg>'
SCRIPT = r'''
document.addEventListener('DOMContentLoaded',async()=>{
 const pause=()=>new Promise(r=>setTimeout(r,30));
 let waitCount=0;const ready=async(fn)=>{let step=++waitCount;for(let i=0;i<80;i++){if(fn())return;await pause()}throw Error('Timed out step '+step+' (zoom '+document.querySelector('#zoomLevel')?.textContent+' image '+document.querySelector('#imageStatus')?.textContent+' pos '+document.querySelector('#detailPosition')?.textContent+' toast '+document.querySelector('#toast')?.textContent+' busy '+detailBusy+' save '+saveBusy+' current '+current?.id+')')};
 const expect=(v,m)=>{if(!v)throw Error(m)};
 const q=s=>document.querySelector(s);
 const restoring=new URLSearchParams(location.search).get('photo')==='a',familyTest=new URLSearchParams(location.search).get('family_test')==='1',trashTest=new URLSearchParams(location.search).get('trash_test')==='1',groupTest=new URLSearchParams(location.search).get('group_test')==='1';
 window.confirm=()=>true; // exercise explicitly synthetic actions only
 try{
 if(groupTest){
  await ready(()=>q('#grid .card')&&q('.checklist-group'));
  let headers=[...document.querySelectorAll('.checklist-group')];
  expect(headers.length===4,'Distinct contiguous runs including repeated checklist and unmatched');
  expect(headers[0].textContent.includes('06:10 – 06:34')&&headers[0].textContent.includes('Fixture park'),'Checklist title time and location');
  expect(headers[0].querySelector('a').href.endsWith('/atlastw/checklist/S1'),'Group checklist link');
  expect(headers[0].querySelector('.group-species').textContent==='紅嘴、珠頸、五色','Before recognition list all checklist species without parentheses');
  expect(headers[1].textContent.includes('No matching checklist'),'Unmatched run separated');
  expect(headers[2].querySelector('.group-species').textContent==='五色 (珠頸)','After recognition seen then missing parentheses');
  let card=q('[data-photo-id="a"]'),img=card.querySelector('img');card.focus();
  await fetch('/fixture/group-update');await gallery({poll:true});
  expect(q('.checklist-group')===headers[0]&&q('[data-photo-id="a"]')===card&&card.querySelector('img')===img,'Group update reuses header/card/image');
  expect(document.activeElement===card,'Group update keeps focus');
  expect(headers[0].querySelector('.group-species').textContent==='珠頸、紅嘴 (五色)','Updated seen order and missing species');
  expect(headers[3].querySelector('.group-species').textContent==='珠頸、紅嘴 (五色)','Repeated checklist group updated too');
  document.body.setAttribute('data-ui-test','passed');return;
 }
 if(trashTest){
  await ready(()=>q('#grid .card'));q('#grid .card').click();
  await ready(()=>q('#detail').open&&!q('#detailTrash').disabled);
  expect(!q('#detailTrash').hidden,'Current original has separate trash action');
  window.confirm=()=>false;q('#detailTrash').click();expect(current.id==='a','Canceled trash retains photo');
  window.confirm=()=>true;q('#detailTrash').click();
  await ready(()=>q('#editStatus').textContent.includes('Move failed'));
  expect(current.id==='a'&&q('#detail').open,'Rejected move stays on current photo');
  q('#detailTrash').click();await ready(()=>current.id==='b'&&!q('#detailTrash').disabled&&q('#grid').querySelectorAll('.card').length===2);
  q('#detailTrash').click();await ready(()=>current.id==='c'&&!q('#detailTrash').disabled&&q('#grid').querySelectorAll('.card').length===1);
  q('#detailTrash').click();await ready(()=>!q('#detail').open&&q('#grid').querySelectorAll('.card').length===0);
  document.body.setAttribute('data-ui-test','passed');return;
 }
 if(familyTest){
  await ready(()=>q('#grid .card')&&q('[data-folder-key="1:Bird/2026-06-21"]'));
  expect(!q('#side').hidden&&q('#folderActions').hidden,'Family has read-only folder tree');
  expect(!q('.checklist-group'),'Guest never shows private checklist groups');
  expect(q('[data-photo-id="a"] img').style.filter==='brightness(1.4)','Guest sees saved brightness');
  expect(q('#settings').hidden&&q('#trashBar').hidden,'Family admin actions hidden');
  q('#grid .card').click();await ready(()=>q('#detail').open&&q('#bigPicture').complete&&q('#bigPicture').naturalWidth);
  expect(q('#editControls').hidden&&q('#openOriginal').hidden&&!q('#shared')&&q('#detailTrash').closest('#editControls').hidden,'Family no write or original controls');
  q('#zoomIn').click();expect(q('#zoomLevel').textContent==='150%','Family preview zoom');
  document.body.setAttribute('data-ui-test','passed');return;
 }
 if(restoring){
  await ready(()=>q('#detail').open&&q('#bigPicture').complete&&q('#bigPicture').naturalWidth);
  expect(q('#selection').textContent.includes('2026-06-21'),'Folder restored');
  expect(q('#pageInfo').textContent.includes('Page 2'),'Page restored');
  expect(q('#filters [name="min_birds"]').value==='1','Filter restored');
  expect(q('#birdNames').value==='full','Name preference restored');
  expect(q('#detailPosition').textContent==='1 / 3','Photo restored');
  expect(q('#brightness').value==='140','URL-restored detail loads saved brightness');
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
 original.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));expect(document.activeElement===q('[data-photo-id="b"]'),'Arrow navigates thumbnails');
 q('#grid .card').click();
 await ready(()=>q('#detail').open&&q('#bigPicture').complete&&q('#bigPicture').naturalWidth);
 expect(q('#detailContext a').href.endsWith('/atlastw/checklist/S1'),'Checklist link');
 expect(q('#detailContext').textContent.includes('15:10 – 15:34'),'No seconds or second date on same-day checklist');
 expect(q('.checklist-link .checklist-range')&&q('.checklist-link .checklist-location'),'Checklist location and range on same row');
 expect(q('.scope-species').textContent.includes('紅嘴')&&!q('.scope-species').textContent.includes('紅嘴黑鵯'),'Checklist uses selected short name variant');
 expect(q('.checklist-select>span')&&q('.checklist-select>select'),'Checklist dropdown inline');
 expect(new URLSearchParams(location.search).get('photo')==='a','Open photo encoded in URL');
 expect(!q('#detailTitle').textContent.includes('15:25:29'),'No capture seconds');
 expect(q('#boxList a').href.endsWith('/species/blabul1'),'Species link');
 expect(q('.candidate-choice a').href.endsWith('/species/dollarb1'),'Candidates sorted by raw score');
 expect(q('.candidate-choice.chosen a').href.endsWith('/species/blabul1'),'Checklist selection distinct from global rank');
 expect(q('.candidate-choice a')!==q('.candidate-choice button'),'Species link distinct from select button');
 expect(!q('a[href$="/species/otherbird"]')&&q('a[href$="/species/listed2"]'),'Only higher outsiders and all checklist candidates shown');
 expect(!q('.global-rank')&&!q('.checklist-tag')&&!q('.outside-tag'),'No noisy rank or checklist badges');
 expect(q('.box-heading .box-metrics .metric')?.title.includes('not a calibrated probability'),'Detection score explained by tooltip');
 expect(q('.box-heading .box-metrics .metric:nth-child(2)')?.title.includes('not a probability'),'Similarity explained by tooltip');
 expect(q('.box-heading .box-actions')?.querySelectorAll('button').length===2&&!q('#boxList input'),'Unknown and Remove inline, no detail search');
 expect(!q('#shared'),'Per-item sharing removed');
 expect(q('#zoomLevel').textContent==='100%','Initial fit view');
 expect(q('#brightness').value==='140'&&q('#bigPicture').style.filter==='brightness(1.4)','Detail loads saved brightness');
 expect(q('[data-photo-id="a"] img').style.filter==='brightness(1.4)','Thumbnail uses saved brightness');
 let previewSource=q('#bigPicture').src;q('#brightness').value='170';q('#brightness').dispatchEvent(new Event('input',{bubbles:true}));
 expect(q('#bigPicture').style.filter==='brightness(1.7)'&&q('#bigPicture').src===previewSource,'Brightness changes only view');
 expect(getComputedStyle(q('#zoomIn')).userSelect==='none'&&getComputedStyle(q('#zoomOut')).userSelect==='none','Rapid zoom clicks cannot select text');
 q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'1',bubbles:true}));
 await ready(()=>q('.rectangle.active-box')&&q('#zoomLevel').textContent!=='100%'&&q('#imageStatus').textContent.includes('Full resolution'));
 expect(q('#bigPicture').naturalWidth===1600,'Original resolution fetched on zoom');
 q('#brightness').focus();q('#brightness').dispatchEvent(new KeyboardEvent('keydown',{key:'0',bubbles:true}));
 expect(!q('.rectangle.active-box')&&q('#zoomLevel').textContent==='100%'&&q('#brightness').value==='170'&&q('#bigPicture').style.filter==='brightness(1.7)','Zero clears selected box and zoom, preserves brightness');
 q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'1',bubbles:true}));
 expect(q('#zoomLevel').textContent!=='100%','Select again after reset');
 const stage=q('#imageStage'),wrap=q('#pictureWrap');let oldTransform=stage.style.transform,wr=wrap.getBoundingClientRect();wrap.setPointerCapture=()=>{};
 wrap.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0,pointerId:5,clientX:wr.left+wr.width/2,clientY:wr.top+wr.height/2}));
 wrap.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,pointerId:5,clientX:wr.left+wr.width/2+25,clientY:wr.top+wr.height/2+20}));
 wrap.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,button:0,pointerId:5,clientX:wr.left+wr.width/2+25,clientY:wr.top+wr.height/2+20}));
 expect(stage.style.transform!==oldTransform,'Drag pans zoomed photo');
 q('#zoomFit').click();expect(q('#zoomLevel').textContent==='100%','Reset fit');
 let r=q('#overlay').getBoundingClientRect(),px=r.left+r.width*.45,py=r.top+r.height*.45;
 wrap.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0,pointerId:6,clientX:px,clientY:py}));
 wrap.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,button:0,pointerId:6,clientX:px,clientY:py}));
 expect(q('#zoomLevel').textContent!=='100%','Clicking bird box zooms');
 let clickZoom=viewZoom;wrap.dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:-100,clientX:px,clientY:py}));
 expect(viewZoom>clickZoom,'Wheel zooms');
 q('#zoomFit').click();
 q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'2',bubbles:true}));
 await ready(()=>q('#overlay .rectangle:nth-of-type(2).active-box'));
 q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'Delete',bubbles:true}));
 expect(q('#boxList').querySelectorAll('.boxrow').length===1,'Delete removes selected detection only');
 q('#zoomFit').click();
 expect(getComputedStyle(q('#overlay')).pointerEvents==='none','Right-click hits image not overlay');
 expect(q('#openOriginal').textContent.includes('Open original'),'Open original action');
 expect(q('#detailPrev').disabled,'First photo cannot go back');
 await ready(()=>getComputedStyle(q('.box-label')).visibility==='visible');
 const a=q('.box-label').getBoundingClientRect(), b=q('.rectangle').getBoundingClientRect();
 expect(a.bottom<=b.top||a.top>=b.bottom||a.right<=b.left||a.left>=b.right,'Label is outside bird box');
 q('#toggleBoxes').click();expect(q('#overlay').classList.contains('hide-boxes'),'Toggle boxes');
 q('#toggleBoxes').click();
 q('#detailNext').click();await ready(()=>q('#detailPosition').textContent==='2 / 3'&&!q('#detailNext').disabled&&!q('#save').disabled);
 expect(q('#brightness').value==='100','Next photo does not inherit brightness');
 q('#brightness').focus();q('#brightness').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));await ready(()=>q('#detailPosition').textContent==='3 / 3'&&!q('#detailPrev').disabled&&!q('#save').disabled);
 expect(q('#brightness').value==='120','Arrow from slider navigates and loads next brightness');
 expect(q('#detailNext').disabled,'Last photo cannot go forward');
 q('#checklist').focus();q('#checklist').dispatchEvent(new KeyboardEvent('keydown',{key:'PageUp',bubbles:true}));await ready(()=>q('#detailPosition').textContent==='2 / 3'&&!q('#detailNext').disabled&&!q('#save').disabled);
 expect(q('#brightness').value==='100','PageUp from checklist dropdown navigates');
 q('#brightness').value='150';q('#brightness').dispatchEvent(new Event('input',{bubbles:true}));
 expect(q('#save').getBoundingClientRect().top<innerHeight,'Save is accessible near top');
 let requestsAfterSave=[],realFetch=window.fetch;
 window.fetch=(url,...args)=>{if(String(url).startsWith('/api/photos?'))requestsAfterSave.push(q('#detail').open?q('#detailPosition').textContent:'closed');return realFetch(url,...args)};
 document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true}));
 expect(q('#save').textContent.includes('Saving')&&q('#editStatus').textContent.includes('Saving'),'Instant save feedback');
 // Repeated shortcut while in-flight must not send a duplicate PUT.
 document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true}));
 await ready(()=>q('#editStatus').textContent.includes('Save failed'));
 expect(q('#detailPosition').textContent==='2 / 3'&&q('#detail').open&&q('#brightness').value==='150','Failed save retains same photo and brightness');
 requestsAfterSave.length=0;
 document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true}));
 await ready(()=>q('#detailPosition').textContent==='3 / 3'&&!q('#save').disabled&&q('[data-photo-id="b"]').classList.contains('reviewed-card'));
 expect(!requestsAfterSave.some(v=>v==='2 / 3'),'Save advances before full gallery refresh');
 expect(new URLSearchParams(location.search).get('photo')==='c','Save advances immediately');
 expect(q('[data-photo-id="b"] img').style.filter==='brightness(1.5)','Saved brightness immediately applies to thumbnail');
 q('#detail [data-close]').click();await ready(()=>!q('#detail').open);
 expect(q('#confirmSelected').textContent.includes('(1)'),'Bulk eligibility still excludes blur');
 q('#confirmSelected').click();
 await ready(()=>q('#grid .card').classList.contains('reviewed-card')&&q('#confirmSelected').disabled);
 expect(q('[data-photo-id="c"] .photo-check').checked,'Blurred selection preserved, not confirmed');
 q('[data-photo-id="c"]').click();await ready(()=>q('#detail').open&&q('#detailPosition').textContent==='3 / 3'&&!q('#save').disabled);
 document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',ctrlKey:true,bubbles:true}));
 await ready(()=>!q('#detail').open&&q('[data-photo-id="c"]').classList.contains('reviewed-card')&&!new URLSearchParams(location.search).get('photo'));
 expect(!new URLSearchParams(location.search).get('photo'),'Final save closes detail');
 document.body.setAttribute('data-ui-test','passed');
 }catch(e){document.body.setAttribute('data-ui-test','failed:'+e.message)}
});
'''
class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/fixture/group-update':
            self.server.groups['S1'].update(identified=2,seen=[DOVE,RED],missing=[BARBET])
            return self.send(b'{}','application/json')
        if path=='/':
            payload=(STATIC/'index.html').read_text(encoding='utf-8').replace('</body>','<script>'+SCRIPT+'</script></body>').encode()
            return self.send(payload,'text/html; charset=utf-8')
        if path.startswith('/assets/'):
            name=path.split('/')[-1]
            return self.send((STATIC/name).read_bytes(),'application/javascript; charset=utf-8' if name.endswith('.js') else 'text/css; charset=utf-8')
        if path.startswith('/api/image/'):
            return self.send(PICTURE,'image/svg+xml')
        if path.startswith('/api/original/'):
            self.server.original_requests.append(path)
            return self.send(ORIGINAL,'image/svg+xml')
        if path=='/api/status':
            data={'role':'guest' if self.server.family else 'owner','family_all':self.server.family,'jobs':{},'scan':{'state':'idle'},'roots':[{'id':1,'label':'Fixture'}]}
        elif path=='/api/folders':
            data=[{'root':1,'folder':'Bird/2026-06-21','count':len(self.server.rows)}]
        elif path=='/api/photos':
            data={'items':self.server.rows,'groups':self.server.groups,'more':False}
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
        if self.path.endswith('/b') and sum(path.endswith('/b') for path,data in self.server.saves)==1:
            return self.send(json.dumps({'detail':'Synthetic transient error'}).encode(),'application/json',status=503)
        row=next(r for r in self.server.rows if r['id']==self.path.rsplit('/',1)[1])
        row.update(reviewed=1,reviewable=False,revision=1,result_version='v2',boxes=body['boxes'],brightness=body.get('brightness',row['brightness']))
        self.send(json.dumps(self.detail(row)).encode(),'application/json')
    def do_POST(self):
        body=self.read_body()
        if self.path=='/api/photos/trash':
            self.server.trashes.append(body)
            if len(self.server.trashes)==1:
                return self.send(json.dumps({'moved':[],'skipped':[{'id':'a','reason':'Synthetic rejection'}]}).encode(),'application/json')
            moved=[row['id'] for row in self.server.rows if row['id'] in body['ids']]
            self.server.rows=[row for row in self.server.rows if row['id'] not in moved]
            return self.send(json.dumps({'moved':moved,'skipped':[]}).encode(),'application/json')
        self.server.confirmations.append((self.path,body))
        confirmed=[]
        for row in self.server.rows:
            if row['id'] in body.get('ids',[]) and row['reviewable']:
                row.update(reviewed=1,reviewable=False,revision=1,result_version='v2')
                confirmed.append(row['id'])
        self.send(json.dumps({'confirmed':confirmed,'skipped':[]}).encode(),'application/json')
    def send(self,payload,kind,status=200):
        self.send_response(status)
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
            for size,query in [('1365,768',''),('390,844',''),('1365,768','?root=1&folder=Bird%2F2026-06-21&page=1&min_birds=1&names=full&photo=a'),('1365,768','?root=1&folder=Bird%2F2026-06-21&family_test=1'),('1365,768','?root=1&folder=Bird%2F2026-06-21&trash_test=1'),('1365,768','?root=1&folder=Bird%2F2026-06-21&group_test=1')]:
                with self.subTest(size=size,query=query),tempfile.TemporaryDirectory(prefix='bird-ui-') as profile:
                    server.rows=copy.deepcopy(ROWS)
                    if 'group_test=1' in query:server.rows.append({**copy.deepcopy(PHOTO),'id':'d','captured':'2026-06-21 09:00:00'})
                    server.groups=copy.deepcopy(GROUPS)
                    server.saves=[]
                    server.confirmations=[]
                    server.trashes=[]
                    server.original_requests=[]
                    server.family='family_test=1' in query
                    r=subprocess.run([os.environ['BIRD_TEST_BROWSER'],'--headless=new','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=7000','--dump-dom',f'http://127.0.0.1:{server.server_port}/{query}'],capture_output=True,timeout=45)
                    html=r.stdout.decode('utf-8',errors='replace')
                    self.assertTrue('data-ui-test="passed"' in html, (html.split('data-ui-test="',1)[1].split('"',1)[0] if 'data-ui-test="' in html else (r.stderr.decode(errors='replace') or 'Browser did not emit a DOM')))
                    if not query:
                        self.assertEqual(len(server.saves),3)
                        self.assertEqual([row[0] for row in server.saves],['/api/photo/b','/api/photo/b','/api/photo/c'])
                        self.assertEqual(server.saves[0][1]['result_version'],'v1')
                        self.assertEqual(server.saves[0][1]['revision'],0)
                        self.assertEqual(server.saves[0][1]['brightness'],1.5)
                        self.assertEqual(server.saves[1][1]['brightness'],1.5)
                        self.assertEqual(server.saves[2][1]['brightness'],1.2)
                        self.assertEqual(server.confirmations,[('/api/photos/confirm',{'ids':['a'],'versions':{'a':'v1'}})])
                        self.assertNotIn('shared',server.saves[0][1])
                        self.assertEqual(server.original_requests,['/api/original/a'])
                    else:
                        self.assertEqual(server.original_requests,[])
                        self.assertEqual(server.saves,[])
                    self.assertEqual(server.trashes,[{'ids':[id],'confirm':'MOVE SELECTED TO TRASH'} for id in ['a','a','b','c']] if 'trash_test=1' in query else [])
        finally:
            server.shutdown()
            server.server_close()
