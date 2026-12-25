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
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

STATIC = Path(__file__).resolve().parents[1] / 'static'
PHOTO = {'id':'a','captured':'2026-06-21 15:25:29','reviewed':0,'shared':0,'model':'fixture','blur_suggested':False,'job_state':'done','reviewable':True,'result_version':'v1','revision':0,'checklist_id':'S1','brightness':1.4,
         'boxes':[{'code':'blabul1','name':'紅嘴黑鵯','english':'Black Bulbul','short':'紅嘴','sci':'Hypsipetes leucocephalus','box':[.3,.25,.3,.4],'detection':.99,'score':.7,'candidates':[{'code':'blabul1','name':'紅嘴黑鵯','short':'紅嘴','score':.7,'in_checklist':True,'global_rank':2},{'code':'dollarb1','name':'佛法僧','short':'佛法僧','score':.8,'in_checklist':False,'global_rank':1},{'code':'otherbird','name':'Lower outsider','score':.6,'in_checklist':False,'global_rank':3},{'code':'listed2','name':'Listed alternative','score':.5,'in_checklist':True} ]},{'code':'blabul1','name':'紅嘴黑鵯','short':'紅嘴','box':[.72,.15,.15,.2],'detection':.95,'candidates':[]} ]}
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
 const restoring=new URLSearchParams(location.search).get('photo')==='a',familyTest=new URLSearchParams(location.search).get('family_test')==='1',trashTest=new URLSearchParams(location.search).get('trash_test')==='1',groupTest=new URLSearchParams(location.search).get('group_test')==='1',manualTest=new URLSearchParams(location.search).get('manual_test')==='1',normalIdTest=new URLSearchParams(location.search).get('normal_id_test')==='1';
 window.confirm=()=>true; // exercise explicitly synthetic actions only
 try{
 if(new URLSearchParams(location.search).get('scroll_test')==='1'){
  await ready(()=>q('#grid .card'));q('[data-photo-id="a"]').click();await ready(()=>q('#detail').open&&q('#boxList').querySelectorAll('.boxrow').length===12);
  const dialog=q('#detail'),panel=q('.detail-info'),mobile=innerWidth<=760||innerHeight<=420;
  const scroll=mobile?dialog:panel,other=mobile?panel:dialog;
  expect(getComputedStyle(document.documentElement).overflowY==='hidden','Background scroll must be locked while modal is open');
  expect(scroll.scrollHeight>scroll.clientHeight+5,'Long list scrolls in the designated region');
  expect(other.scrollHeight<=other.clientHeight+2,'No nested overflow: '+other.scrollHeight+' vs '+other.clientHeight);
  const first=scroll.scrollHeight;scroll.scrollTop=first;
  while(boxes.length>1){let rows=q('#boxList').querySelectorAll('.boxrow');rows[rows.length-1].querySelector('.box-actions button:last-child').click()}
  await pause();expect(q('#boxList').querySelectorAll('.boxrow').length===1,'Actual remaining box count');
  expect(q('#detailContext').firstElementChild.textContent.startsWith('1 '),'Visible box count updated');
  expect(scroll.scrollHeight<first-50,'Removing boxes shrinks scroll range');
  expect(scroll.scrollTop<=Math.max(0,scroll.scrollHeight-scroll.clientHeight)+1,'Scroll position clamped');
  if(!mobile){expect(scroll.scrollHeight<=scroll.clientHeight+2,'Short list no longer scrolls');let rect=q('#pictureWrap').getBoundingClientRect();expect(rect.bottom<=dialog.getBoundingClientRect().bottom,'Photo fits within dialog even with wrapped toolbar');expect(Math.abs(rect.width/rect.height-4/3)<.02,'Photo and overlay keep exact aspect ratio')}
  expect(other.scrollHeight<=other.clientHeight+2,'No nested scrolling after removal');
  document.body.setAttribute('data-ui-test','passed');return;
 }
 if(normalIdTest){
  await ready(()=>q('#grid .card'));q('[data-photo-id="a"]').click();await ready(()=>q('#detail').open&&!q('#requeue').disabled);
  q('#requeue').click();await ready(()=>q('#identifyStatus').textContent.includes('Queued'));
  expect(q('#save').disabled&&q('#requeue').disabled&&!q('#detailNext').disabled,'Ordinary queued job locks editing but navigation remains');
  document.body.setAttribute('data-ui-test','passed');return;
 }
 if(manualTest){
  await ready(()=>q('#grid .card'));q('[data-photo-id="a"]').click();await ready(()=>q('#detail').open&&!q('#save').disabled);
  q('#brightness').value='180';q('#brightness').dispatchEvent(new Event('input',{bubbles:true}));expect(!q('#saveBrightness').disabled,'Independent brightness action enabled');
  q('#saveBrightness').click();expect(q('#saveBrightness').disabled,'Brightness duplicate submission blocked');
  q('#brightness').dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
  await ready(()=>current.id==='b'&&!q('#detailPrev').disabled);
  expect(q('#brightness').value==='100','Brightness request did not carry to next photo');
  await ready(()=>q('[data-photo-id="a"] img').style.filter==='brightness(1.8)');
  expect(!q('[data-photo-id="a"]').classList.contains('reviewed-card'),'Brightness save does not confirm photo');
  q('#detailPrev').click();await ready(()=>current.id==='a'&&!q('#save').disabled);
  expect(q('#brightness').value==='180','Returning loads independently saved brightness');
 q('#brightness').value='185';q('#brightness').dispatchEvent(new Event('input',{bubbles:true}));q('#brightness').dispatchEvent(new Event('change',{bubbles:true}));await ready(()=>q('[data-photo-id="a"] img').style.filter==='brightness(1.85)'&&!brightnessSaving());
  // Remove two automatic detections and draw two distinct normalized manual boxes.
  q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'1',bubbles:true}));q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'Delete',bubbles:true}));
  q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'1',bubbles:true}));q('#detail').dispatchEvent(new KeyboardEvent('keydown',{key:'Delete',bubbles:true}));
  expect(boxes.length===0,'Automatic boxes removed');
  q('#zoomFit').click();
  const drawBox=(x1,y1,x2,y2)=>{q('#draw').click();let over=q('#overlay'),r=over.getBoundingClientRect();over.setPointerCapture=()=>{};
   over.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0,pointerId:11,clientX:r.left+r.width*x1,clientY:r.top+r.height*y1}));
   over.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,button:0,pointerId:11,clientX:r.left+r.width*x2,clientY:r.top+r.height*y2}))};
  drawBox(.1,.15,.35,.45);drawBox(.6,.2,.85,.5);
  expect(boxes.length===2&&boxes.every(b=>!b.code),'Two Unknown manual boxes');
  let prior=JSON.stringify(boxes.map(b=>b.box));q('#checklist').value='S2';q('#checklist').dispatchEvent(new Event('change',{bubbles:true}));
  let manual=q('.boxrow .manual-choices');expect(manual&&manual.textContent.includes('五色')&&manual.textContent.includes('珠頸')&&!manual.textContent.includes('紅嘴'),'Selected checklist species choices');
  let pick=[...manual.querySelectorAll('.candidate-choice')].find(n=>n.querySelector('a')?.href.endsWith('/species/taibar1'));
  expect(pick&&!pick.querySelector('small'),'Manual checklist choice has no fabricated score');pick.querySelector('button').click();
  expect(boxes[0].code==='taibar1'&&boxes[0].manual_choice===true&&boxes[0].score==null&&!boxes[1].code,'Manual code explicitly chosen, other Unknown retained');
  q('#brightness').value='190';q('#brightness').dispatchEvent(new Event('input',{bubbles:true}));await ready(()=>!originalRequest);let src=q('#bigPicture').src;q('#requeue').click();q('#requeue').click();
  await ready(()=>q('#identifyStatus').textContent.includes('Queued')&&!identifyBusy);
  expect(q('#save').disabled&&q('#requeue').disabled&&!q('#detailNext').disabled,'Manual queued job locks edit/save, not navigation');
  expect([...q('#boxList').querySelectorAll('.box-identify-state')].map(n=>n.textContent).join(',')==='Kept,Queued','Per-box queued status distinguishes kept species');
  expect(JSON.stringify(boxes.map(b=>b.box))===prior,'Manual queue preserves geometry '+JSON.stringify(boxes.map(b=>b.box))+' vs '+prior);expect(q('#bigPicture').src===src,'Manual queue preserves image');
  q('#detailNext').click();await ready(()=>current.id==='b'&&!q('#detailPrev').disabled);
  q('#detailPrev').click();await ready(()=>current.id==='a'&&q('#identifyStatus').textContent.includes('Queued'));
  expect(q('#requeue').disabled,'Pending manual job restored when navigating back');
  await fetch('/fixture/job-running');await pollDetailJob(true);
  expect(q('#identifyStatus').textContent.includes('Identifying')&&q('#boxList').textContent.includes('Identifying'),'Running status updates per box');
  src=q('#bigPicture').src;await fetch('/fixture/job-done');await pollDetailJob(true);
  expect(q('#identifyStatus').textContent.includes('Identification complete')&&!q('#save').disabled&&!q('#requeue').disabled,'Completed result unlocks review');
  expect(JSON.stringify(boxes.map(b=>b.box))===prior&&boxes[0].code==='taibar1'&&boxes[1].code==='spodov','Result retains geometry and manually selected species');
  expect(q('#bigPicture').src===src&&!current.reviewed,'Result replaces box list without image flash or confirming');
  q('#requeue').click();expect(q('#editStatus').textContent.includes('No unknown'),'No-op identify with all species known');
  document.body.setAttribute('data-ui-test','passed');return;
 }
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
  expect(q('#editControls').hidden&&q('#openOriginal').hidden&&!q('#shared')&&q('#detailTrash').closest('#editControls').hidden&&q('#saveBrightness').hidden,'Family no write or original controls');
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
        if path=='/fixture/job-running':
            row=next(r for r in self.server.rows if r['id']=='a')
            row.update(job_state='running',job={'state':'running','manual':True})
            return self.send(b'{}','application/json')
        if path=='/fixture/job-done':
            row=next(r for r in self.server.rows if r['id']=='a')
            row['boxes'][1].update(**DOVE,score=.7,uncertain=False)
            row.update(job_state='done',job={'state':'done','manual':True},result_version='v3')
            return self.send(b'{}','application/json')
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
            data={'role':'guest' if self.server.family else 'owner','family_all':self.server.family,'jobs':{state:sum(r.get('job_state')==state for r in self.server.rows) for state in ('pending','running','done','failed')},'scan':{'state':'idle'},'roots':[{'id':1,'label':'Fixture'}]}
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
        checklist=row.get('checklist') or row.get('checklist_id') or 'S1'
        return {**row,'width':800,'height':600,'context':{'basis':'checklist','checklist':{'id':checklist},'candidates':self.server.groups.get(checklist,{}).get('species',[]),'matches':[{'id':'S1','date':'2026-06-21','time':'06:10:00','location':'Fixture park'},{'id':'S2','date':'2026-06-21','time':'08:15:00','location':'Fixture trail'}],'checklist_species':{key:value['species'] for key,value in self.server.groups.items()}},'archive_links':[{'status':'matched','checklists':[CHECK]}]}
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
    def do_PATCH(self):
        body=self.read_body()
        self.server.brightness_saves.append((self.path,body))
        time.sleep(.05)
        photo=self.path.split('/')[-2]
        row=next(r for r in self.server.rows if r['id']==photo)
        row['brightness']=body['brightness']
        return self.send(json.dumps({'brightness':row['brightness']}).encode(),'application/json')
    def do_POST(self):
        body=self.read_body()
        if self.path=='/api/jobs':
            self.server.normal_jobs.append(body)
            row=next(r for r in self.server.rows if r['id']==body['ids'][0])
            row.update(job_state='pending',job={'state':'pending','manual':False})
            return self.send(b'{"queued":1}','application/json')
        if self.path.endswith('/identify-boxes'):
            self.server.manual_jobs.append((self.path,copy.deepcopy(body)))
            self.server.manual_brightness=next(r for r in self.server.rows if r['id']==self.path.split('/')[-2])['brightness']
            row=next(r for r in self.server.rows if r['id']==self.path.split('/')[-2])
            row.update(boxes=body['boxes'],checklist=body['checklist'],job_state='pending',job={'state':'pending','manual':True},revision=1,result_version='v2',reviewed=0,reviewable=False)
            return self.send(json.dumps(self.detail(row)).encode(),'application/json')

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
    def test_scroll_shrinks(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),FixtureHandler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            for size in ('1365,768','390,844'):
                with self.subTest(size=size),tempfile.TemporaryDirectory(prefix='bird-ui-scroll-') as profile:
                    server.rows=copy.deepcopy(ROWS);server.rows[0]['boxes']=copy.deepcopy(PHOTO['boxes'])*6
                    server.groups=copy.deepcopy(GROUPS);server.saves=[];server.confirmations=[];server.trashes=[];server.manual_jobs=[];server.normal_jobs=[];server.brightness_saves=[];server.original_requests=[];server.family=False
                    r=subprocess.run([os.environ['BIRD_TEST_BROWSER'],'--headless=new','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=15000','--dump-dom',f'http://127.0.0.1:{server.server_port}/?scroll_test=1'],capture_output=True,timeout=45)
                    html=r.stdout.decode('utf-8',errors='replace')
                    self.assertTrue('data-ui-test="passed"' in html,html.split('data-ui-test="',1)[1].split('"',1)[0] if 'data-ui-test="' in html else r.stderr.decode(errors='replace'))
        finally:server.shutdown();server.server_close()

    def test_gallery_and_detail(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),FixtureHandler)
        t=threading.Thread(target=server.serve_forever,daemon=True)
        t.start()
        try:
            for size,query in [('1365,768',''),('390,844',''),('1365,768','?root=1&folder=Bird%2F2026-06-21&page=1&min_birds=1&names=full&photo=a'),('1365,768','?root=1&folder=Bird%2F2026-06-21&family_test=1'),('1365,768','?root=1&folder=Bird%2F2026-06-21&trash_test=1'),('1365,768','?root=1&folder=Bird%2F2026-06-21&group_test=1'),('1365,768','?root=1&folder=Bird%2F2026-06-21&manual_test=1'),('390,844','?root=1&folder=Bird%2F2026-06-21&manual_test=1'),('1365,768','?root=1&folder=Bird%2F2026-06-21&normal_id_test=1')]:
                with self.subTest(size=size,query=query),tempfile.TemporaryDirectory(prefix='bird-ui-') as profile:
                    server.rows=copy.deepcopy(ROWS)
                    if 'group_test=1' in query:server.rows.append({**copy.deepcopy(PHOTO),'id':'d','captured':'2026-06-21 09:00:00'})
                    server.groups=copy.deepcopy(GROUPS)
                    server.saves=[]
                    server.confirmations=[]
                    server.trashes=[]
                    server.manual_jobs=[]
                    server.normal_jobs=[]
                    server.brightness_saves=[]
                    server.original_requests=[]
                    server.family='family_test=1' in query
                    r=subprocess.run([os.environ['BIRD_TEST_BROWSER'],'--headless=new','--disable-gpu','--disable-extensions','--no-first-run','--no-default-browser-check','--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=15000','--dump-dom',f'http://127.0.0.1:{server.server_port}/{query}'],capture_output=True,timeout=45)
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
                        if 'manual_test=1' not in query:self.assertEqual(server.original_requests,[])
                        self.assertEqual(server.saves,[])
                    if 'manual_test=1' in query:
                        self.assertEqual(server.brightness_saves,[('/api/photo/a/brightness',{'brightness':1.8}),('/api/photo/a/brightness',{'brightness':1.85}),('/api/photo/a/brightness',{'brightness':1.9})])
                        self.assertEqual(server.manual_brightness,1.9)
                        self.assertEqual(len(server.manual_jobs),1)
                        path,body=server.manual_jobs[0]
                        self.assertEqual(path,'/api/photo/a/identify-boxes')
                        self.assertEqual(body['checklist'],'S2')
                        self.assertEqual(body['revision'],0)
                        self.assertEqual(body['result_version'],'v1')
                        self.assertEqual(len(body['boxes']),2)
                        self.assertEqual(body['boxes'][0]['code'],'taibar1')
                        self.assertIsNone(body['boxes'][1]['code'])
                    else:
                        self.assertEqual(server.manual_jobs,[])
                        self.assertEqual(server.brightness_saves,[])
                    self.assertEqual(server.normal_jobs,[{'ids':['a'],'all_pending':False}] if 'normal_id_test=1' in query else [])
                    self.assertEqual(server.trashes,[{'ids':[id],'confirm':'MOVE SELECTED TO TRASH'} for id in ['a','a','b','c']] if 'trash_test=1' in query else [])
        finally:
            server.shutdown()
            server.server_close()
