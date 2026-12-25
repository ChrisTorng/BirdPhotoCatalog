'use strict';
const uiLang=localStorage.getItem('bird-ui-language')||'en';
const translations={"鳥照圖庫": "Bird Photo Catalog", "中文簡稱":"Chinese (short)", "中文全名":"Chinese (full)", "eBird 鳥單":"eBird checklist", "載入中": "Loading", "管理員登入": "Admin sign in", "管理": "Manage", "資料夾": "Folders", "全部": "All", "全部照片": "All photos", "設定所選資料夾": "Folder settings", "重新掃描磁碟": "Rescan", "起日": "From", "迄日": "To", "地點": "Location", "鳥種代碼（多選，逗號分隔）": "Species (comma-separated codes)", "組合": "Match", "任一鳥種": "Any species", "同圖皆有": "All in same photo", "科": "Family", "屬": "Genus", "最少鳥數": "Min. birds", "有未辨識鳥": "Unknown birds", "待確認": "Unreviewed", "搜尋": "Search", "清除": "Clear", "輸入中文簡稱、鳥名、學名查代碼": "Search bird name or code", "辨識本頁": "Identify page", "辨識所有未處理": "Identify all pending", "上一頁": "Previous", "下一頁": "Next", "管理設定": "Settings", "關閉": "Close", "照片來源（伺服器的資料夾）": "Photo sources (server folders)", "顯示名稱": "Display name", "加入": "Add", "原始照片唯讀；掃描會計算 SHA-256 並建立縮圖。只選擇想管理的資料夾。": "Originals are read-only. Scanning computes SHA-256 and creates a thumbnail index. Select only the folders you want to manage.", "eBird 資料": "eBird data", "下載我的 eBird 資料": "Download My eBird Data", "下載繁中官方分類名錄": "Download Chinese taxonomy", "個人資料 CSV / ZIP": "Personal data CSV / ZIP", "匯入": "Import", "分類名錄 CSV": "Taxonomy CSV", "地點簡稱": "Location aliases", "資料夾內地點簡稱": "Folder location alias", "儲存對應": "Save alias", "照片": "Photo", "畫新鳥框": "Draw bird box", "鳥單": "Checklist", "允許家人瀏覽這張照片": "Share this photo with family", "確認並儲存": "Confirm & save", "重新辨識": "Identify again", "資料夾辨識範圍": "Folder identification scope", "自動配對": "Automatic matching", "已知鳥種代碼（逗號分隔）": "Known species codes (comma-separated)", "這些是優先候選，不會把鳥單內容當成照片中必然存在的鳥。": "These are preferred candidates, not proof that a species appears in a photo.", "儲存": "Save", "圖片離線": "Image unavailable", "未辨識": "Unknown", "管理員 · 掃描 ": "Admin · Scan ", " · 待辨識 ": " · Pending ", " / 進行 ": " / Running ", " / 完成 ": " / Done ", " / 失敗 ": " / Failed ", "登出": "Sign out", "家人瀏覽 · 僅分享照片": "Family view · Shared photos only", "第 ": "Page ", " 頁 · ": " · ", " 張": " photos", "沒有符合條件的照片。請加入資料夾並掃描。": "No matching photos. Add and scan a folder.", "目前沒有分享的照片。": "No photos have been shared.", "未偵測到鳥": "No birds detected", "尚未辨識": "Not identified", "未知日期": "Unknown date", " 隻": " birds", " · 已確認": " · Reviewed", " · 待確認": " · Unreviewed", "全部 / 自動": "All / Auto", "照片 · ": "Photo · ", " 個偵測／人工鳥框": " detected/manual bird boxes", "模型：": "Model: ", "候選依據：": "Candidate scope: ", "資料夾鳥種": "Folder species", "全球模型": "Global classifier", "未指定": "Unassigned", "鳥單外建議：": "Outside-list suggestion: ", " · 差 ": " · gap ", "自動配對／尚未指定": "Auto match / unassigned", "偵測分數 ": "Detection score ", " · 相似度 ": " · Similarity ", "人工標註": "Manual box", "輸入鳥名／代碼查詢後選取": "Search species name or code", "移除框": "Remove box", "輸入伺服器顯示的管理員金鑰": "Enter the admin token shown on the server", "不是管理員金鑰": "Not an admin token", "掃描已啟動；大型目錄請稍候": "Scan started. Large libraries may take a while.", "已開始掃描": "Scan started", "請選擇檔案": "Select a file", "匯入中…": "Importing…", "匯入完成 ": "Imported ", "地點簡稱已儲存": "Location alias saved", "資料夾候選已儲存": "Folder scope saved", "排入 ": "Queued ", " 張照片。請啟動 GPU 工作程式。": " photos. Start the GPU worker.", "已確認儲存": "Review saved", "在圖片上拖曳畫框": "Drag on the photo to draw a box", "鳥名全稱": "Full bird names"};
const t=s=>uiLang==='en'?(translations[s]??s):s;
document.documentElement.lang=uiLang==='en'?'en':'zh-Hant';
if(uiLang==='en'){
 document.title=t(document.title);
 let walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
 while(n=walker.nextNode()){let x=n.nodeValue.trim();if(translations[x])n.nodeValue=n.nodeValue.replace(x,translations[x])}
 for(let field of document.querySelectorAll('[placeholder]'))field.placeholder=t(field.placeholder);
}

const $=s=>document.querySelector(s), el=(tag,text,cls)=>{let e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
document.querySelector('#uiLanguage').value=uiLang;
document.querySelector('#uiLanguage').onchange=e=>{localStorage.setItem('bird-ui-language',e.target.value);location.reload()};
let selected=new Set(),seenSuggestions=new Set(),autoSelected=new Set(),selectionInfo=new Map();
const bi=(en,zh)=>uiLang==="en"?en:zh;
let token=sessionStorage.getItem('bird-owner')||'',owner=false,familyAll=false,root=null,folder='',page=0,more=false,visible=[],visibleGroups={},current=null,boxes=[],locations=[],albumVersion=0,timer,draw=false,dragStart=null,detailBusy=false,showBoxes=true,detailSnapshot='',geometrySnapshot='',identifyBusy=false,detailPollBusy=false,galleryPending=false,detailSequence=0,activeImageId='',initializing=true,saveBusy=false,activeBox=-1,viewZoom=1,viewX=0,viewY=0,brightnessValue=100,originalImage=null,originalRequest=null;
const bootParams=new URLSearchParams(location.search),detailCache=new Map(),imageCache=new Map(),brightnessRequests=new Map(),brightnessNotices=new Map();
let appliedFilters=new URLSearchParams();
const stripSeconds=s=>String(s||'').replace(/(\d{1,2}:\d{2}):\d{2}(?:\.\d+)?/g,'$1');
const message=(t)=>{let n=$('#toast');n.textContent=t;n.style.display='block';clearTimeout(timer);timer=setTimeout(()=>n.style.display='none',6000)};
async function api(path,opts={}){let headers={...opts.headers};if(token)headers.Authorization='Bearer '+token;if(opts.json){headers['Content-Type']='application/json';opts.body=JSON.stringify(opts.json)}let r=await fetch(path,{...opts,headers});if(!r.ok){let x;try{x=(await r.json()).detail}catch{}throw Error(typeof x==='string'?x:'HTTP '+r.status)}return r.json()}
function run(fn){return async e=>{try{await fn(e)}catch(err){message(err.message)}}}
const observer=new IntersectionObserver(entries=>{for(let e of entries)if(e.isIntersecting){observer.unobserve(e.target);loadImage(e.target,e.target.dataset.id,400)}},{rootMargin:'250px'});
async function loadImage(img,id,size){img.dataset.id=id;try{let r=await fetch('/api/image/'+id+'?size='+size,{headers:token?{Authorization:'Bearer '+token}:{}});if(!r.ok)throw Error(t('圖片離線'));let u=URL.createObjectURL(await r.blob());if(!img.isConnected||img.dataset.id!==id){URL.revokeObjectURL(u);return}if(img.dataset.url)URL.revokeObjectURL(img.dataset.url);img.dataset.url=u;img.src=u}catch(e){img.alt=e.message}}
function names(b){if(!b.code&&!b.name)return t('未辨識');let pick=$('#birdNames').value;return (pick==='en'?b.english:pick==='full'?b.name:b.short)||b.name||t('未辨識')}
function externalLink(text,url){let a=el('a',text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
function checklistURL(id){return /^S[0-9]+$/.test(id||'')?'https://ebird.org/atlastw/checklist/'+id:null}
function speciesLink(b,label){return /^[a-z0-9]+$/i.test(b.code||'')?externalLink(label,'https://ebird.org/species/'+encodeURIComponent(b.code)):el('span',label)}
function checklistRange(start,end){if(!start)return stripSeconds(end||'?');if(!end)return stripSeconds(start);return stripSeconds(start+' – '+(start.slice(0,10)===end.slice(0,10)?end.slice(11):end))}
function checklistLine(x){let line=el('p',undefined,'checklist-link'),links=el('span',undefined,'checklist-location');let url=checklistURL(x.id);links.append(url?externalLink(x.location||x.id,url):el('span',x.location||x.id));if(x.location_type==='hotspot'&&/^L[0-9]+$/.test(x.location_id||'')){links.append(document.createTextNode(' · '),externalLink(bi('Location','鳥點'),'https://ebird.org/hotspot/'+x.location_id))}line.append(links);let range=x.start?checklistRange(x.start,x.end):stripSeconds([x.date,x.time].filter(Boolean).join(' '));if(range)line.append(el('span',range,'muted checklist-range'));return line}
function safeClear(node){node.replaceChildren()}
function button(t,fn){let b=el('button',t);b.type='button';b.addEventListener('click',run(fn));return b}
async function status(){let data=await api('/api/status');owner=data.role==='owner';familyAll=!owner&&data.family_all===true;document.querySelectorAll('.owner-only').forEach(n=>n.hidden=!owner);$('#side').hidden=!(owner||familyAll);$('#settings').hidden=!owner;$('#login').textContent=owner?t('登出'):t('管理員登入');$('#detailHint').textContent=owner?bi('← → / PgUp PgDn · 0: reset · 1–9: select bird · Del: remove box · Ctrl+Enter: save & next','← →／PageUp PageDown · 0：重設 · 1–9：選鳥框 · Del：移除框 · Ctrl+Enter：儲存並下一張'):bi('← → / PgUp PgDn · 0: reset · 1–9: zoom bird','← →／PageUp PageDown · 0：重設 · 1–9：放大鳥框');
if(owner){let jobs=data.jobs||{},scan=data.scan||{};$('#status').textContent=t('管理員 · 掃描 ')+(scan.state||'')+' '+(scan.files??'')+t(' · 待辨識 ')+(jobs.pending||0)+t(' / 進行 ')+(jobs.running||0)+t(' / 完成 ')+(jobs.done||0)+t(' / 失敗 ')+(jobs.failed||0);if(scan.state==='error')$('#status').textContent+='：'+scan.error;return data}
$('#status').textContent=familyAll?bi('Family view · Read-only','家人瀏覽 · 唯讀'):bi('Family view · Shared photos only','家人瀏覽 · 僅分享照片');return data}
async function tree(){if(!owner&&!familyAll)return;let [s,paths]=await Promise.all([api('/api/status'),api('/api/folders')]);let target=$('#tree');let openKeys=new Set([...target.querySelectorAll('details[open]')].map(n=>n.dataset.key));safeClear(target);
for(let r of s.roots){let node=el('details');node.dataset.key=r.id+':.';node.open=true;let summary=el('summary');summary.append(folderButton(r.id,'.',r.label,r.label));node.append(summary);target.append(node);
let map=new Map([['.',node]]);for(let row of paths.filter(x=>x.root===r.id)){if(row.folder==='.')continue;let parent='.',parts=row.folder.split('/');for(let part of parts){let key=parent==='.'?part:parent+'/'+part;if(!map.has(key)){let d=el('details'),sm=el('summary');let ct=paths.find(x=>x.root===r.id&&x.folder===key)?.count;d.dataset.key=r.id+':'+key;d.open=openKeys.has(d.dataset.key)||(root===r.id&&(folder===key||folder.startsWith(key+'/')));sm.append(folderButton(r.id,key,part+(ct?' ('+ct+')':''),r.label+' / '+key));d.append(sm);map.get(parent).append(d);map.set(key,d)}parent=key}}}highlightFolder()}
function folderButton(r,f,title,label){let b=button(title,()=>selectFolder(r,f,label));b.dataset.folderKey=r+':'+f;b.dataset.folderLabel=label;return b}
function highlightFolder(){for(let b of document.querySelectorAll('[data-folder-key],#all')){let active=b.id==='all'?root===null:b.dataset.folderKey===root+':'+folder;b.classList.toggle('selected',active);if(active){b.setAttribute('aria-current','true');if(b.dataset.folderLabel)$('#selection').textContent=b.dataset.folderLabel}else b.removeAttribute('aria-current')}}
function readFilters(){let p=new URLSearchParams();for(let [k,v] of new FormData($('#filters')).entries())if(v&&v!=='0'&&!(k==='match'&&v==='any'))p.set(k,v==='on'?'true':v);if(!owner){p.delete('location');p.delete('unreviewed')}return p}
function filterParams(){let p=new URLSearchParams(appliedFilters);if(!owner){p.delete('location');p.delete('unreviewed')}return p}
function persistURL(){if(initializing)return;let p=filterParams();if((owner||familyAll)&&root){p.set('root',root);p.set('folder',folder)}if(page)p.set('page',page);p.set('names',$('#birdNames').value);if($('#filterPanel').open)p.set('filters_open','1');if($('#detail').open&&current)p.set('photo',current.id);let url=location.pathname+(p.size?'?'+p:'')+location.hash;history.replaceState(null,'',url);updateFilterSummary()}
function restoreFilters(p){for(let n of $('#filters').elements){if(!n.name)continue;let value=p.get(n.name);if(value!==null){if(n.type==='checkbox')n.checked=value==='true'||value==='on'||value==='1';else n.value=value}}
if(['short','full','en'].includes(p.get('names')))$('#birdNames').value=p.get('names');
appliedFilters=readFilters();$('#filterPanel').open=p.get('filters_open')==='1';updateFilterSummary()}
function updateFilterSummary(){let count=filterParams().size;$('#filterSummary').textContent=bi('Filters','篩選')+(count?' ('+count+')':'')}
$('#filterPanel').ontoggle=()=>persistURL();
$('#gridHint').textContent=bi('Tab / arrows: move · Space: select · Enter: open','Tab／方向鍵：移動 · 空白鍵：勾選 · Enter：開啟');
$('#detailHint').textContent=bi('← → / PgUp PgDn · 0: reset · 1–9: select bird · Del: remove box · Ctrl+Enter: save & next','← →／PageUp PageDown · 0：重設 · 1–9：選鳥框 · Del：移除框 · Ctrl+Enter：儲存並下一張');
function clearSelected(){selected.clear();seenSuggestions.clear();autoSelected.clear();selectionInfo.clear()}
function setSelected(p,checked){seenSuggestions.add(p.id);autoSelected.delete(p.id);if(checked){selected.add(p.id);selectionInfo.set(p.id,p)}else{selected.delete(p.id);selectionInfo.delete(p.id)}updateTrashBar()}
async function selectFolder(r,f,label){clearSelected();root=r;folder=f;page=0;$('#selection').textContent=label;$('#folderActions').hidden=!owner||!r;highlightFolder();await gallery()}
function galleryTime(captured){if(!captured)return t('未知日期');let day=folder.split('/').at(-1);return stripSeconds(/^\d{4}-\d{2}-\d{2}$/.test(day)&&captured.startsWith(day)&&captured.length>10?captured.slice(11):captured)}
function normalizedBrightness(value){let n=Number(value);return Number.isFinite(n)&&n>=.5&&n<=2.5?n:1}
function brightnessFilter(value){let n=normalizedBrightness(value);return n===1?'none':'brightness('+n+')'}
function cardFingerprint(p){return JSON.stringify([p.boxes,p.model,p.reviewed,p.shared,p.blur_suggested,p.job_state,p.captured,p.result_version,p.reviewable,p.brightness,p.checklist_id])}
function confirmable(p){return p?.reviewable===true&&typeof p.result_version==='string'&&!p.reviewed&&!!p.model&&!p.blur_suggested&&p.boxes?.length>0&&p.boxes.every(b=>!!b.code&&!b.uncertain)&&!['pending','running','failed'].includes(p.job_state)}
function statusText(p){if(p.job_state==='pending')return bi('Queued','排隊中');if(p.job_state==='running')return bi('Identifying…','辨識中…');if(p.job_state==='failed')return bi('Failed','辨識失敗');if(p.reviewed)return bi('✓ Reviewed','✓ 已確認');if(p.model&&p.boxes?.some(b=>b.uncertain||!b.code))return bi('Uncertain · review','不確定 · 待確認');if(p.model)return bi('Unreviewed','待確認');return bi('Not identified','尚未辨識')}
function createCard(p){let card=el('article',undefined,'card');card.dataset.photoId=p.id;card.tabIndex=0;let img=el('img');img.alt=t('照片');img.dataset.id=p.id;card.append(img);
if(p.width&&p.height){img.width=p.width;img.height=p.height}
if(owner){let check=el('input');check.type='checkbox';check.tabIndex=-1;check.className='photo-check';check.setAttribute('aria-label',bi('Select photo','勾選照片'));check.onclick=e=>e.stopPropagation();check.onkeydown=e=>e.stopPropagation();check.onchange=()=>setSelected(card.photo,check.checked);card.append(check)}
let badge=el('span',undefined,'quality-badge');badge.hidden=true;card.append(badge);
let info=el('div',undefined,'info');info.append(el('strong'),el('div',undefined,'muted photo-time'),el('div',undefined,'job-state'));card.append(info);
card.onclick=run(()=>openDetail(card.photo.id));card.onkeydown=run(async e=>{
 if(e.target!==card)return;
 if(e.key==='Enter'){e.preventDefault();await openDetail(card.photo.id);return}
 if((e.key===' '||e.key==='Spacebar')&&owner){e.preventDefault();setSelected(card.photo,!selected.has(card.photo.id));return}
 if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();let cards=[...$('#grid').querySelectorAll('.card')],at=cards.indexOf(card),next;if(e.key==='ArrowLeft'||e.key==='ArrowRight')next=cards[at+(e.key==='ArrowLeft'?-1:1)];
 else{let r=card.getBoundingClientRect(),cx=r.left+r.width/2,cy=r.top+r.height/2,direction=e.key==='ArrowUp'?-1:1;let matches=cards.filter(c=>c!==card).map(c=>{let n=c.getBoundingClientRect();return {c,dy:(n.top+n.height/2-cy)*direction,dx:Math.abs(n.left+n.width/2-cx)}}).filter(v=>v.dy>5);if(matches.length){let row=Math.min(...matches.map(v=>v.dy));next=matches.filter(v=>v.dy<row+10).sort((a,b)=>a.dx-b.dx)[0]?.c}}
 next?.focus()}
});
return card}
function updateCard(card,p){let old=card.photo;card.photo=p;if(selected.has(p.id))selectionInfo.set(p.id,p);let display=folder+'|'+$('#birdNames').value+'|'+owner;if(old&&cardFingerprint(old)===cardFingerprint(p)&&card.dataset.display===display)return;card.dataset.display=display;card.querySelector('img').style.filter=brightnessFilter(p.brightness);let title=card.querySelector('strong'),time=card.querySelector('.photo-time'),st=card.querySelector('.job-state');
if(owner){let check=card.querySelector('.photo-check');check.checked=selected.has(p.id);card.classList.toggle('photo-selected',check.checked)}
let badge=card.querySelector('.quality-badge'),reason=owner?qualityReason(p):'';badge.hidden=!reason;badge.textContent=reason;badge.className='quality-badge '+(blurCandidate(p)?'blur-badge':'no-bird-badge');
let counts={};for(let b of p.boxes)counts[names(b)]=(counts[names(b)]||0)+1;let text=Object.entries(counts).map(([n,c])=>n+(c>1?' ×'+c:'')).join('、')||(p.model?t('未偵測到鳥'):t('尚未辨識'));
if(title.textContent!==text)title.textContent=text;time.textContent=galleryTime(p.captured)+' · '+p.boxes.length+t(' 隻');st.hidden=!owner;st.textContent=owner?statusText(p):'';st.className='job-state state-'+(p.reviewed?'reviewed':p.job_state||'idle');card.classList.toggle('reviewed-card',!!p.reviewed);card.setAttribute('aria-label',[text,time.textContent,st.textContent].filter(Boolean).join(' · '));
if(old&&cardFingerprint(old)!==cardFingerprint(p))detailCache.delete(p.id)
}
function groupTime(g){let start=stripSeconds(g.time),date=g.date||'',day=folder.split('/').at(-1),prefix=date&&date!==day?date+' ':'';
if(!start)return prefix.trim();let m=/^(\d{1,2}):(\d{2})/.exec(start),duration=Number(g.duration);
if(!m||!Number.isFinite(duration)||duration<=0)return prefix+start;
let mins=Number(m[1])*60+Number(m[2])+Math.round(duration),days=Math.floor(mins/1440),end=String(Math.floor((mins%1440)/60)).padStart(2,'0')+':'+String(mins%60).padStart(2,'0');
let endDate='';if(days&&/^\d{4}-\d{2}-\d{2}$/.test(date)){let d=new Date(date+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+days);endDate=d.toISOString().slice(0,10)+' '}
return prefix+start+' – '+endDate+end}
function joinedSpecies(list){return [...new Set((list||[]).map(names).filter(x=>x&&x!==t('未辨識')))].join('、')}
function updateGroupHeader(node,run,groups){let first=run.items[0],last=run.items.at(-1),g=run.id?groups[run.id]:null;
let signature=JSON.stringify([g,first.captured,last.captured,$('#birdNames').value,folder]);if(node.dataset.signature===signature)return;node.dataset.signature=signature;safeClear(node);
let title=el('strong',undefined,'group-title'),species=el('span',undefined,'group-species');
if(g){let time=groupTime(g),link=checklistURL(g.id||run.id);if(time)title.append(el('span',time,'group-time'));title.append(link?externalLink(g.location||run.id,link):el('span',g.location||run.id));
let recognized=Number(g.identified)>0;if(recognized){let seen=joinedSpecies(g.seen),missing=joinedSpecies(g.missing);if(seen)species.append(document.createTextNode(seen));if(missing)species.append(el('span',(seen?' ':'')+'('+missing+')','group-missing'))}else species.textContent=joinedSpecies(g.species)}
else if(run.id){let link=checklistURL(run.id);title.append(link?externalLink(run.id,link):el('span',run.id))}
else{let start=galleryTime(first.captured),end=galleryTime(last.captured);title.append(el('span',start+(end!==start?' – '+end:''),'group-time'),el('span',bi('No matching checklist','未配對鳥單')))}
node.append(title);if(species.textContent)node.append(species)}
function checklistRuns(rows){let runs=[];for(let p of rows){let id=typeof p.checklist_id==='string'&&p.checklist_id?p.checklist_id:null,key=id?'checklist:'+id:'unmatched:'+(p.captured||'').slice(0,10),run=runs.at(-1);
if(!run||run.key!==key){run={id,key,items:[]};runs.push(run)}run.items.push(p)}return runs}
function reconcileGrid(rows,groups=visibleGroups){let grid=$('#grid'),cards=new Map([...grid.querySelectorAll('.card')].map(n=>[n.dataset.photoId,n])),headers=new Map([...grid.querySelectorAll('.checklist-group')].map(n=>[n.dataset.groupKey,n])),keep=new Set(rows.map(p=>p.id));let focused=document.activeElement?.closest?.('.card')?.dataset.photoId;
for(let [id,card] of cards)if(!keep.has(id)||!!card.querySelector('.photo-check')!==owner){let img=card.querySelector('img');observer.unobserve(img);if(img.dataset.url)URL.revokeObjectURL(img.dataset.url);detailCache.delete(id);card.remove();cards.delete(id)}
grid.querySelector('.empty-grid')?.remove();let desired=[],usedHeaders=new Set(),newImages=[];
function addCard(p){let card=cards.get(p.id),fresh=!card;if(fresh){card=createCard(p);cards.set(p.id,card);newImages.push(card.querySelector('img'))}updateCard(card,p);desired.push(card)}
if(owner){for(let run of checklistRuns(rows)){let key=run.key+'@'+run.items[0].id,node=headers.get(key);if(!node){node=el('div',undefined,'checklist-group');node.dataset.groupKey=key}updateGroupHeader(node,run,groups);usedHeaders.add(key);desired.push(node);run.items.forEach(addCard)}}else rows.forEach(addCard);
for(let [key,node] of headers)if(!usedHeaders.has(key))node.remove();
for(let [i,node] of desired.entries())if(grid.children[i]!==node)grid.insertBefore(node,grid.children[i]||null);
for(let img of newImages)observer.observe(img);
if(!rows.length)grid.append(el('p',owner?t('沒有符合條件的照片。請加入資料夾並掃描。'):t('目前沒有分享的照片。'),'muted empty-grid'));
if(focused&&document.activeElement?.dataset.photoId!==focused)cards.get(focused)?.focus({preventScroll:true})
}
async function gallery({poll=false}={}){if(poll&&galleryPending)return;let version=++albumVersion;galleryPending=true;let params=filterParams();if(root&&(owner||familyAll)){params.set('root',root);params.set('folder',folder)}params.set('page',page);
try{let data=await api('/api/photos?'+params);if(version!==albumVersion)return;let oldCurrent=visible.find(p=>p.id===current?.id);visible=data.items;more=data.more;visibleGroups=owner&&data.groups&&typeof data.groups==='object'?data.groups:{};
if(owner)for(let p of visible){if(!blurCandidate(p)&&autoSelected.has(p.id)){selected.delete(p.id);selectionInfo.delete(p.id);autoSelected.delete(p.id)}if(blurCandidate(p)&&!seenSuggestions.has(p.id)){selected.add(p.id);autoSelected.add(p.id);selectionInfo.set(p.id,p);seenSuggestions.add(p.id)}}
reconcileGrid(visible);updateTrashBar();$('#prev').disabled=page===0;$('#next').disabled=!more;$('#pageInfo').textContent=t('第 ')+(page+1)+t(' 頁 · ')+visible.length+t(' 張');persistURL();
if(poll&&current&&$('#detail').open&&!detailBusy&&!saveBusy&&!identifyBusy){let next=visible.find(p=>p.id===current.id);if(next&&oldCurrent&&cardFingerprint(next)!==cardFingerprint(oldCurrent))await pollDetailJob(true)}
}finally{if(version===albumVersion)galleryPending=false}}
async function fetchLocations(){let data=await api('/api/locations');locations=data.locations;for(let s of [$('#filters [name=location]'),$('#aliasForm select'),$('#folderForm select')]){let old=s.value;s.replaceChildren(el('option',t('全部 / 自動')));s.firstChild.value='';for(let l of locations){let o=el('option',l.location);o.value=l.location_id;s.append(o)}s.value=old}$('#aliases').textContent=data.aliases.map(a=>a.alias+' → '+(locations.find(l=>l.location_id===a.location_id)?.location||a.location_id)).join('；')}
function editState(){return JSON.stringify({boxes,checklist:$('#checklist').value})}
function geometryState(){return JSON.stringify(boxes.map(b=>b.box))}
function brightnessDirty(){return !!current&&Math.abs(brightnessValue/100-normalizedBrightness(current.brightness))>.0001}
function brightnessSaving(){return current&&brightnessRequests.has(current.id)}
function canLeaveDetail(){let pending=current&&brightnessRequests.get(current.id),brightnessUnsaved=brightnessDirty()&&!(pending&&Math.abs(pending.value-brightnessValue/100)<.0001);
return !owner||editState()===detailSnapshot&&!brightnessUnsaved||confirm(bi('Discard unsaved review or brightness changes?','捨棄尚未儲存的確認或亮度修改？'))}
function jobActive(){return !!current&&['pending','running'].includes(current.job?.state)}
function reviewLocked(){return saveBusy||identifyBusy||jobActive()}

function trimDetailCache(){while(detailCache.size>7)detailCache.delete(detailCache.keys().next().value)}
function getCachedDetail(id){if(detailCache.has(id)){let value=detailCache.get(id);detailCache.delete(id);detailCache.set(id,value);return value}let p=api('/api/photo/'+id).catch(e=>{if(detailCache.get(id)===p)detailCache.delete(id);throw e});detailCache.set(id,p);trimDetailCache();return p}
function trimImageCache(){while(imageCache.size>7){let id=[...imageCache.keys()].find(k=>k!==activeImageId);if(!id)return;let entry=imageCache.get(id);imageCache.delete(id);if(entry.url)URL.revokeObjectURL(entry.url)}}
async function getCachedImage(id){let entry=imageCache.get(id);if(entry){imageCache.delete(id);imageCache.set(id,entry);return entry.promise}
entry={};entry.promise=(async()=>{try{let r=await fetch('/api/image/'+id+'?size=1600',{headers:token?{Authorization:'Bearer '+token}:{}});if(!r.ok)throw Error(t('圖片離線'));let url=URL.createObjectURL(await r.blob());if(imageCache.get(id)!==entry){URL.revokeObjectURL(url);throw Error('Image cache changed')}entry.url=url;let img=new Image();img.src=url;await img.decode();return {url,ratio:img.naturalWidth/img.naturalHeight}}
catch(e){if(imageCache.get(id)===entry)imageCache.delete(id);if(entry.url)URL.revokeObjectURL(entry.url);throw e}})();imageCache.set(id,entry);trimImageCache();return entry.promise}
function clearCaches(){detailSequence++;detailCache.clear();for(let entry of imageCache.values())if(entry.url)URL.revokeObjectURL(entry.url);imageCache.clear();activeImageId=''}
function preloadNeighbors(id){let i=visible.findIndex(p=>p.id===id);if(i<0)return;for(let n of [i+1,i-1])if(visible[n]){let key=visible[n].id;getCachedDetail(key).catch(()=>{});getCachedImage(key).catch(()=>{})}}
function updateIdentifyUI(){let state=current?.job?.state||'',active=jobActive(),label=identifyBusy?bi('Queueing…','正在排入…'):state==='pending'?bi('Queued','排隊中'):state==='running'?bi('Identifying…','正在辨識…'):state==='failed'?bi('Identification failed','辨識失敗'):state==='done'?bi('Identification complete','辨識完成'):'';
$('#identifyStatus').textContent=label+(state==='failed'&&current.job?.error?' · '+current.job.error:'');$('#identifyStatus').className='identify-state state-'+(identifyBusy?'pending':state);$('#requeue').textContent=identifyBusy||active?label:t('重新辨識');
for(let [i,node] of [...$('#boxList').querySelectorAll('.box-identify-state')].entries()){let kept=!!(current?.job?.manual&&boxes[i]?.code);node.hidden=!active;node.textContent=active?(kept?bi('Kept','保留'):label):''}
if(owner&&current){$('#detailReview').textContent=statusText({...current,job_state:current.job?.state});$('#detailReview').classList.toggle('reviewed',!!current.reviewed)}}
function updateDetailNav(){let i=visible.findIndex(p=>p.id===current?.id),requestBusy=detailBusy||saveBusy||identifyBusy,locked=reviewLocked();
$('#detailPosition').textContent=i>=0?(i+1)+' / '+visible.length:'';$('#detailPrev').disabled=requestBusy||i<0||(i===0&&page===0);$('#detailNext').disabled=requestBusy||i<0||(i===visible.length-1&&!more);$('#save').disabled=requestBusy||locked||brightnessSaving()||!owner;$('#boxList').inert=saveBusy||identifyBusy;
$('#checklist').disabled=requestBusy||locked;$('#draw').disabled=requestBusy||locked;$('#requeue').disabled=requestBusy||locked||!owner;$('#detailTrash').disabled=requestBusy||locked||!owner;$('#brightness').disabled=saveBusy||identifyBusy;
for(let b of $('#boxList').querySelectorAll('.edit-box-action'))b.disabled=requestBusy||locked||!owner;updateIdentifyUI();updateBrightnessUI()}
async function openDetail(id){if(detailBusy||saveBusy||identifyBusy)return;detailBusy=true;try{await detail(id)}finally{detailBusy=false;updateDetailNav()}}
async function navigateDetail(delta){if(detailBusy||saveBusy||identifyBusy||!current||!canLeaveDetail())return;let i=visible.findIndex(p=>p.id===current.id);if(i<0)return;detailBusy=true;updateDetailNav();try{let n=i+delta;if(n<0&&page>0){page--;await gallery();n=visible.length-1}else if(n>=visible.length&&more){page++;await gallery();n=0}if(visible[n])await detail(visible[n].id)}finally{detailBusy=false;updateDetailNav()}}
$('#detailPrev').textContent=bi('← Previous','← 上一張');$('#detailNext').textContent=bi('Next →','下一張 →');
$('#detailPrev').onclick=run(()=>navigateDetail(-1));$('#detailNext').onclick=run(()=>navigateDetail(1));
document.addEventListener('keydown',run(async e=>{if(!$('#detail').open)return;if((e.ctrlKey||e.metaKey)&&e.key==='Enter'&&owner){e.preventDefault();e.stopPropagation();if(!e.repeat)await saveAndNext();return}
if(e.altKey||e.ctrlKey||e.metaKey)return;
if(['ArrowLeft','ArrowRight','PageUp','PageDown'].includes(e.key)){e.preventDefault();e.stopPropagation();await navigateDetail(['ArrowLeft','PageUp'].includes(e.key)?-1:1);return}
if(!saveBusy&&!detailBusy&&e.key==='0'&&(e.target.id==='brightness'||!['INPUT','TEXTAREA'].includes(e.target.tagName)&&!e.target.isContentEditable)){e.preventDefault();resetOriginalView();return}
if(['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)||e.target.isContentEditable)return;
if(!saveBusy&&!detailBusy&&/^[1-9]$/.test(e.key)){e.preventDefault();selectBox(Number(e.key)-1,true);return}if(owner&&!reviewLocked()&&!detailBusy&&e.key==='Delete'&&activeBox>=0){e.preventDefault();removeBox(activeBox)}}));
$('#detail').addEventListener('cancel',e=>{if(saveBusy||identifyBusy||!canLeaveDetail())e.preventDefault()});
$('#detail').addEventListener('close',()=>{if($('#detail').open)return;detailSequence++;let id=current?.id;activeImageId='';activeBox=-1;releaseOriginal();resetView();$('#bigPicture').removeAttribute('src');persistURL();[...$('#grid').querySelectorAll('.card')].find(c=>c.dataset.photoId===id)?.focus()});
function releaseOriginal(){if(originalRequest){originalRequest.abort();originalRequest=null}if(originalImage){URL.revokeObjectURL(originalImage.url);originalImage=null}}
function viewportSize(){let r=$('#pictureWrap');return [r.clientWidth,r.clientHeight]}
function maxZoom(){let [w,h]=viewportSize();return Math.min(32,Math.max(8,originalImage&&w?originalImage.width/w:0,originalImage&&h?originalImage.height/h:0))}
function applyView(){let [w,h]=viewportSize();viewZoom=Math.max(1,Math.min(maxZoom(),viewZoom));viewX=Math.max(w*(1-viewZoom),Math.min(0,viewX));viewY=Math.max(h*(1-viewZoom),Math.min(0,viewY));
$('#imageStage').style.transform='translate('+viewX+'px,'+viewY+'px) scale('+viewZoom+')';$('#imageStage').style.setProperty('--zoom-inv',String(1/viewZoom));$('#pictureWrap').classList.toggle('zoomed',viewZoom>1.001);$('#zoomLevel').textContent=Math.round(viewZoom*100)+'%';$('#zoomOut').disabled=viewZoom<=1.001;$('#zoomIn').disabled=viewZoom>=maxZoom()-.01;layoutLabels()}
function resetView(){viewZoom=1;viewX=0;viewY=0;applyView()}
function setBrightness(value){brightnessValue=Math.round(normalizedBrightness(Number(value)/100)*100);$('#brightness').value=brightnessValue;$('#brightnessValue').textContent=brightnessValue+'%';$('#bigPicture').style.filter=brightnessFilter(brightnessValue/100)}
function resetOriginalView(){selectBox(-1,false);resetView()}
function updateBrightnessUI(messageText){let busy=brightnessSaving();if(messageText!==undefined&&current)brightnessNotices.set(current.id,messageText);let notice=current&&brightnessNotices.get(current.id);$('#saveBrightness').disabled=!owner||!current||!brightnessDirty()||!!busy||saveBusy||identifyBusy;$('#saveBrightness').textContent=busy?bi('Saving…','儲存中…'):bi('Save brightness','儲存亮度');$('#brightnessStatus').textContent=busy?bi('Saving…','儲存中…'):notice|| (brightnessDirty()?bi('Unsaved','未儲存'):'');
$('#brightnessStatus').classList.toggle('warning',!!notice&&notice.includes(bi('Failed','失敗')))}
$('#brightnessLabel').textContent=bi('Brightness','亮度');$('#brightness').title=bi('Brightness saves on release, or use Save brightness; the original image is unchanged','調整完成會自動儲存，也可按儲存亮度，不修改原始照片');$('#brightness').oninput=e=>{if(current)brightnessNotices.delete(current.id);setBrightness(e.target.value);updateBrightnessUI()};$('#brightness').onchange=run(()=>owner&&saveBrightness());setBrightness(100);
async function saveBrightness(){if(!owner||!current||saveBusy)return false;let id=current.id,value=brightnessValue/100,existing=brightnessRequests.get(id);
if(existing){existing.value=value;return existing.promise}if(!brightnessDirty())return true;
let request={value,promise:null};brightnessRequests.set(id,request);updateDetailNav();
request.promise=(async()=>{try{for(;;){let submitted=request.value,result=await api('/api/photo/'+id+'/brightness',{method:'PATCH',json:{brightness:submitted}}),saved=normalizedBrightness(result.brightness);
let cached=detailCache.get(id),i=visible.findIndex(p=>p.id===id);if(i>=0){let p={...visible[i],brightness:saved};visible[i]=p;let card=[...$('#grid').querySelectorAll('.card')].find(c=>c.dataset.photoId===id);if(card)updateCard(card,p)}if(cached)detailCache.set(id,cached.then(d=>({...d,brightness:saved})));
if(current?.id===id){current={...current,brightness:saved};detailCache.set(id,Promise.resolve(current));if(Math.abs(brightnessValue/100-submitted)<.0001)setBrightness(saved*100)}
if(Math.abs(request.value-submitted)<.0001)break}
brightnessRequests.delete(id);if(current?.id===id){updateDetailNav();updateBrightnessUI(brightnessDirty()?bi('Unsaved','未儲存'):bi('Saved','已儲存'))}return true;
}catch(e){brightnessRequests.delete(id);if(current?.id===id){updateDetailNav();updateBrightnessUI(bi('Failed: ','失敗：')+e.message)}message(bi('Brightness save failed: ','亮度儲存失敗：')+e.message);return false}})();return request.promise}
$('#saveBrightness').onclick=run(saveBrightness);
async function ensureOriginal(){
 if(!owner||!current||viewZoom<=1.001||originalImage||originalRequest)return;
 let id=current.id,request=new AbortController();originalRequest=request;$('#imageStatus').textContent=bi('Loading full-resolution image…','正在載入完整解析度…');
 try{let r=await fetch('/api/original/'+encodeURIComponent(id),{headers:token?{Authorization:'Bearer '+token}:{},signal:request.signal});if(!r.ok)throw Error(t('圖片離線'));
 let url=URL.createObjectURL(await r.blob());let probe=new Image();probe.src=url;try{await probe.decode()}catch(e){URL.revokeObjectURL(url);throw e}
 if(request.signal.aborted||current?.id!==id||!$('#detail').open){URL.revokeObjectURL(url);return}
 let preview=$('#bigPicture'),ratio=probe.naturalWidth/probe.naturalHeight,existing=preview.naturalWidth/preview.naturalHeight;
 if(!Number.isFinite(ratio)||Math.abs(ratio-existing)>.015*Math.max(ratio,existing)){URL.revokeObjectURL(url);throw Error(bi('Original orientation differs from preview.','原圖方向與預覽不同。'))}
 originalImage={url,width:probe.naturalWidth,height:probe.naturalHeight};$('#bigPicture').src=url;$('#imageStatus').textContent=bi('Full resolution','完整解析度')+' · '+probe.naturalWidth+' × '+probe.naturalHeight;applyView()
 }catch(e){if(!request.signal.aborted&&current?.id===id)$('#imageStatus').textContent=bi('Preview only · ','僅預覽圖 · ')+e.message}
 finally{if(originalRequest===request)originalRequest=null}
}
function zoomAt(z,x,y){let [w,h]=viewportSize(),old=viewZoom;z=Math.max(1,Math.min(maxZoom(),z));x=x??w/2;y=y??h/2;viewX=x-(x-viewX)*z/old;viewY=y-(y-viewY)*z/old;viewZoom=z;applyView();ensureOriginal()}
function zoomToBox(i){let b=boxes[i];if(!b)return;let [w,h]=viewportSize(),[x,y,bw,bh]=b.box,z=Math.max(1,Math.min(maxZoom(),.78/Math.max(bw,bh)));viewZoom=z;viewX=w*(.5-(x+bw/2)*z);viewY=h*(.5-(y+bh/2)*z);applyView();ensureOriginal()}
function selectBox(i,zoom=false){if(i!==-1&&!boxes[i])return;activeBox=i;for(let [n,r] of [...$('#overlay').querySelectorAll('.rectangle')].entries())r.classList.toggle('active-box',n===i);for(let [n,r] of [...$('#boxList').querySelectorAll('.boxrow')].entries()){r.classList.toggle('active-boxrow',n===i);r.querySelector('.box-select')?.setAttribute('aria-pressed',String(n===i))}if(zoom&&i>=0)zoomToBox(i)}
function removeBox(i){if(!owner||!boxes[i]||reviewLocked()||detailBusy)return;boxes.splice(i,1);activeBox=boxes.length?Math.min(i,boxes.length-1):-1;renderBoxes();$('#editStatus').textContent=bi('Detection removed · not yet saved','已移除鳥框 · 尚未儲存')}
$('#zoomFit').textContent=bi('Fit','符合視窗');$('#zoomFit').title=bi('Reset zoom and pan','重設縮放及位置');$('#zoomIn').title=bi('Zoom in','放大');$('#zoomOut').title=bi('Zoom out','縮小');
$('#zoomFit').onclick=resetView;$('#zoomIn').onclick=()=>zoomAt(viewZoom*1.5);$('#zoomOut').onclick=()=>zoomAt(viewZoom/1.5);for(let id of ['zoomIn','zoomOut'])$('#'+id).addEventListener('dblclick',e=>e.preventDefault());
const pointers=new Map();let gestureMoved=false;
const viewportPoint=e=>{let r=$('#pictureWrap').getBoundingClientRect();return {x:e.clientX-r.left,y:e.clientY-r.top}};
$('#pictureWrap').addEventListener('wheel',e=>{if(draw)return;e.preventDefault();let p=viewportPoint(e),delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?viewportSize()[1]:1);zoomAt(viewZoom*Math.exp(-delta*.002),p.x,p.y)},{passive:false});
$('#pictureWrap').addEventListener('pointerdown',e=>{if(draw||e.button!==0)return;if(!pointers.size)gestureMoved=false;else gestureMoved=true;let p=viewportPoint(e);pointers.set(e.pointerId,{...p,startX:p.x,startY:p.y});e.currentTarget.setPointerCapture(e.pointerId)});
$('#pictureWrap').addEventListener('pointermove',e=>{if(draw||!pointers.has(e.pointerId))return;let old=pointers.get(e.pointerId),p=viewportPoint(e);if(Math.hypot(p.x-old.startX,p.y-old.startY)>5)gestureMoved=true;
if(pointers.size===2){let other=[...pointers.entries()].find(([id])=>id!==e.pointerId)[1],d0=Math.hypot(old.x-other.x,old.y-other.y),d1=Math.hypot(p.x-other.x,p.y-other.y);if(d0>5){zoomAt(viewZoom*d1/d0,(old.x+other.x)/2,(old.y+other.y)/2);viewX+=(p.x-old.x)/2;viewY+=(p.y-old.y)/2;applyView()}}
else if(viewZoom>1&&gestureMoved){viewX+=p.x-old.x;viewY+=p.y-old.y;applyView()}
pointers.set(e.pointerId,{...p,startX:old.startX,startY:old.startY})});
$('#pictureWrap').addEventListener('pointerup',e=>{if(!pointers.has(e.pointerId))return;let single=pointers.size===1;pointers.delete(e.pointerId);if(draw||gestureMoved||!single||!showBoxes)return;let r=$('#overlay').getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height,i=-1,area=Infinity;boxes.forEach((b,n)=>{let [l,t,w,h]=b.box;if(x>=l&&x<=l+w&&y>=t&&y<=t+h&&w*h<area){i=n;area=w*h}});if(i>=0)selectBox(i,true)});
$('#pictureWrap').addEventListener('pointercancel',e=>{pointers.delete(e.pointerId);gestureMoved=true});
function updateOverlay(){let n=$('#overlay');n.classList.toggle('drawing',draw);n.classList.toggle('hide-boxes',!showBoxes&&!draw);$('#toggleBoxes').textContent=showBoxes?bi('Hide boxes','隱藏鳥框'):bi('Show boxes','顯示鳥框');$('#toggleBoxes').setAttribute('aria-pressed',String(showBoxes))}
$('#toggleBoxes').onclick=()=>{showBoxes=!showBoxes;updateOverlay()};
$('#openOriginal').textContent=bi('Open original ↗','另開原圖 ↗');
$('#openOriginal').onclick=run(async()=>{if(!current||!owner)return;let w=window.open('about:blank','_blank');if(!w)throw Error(bi('Allow pop-ups to open the original.','請允許彈出視窗以開啟原圖。'));w.opener=null;try{let r=await fetch('/api/original/'+encodeURIComponent(current.id),{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error(t('圖片離線'));let u=URL.createObjectURL(await r.blob());if(w.closed){URL.revokeObjectURL(u);return}w.location.replace(u);let poll=setInterval(()=>{if(w.closed){clearInterval(poll);URL.revokeObjectURL(u)}},30000)}catch(e){w.close();throw e}});
$('#metadataSummary').textContent=bi('File and model details','檔案與模型資訊');
async function detail(id){let sequence=++detailSequence;let dataPromise=getCachedDetail(id),imagePromise=getCachedImage(id).catch(e=>({error:e.message}));let [data,image]=await Promise.all([dataPromise,imagePromise]);if(sequence!==detailSequence)return;if(current?.id!==id||!$('#detail').open){releaseOriginal();activeBox=-1;resetView();setBrightness((brightnessRequests.get(id)?.value??normalizedBrightness(data.brightness))*100)}else if(!brightnessDirty()&&!brightnessSaving())setBrightness(normalizedBrightness(data.brightness)*100);current=data;activeImageId=id;boxes=structuredClone(current.boxes);if(activeBox>=boxes.length)activeBox=-1;draw=false;dragStart=null;$('#drawHelp').textContent='';updateOverlay();$('#detailTitle').textContent=t('照片 · ')+stripSeconds(current.captured);$('#editControls').hidden=!owner;$('#metadataDetails').hidden=!owner;$('#metadataDetails').open=false;$('#detailContext').replaceChildren();$('#detailReview').hidden=!owner;$('#detailReview').textContent=statusText({...current,job_state:current.job?.state});$('#detailReview').classList.toggle('reviewed',!!current.reviewed);
let meta=$('#detailMeta'),context=$('#detailContext');safeClear(meta);
let count=el('p',undefined,'muted');count.id='boxCount';context.append(count);
if(owner){meta.append(el('p',(current.paths||[]).filter(p=>p.available!==0).map(p=>p.path).join('；'),'muted'),el('p',t('模型：')+(current.model||t('未辨識')),'muted'));
let c=current.context||{},seen=new Set();for(let a of current.archive_links||[]){for(let x of a.checklists||[]){if(seen.has(x.id))continue;seen.add(x.id);context.append(checklistLine(x))}}
if(c.checklist&&!seen.has(c.checklist.id)){seen.add(c.checklist.id);context.append(checklistLine(c.checklist))}
context.append(el('p',t('候選依據：')+({folder:t('資料夾鳥種'),checklist:t('eBird 鳥單'),global:t('全球模型')}[c.basis]||t('未指定')),'scope-label'));
if(c.candidates?.length){let p=el('p',undefined,'scope-species');c.candidates.forEach((taxon,i)=>{if(i)p.append(document.createTextNode('、'));p.append(speciesLink(taxon,names(taxon)))});context.append(p)}
else if(seen.size)context.append(el('p',bi('Checklist species unavailable; global results need review.','尚未取得鳥單鳥種；全球辨識結果需人工確認。'),'warning'));
if(current.job?.error)context.append(el('p',current.job.error,'warning'));
let s=$('#checklist');s.replaceChildren(el('option',t('自動配對／尚未指定')));s.firstChild.value='';for(let x of [...(c.matches||[]),...(c.checklist?[c.checklist]:[])])if(![...s.options].some(o=>o.value===x.id)){let o=el('option',stripSeconds(x.date+' '+x.time)+' '+x.location);o.value=x.id;s.append(o)}s.value=current.checklist||'';$('#editStatus').textContent=''}
detailSnapshot=editState();geometrySnapshot=geometryState();let img=$('#bigPicture');img.alt=t('照片');$('#imageStatus').textContent=image.error||'';let ratio=image.ratio||(current.width>0&&current.height>0?current.width/current.height:4/3);$('#detail').style.setProperty('--image-ratio',String(ratio));if(originalImage)img.src=originalImage.url;else if(image.url)img.src=image.url;else img.removeAttribute('src');if(!$('#detail').open)$('#detail').showModal();$('.detail-info').scrollTop=0;updateDetailNav();renderBoxes();applyView();persistURL();preloadNeighbors(id)}
function rankedCandidates(b){let ranked=[...(b.candidates||[])].sort((a,b)=>Number(b.score??-1)-Number(a.score??-1)),checklist=current.context?.basis==='checklist'&&current.context?.candidates?.length;
if(checklist){let listed=ranked.filter(c=>c.in_checklist===true),best=Math.max(...listed.filter(c=>c.score!=null&&Number.isFinite(Number(c.score))).map(c=>Number(c.score)));
if(listed.length&&Number.isFinite(best))return ranked.filter(c=>c.in_checklist===true||c.score!=null&&Number(c.score)>best);if(listed.length){let globals=ranked.filter(c=>c.in_checklist!==true).slice(0,5);return ranked.filter(c=>c.in_checklist===true||globals.includes(c))}}
return ranked.slice(0,5)
}
function selectedChecklistSpecies(){let ctx=current?.context||{},id=$('#checklist').value||ctx.checklist?.id;if(id){let taxa=ctx.checklist_species?.[id]||ctx.matches?.find(x=>x.id===id)?.species;if(Array.isArray(taxa))return taxa;if(ctx.checklist?.id===id&&ctx.basis==='checklist')return ctx.candidates||[];return []}return ctx.basis==='checklist'?ctx.candidates||[]:[]}
function chooseTaxon(b,c,scored){if(reviewLocked())return;Object.assign(b,{code:c.code,name:c.name,english:c.english,short:c.short||c.name,sci:c.sci,score:scored?(c.score??null):null,uncertain:false,manual_choice:true});renderBoxes()}
function candidateChoice(b,c,scored){let choice=el('span',undefined,'candidate-choice'),chosen=b.code===c.code,choose=button(chosen?'✓':'○',()=>chooseTaxon(b,c,scored));choose.className='edit-box-action';choose.title=bi('Select this species','選取此鳥種');choose.setAttribute('aria-label',choose.title+' '+names(c));choose.setAttribute('aria-pressed',String(chosen));choice.classList.toggle('chosen',chosen);choice.append(choose,speciesLink(c,names(c)));if(scored&&c.score!=null&&Number.isFinite(Number(c.score)))choice.append(el('small',Number(c.score).toFixed(3)));if(b.outside&&c.code===b.outside.code&&c.in_checklist===false)choice.title=bi('Strong model discrepancy from checklist; review personally.','模型與鳥單的辨識差異較大，請人工確認。');return choice}
$('#checklist').onchange=()=>renderBoxes();
function renderBoxes(){let list=$('#boxList'),over=$('#overlay'),count=$('#boxCount');if(count)count.textContent=boxes.length+t(' 個偵測／人工鳥框');safeClear(list);safeClear(over);
boxes.forEach((b,i)=>{let rec=el('div',undefined,'rectangle');let [x,y,w,h]=b.box;Object.assign(rec.style,{left:(x*100)+'%',top:(y*100)+'%',width:(w*100)+'%',height:(h*100)+'%'});let label=el('span',(i+1)+' '+names(b),'box-label');over.append(rec,label);let row=el('div',undefined,'boxrow'),heading=el('div',undefined,'box-heading'),title=el('strong');let select=button(String(i+1),()=>selectBox(i,true));select.className='box-select';select.title=bi('Select and zoom bird','選取並放大鳥框');select.setAttribute('aria-pressed',String(activeBox===i));title.append(select,document.createTextNode(' '),speciesLink(b,names(b)));heading.append(title);
let metrics=el('span',undefined,'box-metrics muted');if(b.detection!=null){let d=el('span',t('偵測分數 ')+Number(b.detection).toFixed(2),'metric');d.title=bi('Raw object-detector score for a bird in this box. It is not a calibrated probability or a species score.','物件偵測模型判定此框有鳥的原始分數，並非校準機率，也不是鳥種辨識分數。');metrics.append(d)}else metrics.append(document.createTextNode(t('人工標註')));
if(b.score!=null){let sim=el('span',t(' · 相似度 ')+Number(b.score).toFixed(3),'metric');sim.title=bi('Raw image-to-species cosine similarity. Higher means a closer model match; it is not a probability.','影像與鳥種的原始餘弦相似度，越高代表模型匹配越接近，不是機率。');metrics.append(sim)}heading.append(metrics);
if(b.uncertain)heading.append(el('small',bi('Uncertain · review','不確定 · 待確認'),'warning box-uncertain'));
let job=el('small',undefined,'box-identify-state');job.hidden=true;heading.append(job);
if(owner){let actions=el('div',undefined,'box-actions'),unknown=button(t('未辨識'),()=>{if(reviewLocked())return;Object.assign(b,{code:null,name:null,english:null,short:t('未辨識'),sci:null,score:null,uncertain:true,manual_choice:true});renderBoxes()}),remove=button(t('移除框'),()=>removeBox(i));unknown.className=remove.className='edit-box-action';actions.append(unknown,remove);heading.append(actions)}row.append(heading);
if(owner){let ranked=rankedCandidates(b),candidates=el('div',undefined,'candidate');for(let c of ranked)candidates.append(candidateChoice(b,c,true));if(ranked.length)row.append(candidates);
if(!b.code||!(b.candidates||[]).length||b.uncertain||b.manual_choice){let shown=new Set(ranked.map(c=>c.code)),taxa=selectedChecklistSpecies().filter(c=>c.code&&!shown.has(c.code));if(taxa.length){let manual=el('div',undefined,'candidate manual-choices');manual.append(el('span',bi('Checklist:','鳥單：'),'muted manual-choice-label'));for(let c of taxa)manual.append(candidateChoice(b,c,false));row.append(manual)}}}
list.append(row)});if(activeBox>=0)selectBox(activeBox,false);layoutLabels();updateDetailNav()}
function layoutLabels(){
 const over=$('#overlay'),w=over.clientWidth,h=over.clientHeight;
 const rects=boxes.map(b=>({x:b.box[0]*w,y:b.box[1]*h,w:b.box[2]*w,h:b.box[3]*h})),used=[];
 const intersects=(a,b)=>a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;
 [...over.querySelectorAll('.box-label')].forEach((label,i)=>{
  label.style.visibility='hidden';if(!w||!h)return;
  let r=rects[i],lw=label.offsetWidth,lh=label.offsetHeight;if(!r)return;
  let cx=Math.min(Math.max(0,r.x),w-lw),cy=Math.min(Math.max(0,r.y),h-lh);
  let points=[[cx,r.y-lh-3],[cx,r.y+r.h+3],[r.x+r.w+3,cy],[r.x-lw-3,cy]];
  let pos=points.map(([x,y])=>({x,y,w:lw,h:lh})).find(a=>a.x>=0&&a.y>=0&&a.x+a.w<=w&&a.y+a.h<=h&&![...rects,...used].some(b=>intersects(a,b)));
  if(!pos)return;label.style.left=pos.x+'px';label.style.top=pos.y+'px';label.style.visibility='visible';used.push(pos)
 });
}
$('#bigPicture').addEventListener('load',()=>{let img=$('#bigPicture');if(img.naturalHeight)$('#detail').style.setProperty('--image-ratio',String(img.naturalWidth/img.naturalHeight));layoutLabels()});
new ResizeObserver(applyView).observe($('#pictureWrap'));
function blurCandidate(p){return !p.reviewed&&p.blur_suggested}
function qualityReason(p){
 if(p.reviewed)return '';
 if(blurCandidate(p))return bi('Possible blur','\u53ef\u80fd\u6a21\u7cca');
 // A completed detection with zero boxes in a bird folder is a
 // review candidate, not evidence that the original is bad.
 if(p.model&&p.boxes.length===0&&folder.split('/').some(x=>x.toLowerCase()==='bird'))
   return bi('No bird detected','\u672a\u5075\u6e2c\u5230\u9ce5');
 return '';
}
function selectedConfirmable(){return [...selected].filter(id=>confirmable(selectionInfo.get(id)))}
function updateTrashBar(){if(!owner)return;
 $('#selectBlur').textContent=bi('Select possible blur','勾選可能模糊');$('#selectPage').textContent=bi('Select page','勾選本頁');$('#clearSelection').textContent=bi('Clear selection','取消勾選');
 $('#trashSelected').textContent=bi('Move to trash','移至垃圾區')+' ('+selected.size+')';$('#trashSelected').disabled=!selected.size;
 let good=selectedConfirmable().length;$('#confirmSelected').textContent=bi('Confirm selected','確認所選')+' ('+good+')';$('#confirmSelected').disabled=!good;
 $('#identifySelected').textContent=bi('Identify selected','辨識所選')+' ('+selected.size+')';$('#identifySelected').disabled=!selected.size;
 for(let card of $('#grid').querySelectorAll('.card')){let c=card.querySelector('.photo-check');if(c){c.checked=selected.has(card.dataset.photoId);card.classList.toggle('photo-selected',c.checked)}}
}
$('#selectBlur').onclick=()=>{for(let p of visible)if(blurCandidate(p)){selected.add(p.id);autoSelected.delete(p.id);selectionInfo.set(p.id,p);seenSuggestions.add(p.id)}updateTrashBar()};
$('#selectPage').onclick=()=>{for(let p of visible){selected.add(p.id);autoSelected.delete(p.id);selectionInfo.set(p.id,p);seenSuggestions.add(p.id)}updateTrashBar()};
$('#clearSelection').onclick=()=>{selected.clear();autoSelected.clear();selectionInfo.clear();updateTrashBar()};
$('#confirmSelected').onclick=run(async()=>{let ids=selectedConfirmable();if(!ids.length||!confirm(bi('Confirm '+ids.length+' identified, non-blurry photos? Unknown, unprocessed and blurry photos are excluded.','確認 '+ids.length+' 張已辨識且非模糊照片？未辨識、未處理及模糊照片不包含在內。')))return;let result=await api('/api/photos/confirm',{method:'POST',json:{ids,versions:Object.fromEntries(ids.map(id=>[id,selectionInfo.get(id).result_version]))}});let done=Array.isArray(result.confirmed)?result.confirmed:[];for(let id of done){selected.delete(id);autoSelected.delete(id);selectionInfo.delete(id);detailCache.delete(id)}message(bi('Confirmed: ','已確認：')+done.length+(result.skipped?.length?'\n'+bi('Skipped: ','略過：')+result.skipped.length+' · '+result.skipped.map(x=>x.reason).filter(Boolean).join('; '):''));await gallery()});
$('#identifySelected').onclick=run(()=>queue([...selected]));
$('#trashSelected').onclick=run(async()=>{
 let ids=[...selected];if(!ids.length||!confirm(bi('Move '+ids.length+' selected original photos to the recoverable trash folder?', '\u5c07 '+ids.length+' \u5f35\u52fe\u9078\u7684\u539f\u5716\u79fb\u81f3\u53ef\u5fa9\u539f\u5783\u573e\u5340\uff1f')))return;
 let r=await api('/api/photos/trash',{method:'POST',json:{ids,confirm:'MOVE SELECTED TO TRASH'}});
 for(let id of r.moved){selected.delete(id);autoSelected.delete(id);selectionInfo.delete(id);detailCache.delete(id)}
 message(bi('Moved: ','\u5df2\u79fb\u52d5\uff1a')+r.moved.length+(r.skipped.length?'\n'+r.skipped.map(x=>x.reason).join('\n'):''));
 await tree();await gallery();
});
function debounce(fn,ms){let t;return(...a)=>{clearTimeout(t);t=setTimeout(()=>fn(...a),ms)}}
$('#login').onclick=run(async()=>{if(owner){token='';clearSelected();clearCaches();sessionStorage.removeItem('bird-owner');root=null;folder='';page=0;$('#selection').textContent=t('全部照片')}else{let entered=prompt(t('輸入伺服器顯示的管理員金鑰'));if(!entered)return;token=entered.trim();try{let s=await api('/api/status');if(s.role!=='owner')throw Error(t('不是管理員金鑰'));sessionStorage.setItem('bird-owner',token)}catch(e){token='';throw e}}await refresh()});
$('#settings').onclick=run(async()=>{await fetchLocations();$('#manager').showModal()});document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>{let d=b.closest('dialog');if(d.id!=='detail'||!saveBusy&&!identifyBusy&&canLeaveDetail())d.close()});
$('#all').onclick=run(()=>selectFolder(null,'',t('全部照片')));
$('#filters').onsubmit=run(async e=>{e.preventDefault();appliedFilters=readFilters();page=0;await gallery()});$('#filters').onreset=()=>{let namesMode=$('#birdNames').value;setTimeout(run(async()=>{$('#birdNames').value=namesMode;appliedFilters=readFilters();page=0;await gallery()}),0)};
$('#prev').onclick=run(async()=>{if(page)page--;await gallery()});$('#next').onclick=run(async()=>{if(more)page++;await gallery()});$('#birdNames').value=localStorage.getItem('bird-name-mode')||'short';$('#birdNames').onchange=run(async()=>{localStorage.setItem('bird-name-mode',$('#birdNames').value);await gallery()});
$('#speciesLookup').oninput=debounce(run(async()=>{let q=$('#speciesLookup').value;let n=$('#speciesResults');if(!q.trim()){safeClear(n);return}let r=await api('/api/taxa?q='+encodeURIComponent(q));if($('#speciesLookup').value!==q)return;safeClear(n);for(let t of r.slice(0,10))n.append(button(t.short+'（'+t.name+'）',()=>{let input=$('#filters [name=species]');input.value=[...new Set([...input.value.split(',').filter(Boolean),t.code])].join(',');$('#speciesLookup').value='';safeClear(n)}))}),250)
$('#addRoot').onsubmit=run(async e=>{e.preventDefault();let b=Object.fromEntries(new FormData(e.target));let r=await api('/api/roots',{method:'POST',json:b});await api('/api/scan/'+r.id,{method:'POST'});$('#manager').close();await refresh();message(t('掃描已啟動；大型目錄請稍候'))});
$('#rescan').onclick=run(async()=>{if(root){await api('/api/scan/'+root,{method:'POST'});message(t('已開始掃描'))}});
for(let [id,kind,file] of [['importEbird','ebird','ebirdFile'],['importTaxonomy','taxonomy','taxonomyFile']])$('#'+id).onclick=run(async()=>{let f=$('#'+file).files[0];if(!f)throw Error(t('請選擇檔案'));$('#managerStatus').textContent=t('匯入中…');let r=await api('/api/import/'+kind,{method:'POST',body:f});$('#managerStatus').textContent=t('匯入完成 ')+JSON.stringify(r);await fetchLocations();await gallery()})
$('#aliasForm').onsubmit=run(async e=>{e.preventDefault();await api('/api/location-alias',{method:'PUT',json:Object.fromEntries(new FormData(e.target))});await fetchLocations();message(t('地點簡稱已儲存'))});
$('#folderConfig').onclick=run(async()=>{await fetchLocations();$('#folderName').textContent=$('#selection').textContent;$('#folderDialog').showModal()});
$('#folderForm').onsubmit=run(async e=>{e.preventDefault();let f=Object.fromEntries(new FormData(e.target));await api('/api/folder-context',{method:'PUT',json:{root,folder,location_id:f.location_id||null,species:f.species.split(',').map(x=>x.trim()).filter(Boolean)}});$('#folderDialog').close();message(t('資料夾候選已儲存'))});
async function queue(ids,all_pending=false){if(!all_pending&&!ids.length)return;let r=await api('/api/jobs',{method:'POST',json:{ids,all_pending}});for(let id of ids)detailCache.delete(id);message(t('排入 ')+r.queued+t(' 張照片。請啟動 GPU 工作程式。'));await status();await gallery()}
$('#queueVisible').onclick=run(()=>queue(visible.map(x=>x.id)));$('#queueAll').textContent=bi('Identify all pending (catalog)','辨識全圖庫未處理');$('#queueAll').onclick=run(()=>{if(confirm(bi('Queue all pending photos across the whole catalog, not just this folder?','辨識整個圖庫所有未處理照片，而不僅目前資料夾？')))return queue([],true)});$('#requeue').onclick=run(identifyCurrent);
async function identifyCurrent(){if(!owner||!current||saveBusy||detailBusy||identifyBusy||jobActive())return;let id=current.id,manual=geometryState()!==geometrySnapshot||editState()!==detailSnapshot||!!current.job?.manual||boxes.some(b=>b.detection==null);
if(manual&&!boxes.length){$('#editStatus').textContent=bi('No boxes to identify. Draw a bird box or confirm no birds.','沒有可辨識的鳥框。請畫新鳥框或確認沒有鳥。');return}
if(manual&&boxes.every(b=>!!b.code)){$('#editStatus').textContent=bi('No unknown bird boxes to identify. Confirm the chosen species, or mark a box Unknown first.','沒有未辨識鳥框。請確認選定鳥種，或先將需要辨識的鳥框設為未辨識。');return}
identifyBusy=true;draw=false;dragStart=null;updateOverlay();updateDetailNav();$('#editStatus').textContent='';
try{if((brightnessDirty()||brightnessSaving())&&!await saveBrightness()){$('#editStatus').textContent=bi('Brightness save failed; identification was not queued. Retry brightness or Identify.','亮度儲存失敗，辨識未排入。請重試儲存亮度或辨識。');return}if(manual){let data=await api('/api/photo/'+id+'/identify-boxes',{method:'POST',json:{revision:current.revision,result_version:current.result_version,boxes,checklist:$('#checklist').value||null}});if(current?.id===id)applyJobDetail(data,true)}
else{let result=await api('/api/jobs',{method:'POST',json:{ids:[id],all_pending:false}});detailCache.delete(id);if(current?.id===id){if(result.queued)current={...current,job:{...(current.job||{}),state:'pending',manual:false}};else await pollDetailJob(true)}}
let i=visible.findIndex(p=>p.id===id);if(i>=0&&current?.id===id){let p={...visible[i],job_state:current.job?.state||'pending',reviewed:current.reviewed,boxes:current.boxes};visible[i]=p;let card=[...$('#grid').querySelectorAll('.card')].find(c=>c.dataset.photoId===id);if(card)updateCard(card,p)}
}catch(e){$('#editStatus').textContent=bi('Could not queue: ','無法排入：')+e.message;message($('#editStatus').textContent)}finally{identifyBusy=false;updateDetailNav();setTimeout(run(()=>gallery({poll:true})),0)}}
function applyJobDetail(data,submitted=false){if(!current||data.id!==current.id)return;let dirty=editState()!==detailSnapshot,keepBrightness=brightnessDirty()||brightnessSaving(),oldState=current.job?.state,nextState=data.job?.state;
data={...data,brightness:current.brightness??data.brightness};current=data;
if(submitted||!dirty&&(!['pending','running'].includes(nextState)||oldState===undefined)){
 let next=structuredClone(data.boxes||[]),changed=JSON.stringify(next)!==JSON.stringify(boxes);boxes=next;detailSnapshot=editState();geometrySnapshot=geometryState();if(activeBox>=boxes.length)activeBox=-1;if(changed||submitted||oldState!==nextState)renderBoxes()
}else if(dirty&&!['pending','running'].includes(nextState)&&oldState!==nextState)$('#editStatus').textContent=bi('New result available; unsaved edits kept. Reopen to reload.','已取得新結果，保留尚未儲存修改；重新開啟可載入結果。');
if(!keepBrightness)setBrightness(normalizedBrightness(data.brightness)*100);detailCache.set(data.id,Promise.resolve(data));updateDetailNav()}
async function pollDetailJob(force=false){if(!owner||!current||!$('#detail').open||detailPollBusy||(!force&&!jobActive()))return;let id=current.id,seq=detailSequence;detailPollBusy=true;try{let data=await api('/api/photo/'+id);if(current?.id===id&&detailSequence===seq&&$('#detail').open)applyJobDetail(data)}finally{detailPollBusy=false}}

$('#save').textContent=bi('Confirm & save →','確認儲存 →');$('#save').title=bi('Confirm and advance (Ctrl+Enter)','確認後下一張（Ctrl+Enter）');
async function saveAndNext(){if(reviewLocked()||detailBusy||brightnessSaving()||!owner||!current)return;let id=current.id,i=visible.findIndex(p=>p.id===id),nextId=visible[i+1]?.id,hadMore=more;saveBusy=true;draw=false;dragStart=null;updateOverlay();albumVersion++;galleryPending=false;updateDetailNav();
$('#save').textContent=bi('Saving…','儲存中…');$('#editStatus').textContent=bi('Saving review…','正在儲存確認…');$('#detail').classList.add('saving');let success=false;
try{
 let saved=await api('/api/photo/'+id,{method:'PUT',json:{revision:current.revision,result_version:current.result_version,boxes,checklist:$('#checklist').value||null,brightness:brightnessValue/100}});
 success=true;brightnessNotices.delete(id);current=saved;boxes=structuredClone(saved.boxes);setBrightness(normalizedBrightness(saved.brightness)*100);detailSnapshot=editState();geometrySnapshot=geometryState();detailCache.set(id,Promise.resolve(saved));selected.delete(id);autoSelected.delete(id);selectionInfo.delete(id);$('#editStatus').textContent=t('已確認儲存');$('#detailReview').textContent=bi('✓ Reviewed','✓ 已確認');$('#detailReview').classList.add('reviewed');
 // Update only the confirmed thumbnail. Do not put another full gallery
 // request between an acknowledged save and the next prefetched photo.
 if(i>=0){let p={...visible[i],reviewed:1,reviewable:false,result_version:saved.result_version,boxes:saved.boxes,brightness:saved.brightness,checklist_id:saved.checklist_id??saved.context?.checklist?.id??saved.checklist??saved.auto_checklist??null,blur_suggested:false};visible[i]=p;let card=[...$('#grid').querySelectorAll('.card')].find(c=>c.dataset.photoId===id);if(card)updateCard(card,p);updateTrashBar()}
 if(nextId)await detail(nextId);else if(hadMore){await gallery();let next=visible[i]&&visible[i].id!==id?visible[i]:null;if(!next&&more){page++;await gallery();next=visible[0]}if(next)await detail(next.id);else $('#detail').close()}
 else $('#detail').close();
}catch(e){$('#editStatus').textContent=(success?bi('Saved; next photo unavailable: ','已儲存，但無法開啟下一張：'):bi('Save failed: ','儲存失敗：'))+e.message;message($('#editStatus').textContent)}
finally{saveBusy=false;$('#save').textContent=bi('Confirm & save →','確認儲存 →');$('#detail').classList.remove('saving');updateDetailNav();if(success)setTimeout(run(()=>gallery({poll:true})),0)}}
$('#save').onclick=run(saveAndNext);
$('#detailTrash').textContent=bi('Trash photo','照片移至垃圾區');$('#detailTrash').title=bi('Move this original into recoverable trash, not just remove a bird box','將這張原始照片移至可復原垃圾區，不是移除鳥框');
async function trashDetail(){if(!owner||reviewLocked()||detailBusy||!current)return;let id=current.id,i=visible.findIndex(p=>p.id===id),nextId=visible[i+1]?.id,hadMore=more,dirty=editState()!==detailSnapshot;
if(!confirm(bi('Move this original photo to recoverable trash? This removes the photo, not just a bird box.','將這張原始照片移至可復原垃圾區？這會移除照片，不只是鳥框。')+(dirty?'\n'+bi('Unsaved review changes will be discarded.','尚未儲存的確認修改將被捨棄。'):'')))return;
saveBusy=true;draw=false;dragStart=null;updateOverlay();albumVersion++;galleryPending=false;updateDetailNav();$('#detailTrash').textContent=bi('Moving…','移動中…');$('#editStatus').textContent=bi('Moving original to trash…','正在將原圖移至垃圾區…');$('#detail').classList.add('saving');let success=false;
try{let result=await api('/api/photos/trash',{method:'POST',json:{ids:[id],confirm:'MOVE SELECTED TO TRASH'}});if(!result.moved?.includes(id))throw Error(result.skipped?.find(s=>s.id===id)?.reason||bi('Photo could not be moved.','無法移動照片。'));
success=true;selected.delete(id);autoSelected.delete(id);selectionInfo.delete(id);detailCache.delete(id);brightnessNotices.delete(id);seenSuggestions.delete(id);visible=visible.filter(p=>p.id!==id);reconcileGrid(visible);updateTrashBar();message(bi('Photo moved to recoverable trash','照片已移至可復原垃圾區'));
if(nextId)await detail(nextId);else if(hadMore){await gallery();let next=visible[i];if(next)await detail(next.id);else $('#detail').close()}else $('#detail').close()
}catch(e){if(success)$('#detail').close();else $('#editStatus').textContent=bi('Move failed: ','移動失敗：')+e.message;message((success?bi('Moved; next photo unavailable: ','已移動，但無法開啟下一張：'):bi('Move failed: ','移動失敗：'))+e.message)}
finally{saveBusy=false;$('#detailTrash').textContent=bi('Trash photo','照片移至垃圾區');$('#detail').classList.remove('saving');updateDetailNav();if(success){let cached=imageCache.get(id);if(cached?.url)URL.revokeObjectURL(cached.url);imageCache.delete(id);setTimeout(run(async()=>{await gallery({poll:true});await tree()}),0)}}}
$('#detailTrash').onclick=run(trashDetail);
$('#draw').onclick=()=>{if(reviewLocked()||detailBusy)return;draw=!draw;$('#drawHelp').textContent=draw?t('在圖片上拖曳畫框'):'';updateOverlay()};
const pos=e=>{let r=$('#overlay').getBoundingClientRect();return [Math.min(1,Math.max(0,(e.clientX-r.left)/r.width)),Math.min(1,Math.max(0,(e.clientY-r.top)/r.height))]};
$('#overlay').onpointerdown=e=>{if(!draw||!owner||reviewLocked())return;dragStart=pos(e);e.currentTarget.setPointerCapture(e.pointerId)};
$('#overlay').onpointerup=e=>{if(!dragStart)return;let [a,b]=dragStart,[c,d]=pos(e);dragStart=null;draw=false;$('#drawHelp').textContent='';updateOverlay();if(Math.abs(c-a)>.001&&Math.abs(d-b)>.001){boxes.push({box:[Math.min(a,c),Math.min(b,d),Math.abs(c-a),Math.abs(d-b)],code:null,short:t('未辨識'),candidates:[],uncertain:true,manual_choice:true});renderBoxes()}};
async function refresh(){await status();if(initializing&&(owner||familyAll)){let r=Number(bootParams.get('root'));if(Number.isInteger(r)&&r>0){root=r;folder=bootParams.get('folder')||'.'}else{root=null;folder=''}}
if(initializing){let n=Number(bootParams.get('page'));page=Number.isFinite(n)?Math.max(0,Math.min(100000,Math.floor(n))):0}
if(owner||familyAll){await tree();if(owner)await fetchLocations();$('#folderActions').hidden=!owner||!root;if(root&&!document.querySelector('[data-folder-key][aria-current=true]')){root=null;folder='';page=0;$('#folderActions').hidden=true;$('#selection').textContent=t('全部照片');highlightFolder()}}
if(initializing)restoreFilters(bootParams);await gallery();if(initializing){initializing=false;let id=bootParams.get('photo');if(id&&visible.some(p=>p.id===id))await openDetail(id);persistURL()}}
let lastScan='',lastJobs='',polling=false;
setInterval(run(async()=>{if(!owner||polling||saveBusy||identifyBusy)return;polling=true;try{
if(jobActive()&&$('#detail').open&&!detailBusy)await pollDetailJob();
if(galleryPending)return;let s=await status();let scan=JSON.stringify(s.scan),jobs=JSON.stringify(s.jobs);if(s.scan.state==='done'&&scan!==lastScan){await tree();await gallery({poll:true})}else if(jobs!==lastJobs||s.jobs?.pending||s.jobs?.running){await gallery({poll:true})}lastScan=scan;lastJobs=jobs}finally{polling=false}}),2500);
run(async()=>{try{await refresh()}catch(e){if(token){token='';clearCaches();root=null;folder='';sessionStorage.removeItem('bird-owner');await refresh()}else throw e}})();
