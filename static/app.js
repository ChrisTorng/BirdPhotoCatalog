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
let selected=new Set(),seenSuggestions=new Set();
const bi=(en,zh)=>uiLang==="en"?en:zh;
let token=sessionStorage.getItem('bird-owner')||'',owner=false,root=null,folder='',page=0,more=false,visible=[],current=null,boxes=[],locations=[],albumVersion=0,timer,draw=false,dragStart=null,detailBusy=false,showBoxes=true,detailSnapshot='';
const message=(t)=>{let n=$('#toast');n.textContent=t;n.style.display='block';clearTimeout(timer);timer=setTimeout(()=>n.style.display='none',6000)};
async function api(path,opts={}){let headers={...opts.headers};if(token)headers.Authorization='Bearer '+token;if(opts.json){headers['Content-Type']='application/json';opts.body=JSON.stringify(opts.json)}let r=await fetch(path,{...opts,headers});if(!r.ok){let x;try{x=(await r.json()).detail}catch{}throw Error(typeof x==='string'?x:'HTTP '+r.status)}return r.json()}
function run(fn){return async e=>{try{await fn(e)}catch(err){message(err.message)}}}
const observer=new IntersectionObserver(entries=>{for(let e of entries)if(e.isIntersecting){observer.unobserve(e.target);loadImage(e.target,e.target.dataset.id,400)}},{rootMargin:'250px'});
async function loadImage(img,id,size){img.dataset.id=id;try{let r=await fetch('/api/image/'+id+'?size='+size,{headers:token?{Authorization:'Bearer '+token}:{}});if(!r.ok)throw Error(t('圖片離線'));let u=URL.createObjectURL(await r.blob());if(!img.isConnected||img.dataset.id!==id){URL.revokeObjectURL(u);return}if(img.dataset.url)URL.revokeObjectURL(img.dataset.url);img.dataset.url=u;img.src=u}catch(e){img.alt=e.message}}
function names(b){if(!b.code&&!b.name)return t('未辨識');let pick=$('#birdNames').value;return (pick==='en'?b.english:pick==='full'?b.name:b.short)||b.name||t('未辨識')}
function externalLink(text,url){let a=el('a',text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
function checklistURL(id){return /^S[0-9]+$/.test(id||'')?'https://ebird.org/atlastw/checklist/'+id:null}
function speciesLink(b,label){return /^[a-z0-9]+$/i.test(b.code||'')?externalLink(label,'https://ebird.org/species/'+encodeURIComponent(b.code)):el('span',label)}
function checklistRange(start,end){if(!start)return end||'?';if(!end)return start;return start+' – '+(start.slice(0,10)===end.slice(0,10)?end.slice(11):end)}
function checklistLine(x){let line=el('p',undefined,'checklist-link');let url=checklistURL(x.id);line.append(url?externalLink(x.location||x.id,url):el('span',x.location||x.id));if(x.location_type==='hotspot'&&/^L[0-9]+$/.test(x.location_id||'')){line.append(document.createTextNode(' · '),externalLink(bi('Location','鳥點'),'https://ebird.org/hotspot/'+x.location_id))}let range=x.start?checklistRange(x.start,x.end):[x.date,x.time].filter(Boolean).join(' ');if(range)line.append(el('div',range,'muted'));return line}
function safeClear(node){node.replaceChildren()}
function button(t,fn){let b=el('button',t);b.type='button';b.addEventListener('click',run(fn));return b}
async function status(){let data=await api('/api/status');owner=data.role==='owner';document.querySelectorAll('.owner-only').forEach(n=>n.hidden=!owner);$('#side').hidden=!owner;$('#settings').hidden=!owner;$('#login').textContent=owner?t('登出'):t('管理員登入');
if(owner){let jobs=data.jobs||{},scan=data.scan||{};$('#status').textContent=t('管理員 · 掃描 ')+(scan.state||'')+' '+(scan.files??'')+t(' · 待辨識 ')+(jobs.pending||0)+t(' / 進行 ')+(jobs.running||0)+t(' / 完成 ')+(jobs.done||0)+t(' / 失敗 ')+(jobs.failed||0);if(scan.state==='error')$('#status').textContent+='：'+scan.error;return data}
$('#status').textContent=t('家人瀏覽 · 僅分享照片');return data}
async function tree(){if(!owner)return;let [s,paths]=await Promise.all([api('/api/status'),api('/api/folders')]);let target=$('#tree');let openKeys=new Set([...target.querySelectorAll('details[open]')].map(n=>n.dataset.key));safeClear(target);
for(let r of s.roots){let node=el('details');node.dataset.key=r.id+':.';node.open=true;let summary=el('summary');summary.append(folderButton(r.id,'.',r.label,r.label));node.append(summary);target.append(node);
let map=new Map([['.',node]]);for(let row of paths.filter(x=>x.root===r.id)){if(row.folder==='.')continue;let parent='.',parts=row.folder.split('/');for(let part of parts){let key=parent==='.'?part:parent+'/'+part;if(!map.has(key)){let d=el('details'),sm=el('summary');let ct=paths.find(x=>x.root===r.id&&x.folder===key)?.count;d.dataset.key=r.id+':'+key;d.open=openKeys.has(d.dataset.key)||(root===r.id&&(folder===key||folder.startsWith(key+'/')));sm.append(folderButton(r.id,key,part+(ct?' ('+ct+')':''),r.label+' / '+key));d.append(sm);map.get(parent).append(d);map.set(key,d)}parent=key}}}highlightFolder()}
function folderButton(r,f,title,label){let b=button(title,()=>selectFolder(r,f,label));b.dataset.folderKey=r+':'+f;return b}
function highlightFolder(){for(let b of document.querySelectorAll('[data-folder-key],#all')){let active=b.id==='all'?root===null:b.dataset.folderKey===root+':'+folder;b.classList.toggle('selected',active);if(active)b.setAttribute('aria-current','true');else b.removeAttribute('aria-current')}}
async function selectFolder(r,f,label){selected.clear();seenSuggestions.clear();root=r;folder=f;page=0;$('#selection').textContent=label;$('#folderActions').hidden=!r;highlightFolder();await gallery()}
async function gallery(){let version=++albumVersion;let params=new URLSearchParams();let form=new FormData($('#filters'));for(let [k,v] of form.entries()){if(v&&v!=='0')params.set(k,v==='on'?'true':v)}if(root){params.set('root',root);params.set('folder',folder)}params.set('page',page);
if(!owner){params.delete('location');params.delete('unreviewed')}
let data=await api('/api/photos?'+params);if(version!==albumVersion)return;
let grid=$('#grid');for(let img of grid.querySelectorAll('img')){observer.unobserve(img);if(img.dataset.url)URL.revokeObjectURL(img.dataset.url)}safeClear(grid);
visible=data.items;more=data.more;
if(owner)for(let p of visible){if(blurCandidate(p)&&!seenSuggestions.has(p.id)){selected.add(p.id);seenSuggestions.add(p.id)}}
updateTrashBar();$('#prev').disabled=page===0;$('#next').disabled=!more;$('#pageInfo').textContent=t('第 ')+(page+1)+t(' 頁 · ')+visible.length+t(' 張');
if(!visible.length)grid.append(el('p',owner?t('沒有符合條件的照片。請加入資料夾並掃描。'):t('目前沒有分享的照片。'),'muted'));
for(let p of visible){let card=el('article',undefined,'card');card.tabIndex=0;let img=el('img');img.alt=t('照片');img.dataset.id=p.id;card.append(img);observer.observe(img);
if(owner){
 let check=el('input');check.type='checkbox';check.checked=selected.has(p.id);check.className='photo-check';
 check.setAttribute('aria-label',bi('Select photo for removal','\u52fe\u9078\u5f85\u522a\u7167\u7247'));
 check.onclick=e=>e.stopPropagation();check.onkeydown=e=>e.stopPropagation();
 check.onchange=()=>{seenSuggestions.add(p.id);if(check.checked)selected.add(p.id);else selected.delete(p.id);updateTrashBar()};
 card.append(check);card.classList.toggle('photo-selected',check.checked);
 if(qualityReason(p))card.append(el('span',qualityReason(p),blurCandidate(p)?'blur-badge':'no-bird-badge'));
}let info=el('div',undefined,'info');let counts={};for(let b of p.boxes)counts[names(b)]=(counts[names(b)]||0)+1;let title=Object.entries(counts).map(([n,c])=>n+(c>1?' ×'+c:'')).join('、')|| (p.model?t('未偵測到鳥'):t('尚未辨識'));info.append(el('strong',title),el('div',galleryTime(p.captured)+' · '+p.boxes.length+t(' 隻')+(owner?(p.reviewed?t(' · 已確認'):t(' · 待確認')):''),'muted'));card.append(info);card.onclick=run(()=>detail(p.id));card.onkeydown=e=>{if(e.key==='Enter'&&e.target===card)card.click()};grid.append(card)}}
function galleryTime(captured){if(!captured)return t('未知日期');let day=folder.split('/').at(-1);return /^\d{4}-\d{2}-\d{2}$/.test(day)&&captured.startsWith(day)&&captured.length>10?captured.slice(11):captured}
async function fetchLocations(){let data=await api('/api/locations');locations=data.locations;for(let s of [$('#filters [name=location]'),$('#aliasForm select'),$('#folderForm select')]){let old=s.value;s.replaceChildren(el('option',t('全部 / 自動')));s.firstChild.value='';for(let l of locations){let o=el('option',l.location);o.value=l.location_id;s.append(o)}s.value=old}$('#aliases').textContent=data.aliases.map(a=>a.alias+' → '+(locations.find(l=>l.location_id===a.location_id)?.location||a.location_id)).join('；')}
function editState(){return JSON.stringify({boxes,shared:$('#shared').checked,checklist:$('#checklist').value})}
function canLeaveDetail(){return !owner||editState()===detailSnapshot||confirm(bi('Discard unsaved review changes?','捨棄尚未儲存的確認修改？'))}
function updateDetailNav(){let i=visible.findIndex(p=>p.id===current?.id);$('#detailPosition').textContent=i>=0?(i+1)+' / '+visible.length:'';$('#detailPrev').disabled=detailBusy||i<0||(i===0&&page===0);$('#detailNext').disabled=detailBusy||i<0||(i===visible.length-1&&!more)}
async function navigateDetail(delta){if(detailBusy||!current||!canLeaveDetail())return;let i=visible.findIndex(p=>p.id===current.id);if(i<0)return;detailBusy=true;updateDetailNav();try{let n=i+delta;if(n<0&&page>0){page--;await gallery();n=visible.length-1}else if(n>=visible.length&&more){page++;await gallery();n=0}if(visible[n])await detail(visible[n].id)}finally{detailBusy=false;updateDetailNav()}}
$('#detailPrev').textContent=bi('← Previous','← 上一張');$('#detailNext').textContent=bi('Next →','下一張 →');
$('#detailPrev').onclick=run(()=>navigateDetail(-1));$('#detailNext').onclick=run(()=>navigateDetail(1));
$('#detail').addEventListener('keydown',run(async e=>{if(e.altKey||e.ctrlKey||e.metaKey||(['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)||e.target.isContentEditable))return;if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();await navigateDetail(e.key==='ArrowLeft'?-1:1)}}));
$('#detail').addEventListener('cancel',e=>{if(!canLeaveDetail())e.preventDefault()});
$('#detail').addEventListener('close',()=>{let img=$('#bigPicture');img.dataset.id='';if(img.dataset.url){URL.revokeObjectURL(img.dataset.url);delete img.dataset.url}img.removeAttribute('src')});

function updateOverlay(){let n=$('#overlay');n.classList.toggle('drawing',draw);n.classList.toggle('hide-boxes',!showBoxes&&!draw);$('#toggleBoxes').textContent=showBoxes?bi('Hide boxes','隱藏鳥框'):bi('Show boxes','顯示鳥框');$('#toggleBoxes').setAttribute('aria-pressed',String(showBoxes))}
$('#toggleBoxes').onclick=()=>{showBoxes=!showBoxes;updateOverlay()};
$('#openOriginal').textContent=bi('Open original ↗','另開原圖 ↗');
$('#openOriginal').onclick=run(async()=>{if(!current||!owner)return;let w=window.open('about:blank','_blank');if(!w)throw Error(bi('Allow pop-ups to open the original.','請允許彈出視窗以開啟原圖。'));w.opener=null;try{let r=await fetch('/api/original/'+encodeURIComponent(current.id),{headers:{Authorization:'Bearer '+token}});if(!r.ok)throw Error(t('圖片離線'));let u=URL.createObjectURL(await r.blob());if(w.closed){URL.revokeObjectURL(u);return}w.location.replace(u);let poll=setInterval(()=>{if(w.closed){clearInterval(poll);URL.revokeObjectURL(u)}},30000)}catch(e){w.close();throw e}});
$('#metadataSummary').textContent=bi('File and model details','檔案與模型資訊');
async function detail(id){current=await api('/api/photo/'+id);boxes=structuredClone(current.boxes);draw=false;dragStart=null;$('#drawHelp').textContent='';updateOverlay();$('#detailTitle').textContent=t('照片 · ')+(current.captured||'');$('#editControls').hidden=!owner;$('#metadataDetails').hidden=!owner;$('#metadataDetails').open=false;$('#detailContext').replaceChildren();
let meta=$('#detailMeta'),context=$('#detailContext');safeClear(meta);
context.append(el('p',boxes.length+t(' 個偵測／人工鳥框'),'muted'));
if(owner){meta.append(el('p',(current.paths||[]).filter(p=>p.available!==0).map(p=>p.path).join('；'),'muted'),el('p',t('模型：')+(current.model||t('未辨識')),'muted'));
let c=current.context||{},seen=new Set();for(let a of current.archive_links||[]){for(let x of a.checklists||[]){if(seen.has(x.id))continue;seen.add(x.id);context.append(checklistLine(x))}}
if(c.checklist&&!seen.has(c.checklist.id)){seen.add(c.checklist.id);context.append(checklistLine(c.checklist))}
context.append(el('p',t('候選依據：')+({folder:t('資料夾鳥種'),checklist:t('eBird 鳥單'),global:t('全球模型')}[c.basis]||t('未指定')),'scope-label'));
if(c.candidates?.length){let p=el('p',undefined,'scope-species');c.candidates.forEach((taxon,i)=>{if(i)p.append(document.createTextNode('、'));p.append(speciesLink(taxon,names(taxon)))});context.append(p)}
else if(seen.size)context.append(el('p',bi('Checklist species unavailable; global results need review.','尚未取得鳥單鳥種；全球辨識結果需人工確認。'),'warning'));
if(current.job?.error)context.append(el('p',current.job.error,'warning'));
let s=$('#checklist');s.replaceChildren(el('option',t('自動配對／尚未指定')));s.firstChild.value='';for(let x of [...(c.matches||[]),...(c.checklist?[c.checklist]:[])])if(![...s.options].some(o=>o.value===x.id)){let o=el('option',x.date+' '+x.time+' '+x.location);o.value=x.id;s.append(o)}s.value=current.checklist||'';$('#shared').checked=!!current.shared;$('#editStatus').textContent=''}
detailSnapshot=editState();let img=$('#bigPicture');img.alt=t('照片');img.removeAttribute('src');$('#imageStatus').textContent='';let ratio=current.width>0&&current.height>0?current.width/current.height:4/3;$('#detail').style.setProperty('--image-ratio',String(ratio));if(!$('#detail').open)$('#detail').showModal();$('.detail-info').scrollTop=0;updateDetailNav();renderBoxes();await loadImage(img,id,1600)}
function renderBoxes(){let list=$('#boxList'),over=$('#overlay');safeClear(list);safeClear(over);
boxes.forEach((b,i)=>{let rec=el('div',undefined,'rectangle');let [x,y,w,h]=b.box;Object.assign(rec.style,{left:(x*100)+'%',top:(y*100)+'%',width:(w*100)+'%',height:(h*100)+'%'});let label=el('span',(i+1)+' '+names(b),'box-label');over.append(rec,label);let row=el('div',undefined,'boxrow');let title=el('strong');title.append(document.createTextNode((i+1)+'. '),speciesLink(b,names(b)));row.append(title,el('div',b.detection!=null?t('偵測分數 ')+b.detection.toFixed(2)+(b.score!=null?t(' · 相似度 ')+b.score.toFixed(3):''):t('人工標註'),'muted'));
if(owner){let candidates=el('div',undefined,'candidate');for(let c of (b.candidates||[])){candidates.append(button((c.name||c.code)+' '+Number(c.score).toFixed(3),()=>{Object.assign(b,{code:c.code,name:c.name,english:c.english,short:c.short||c.name,sci:c.sci,score:c.score});renderBoxes()}))}row.append(candidates);if(b.outside){let suggestion=el('p',t('鳥單外建議：'),'warning');suggestion.append(speciesLink(b.outside,names(b.outside)),document.createTextNode(t(' · 差 ')+Number(b.outside.gap).toFixed(3)+' · '+bi('Review required','需人工確認')));row.append(suggestion)}let inp=el('input');inp.placeholder=t('輸入鳥名／代碼查詢後選取');let results=el('div',undefined,'candidate');inp.oninput=debounce(run(async()=>{let q=inp.value;if(!q.trim()){safeClear(results);return}let rows=await api('/api/taxa?q='+encodeURIComponent(q));if(inp.value!==q)return;safeClear(results);for(let t of rows)results.append(button(t.short+'（'+t.name+'）',()=>{Object.assign(b,{code:t.code,name:t.name,english:t.english,short:t.short,sci:t.sci});renderBoxes()}))}),250);
row.append(inp,results,button(t('未辨識'),()=>{Object.assign(b,{code:null,name:null,english:null,short:t('未辨識'),sci:null});renderBoxes()}),button(t('移除框'),()=>{boxes.splice(i,1);renderBoxes()}))}list.append(row)});layoutLabels()}
function layoutLabels(){
 const over=$('#overlay'),w=over.clientWidth,h=over.clientHeight;
 const rects=boxes.map(b=>({x:b.box[0]*w,y:b.box[1]*h,w:b.box[2]*w,h:b.box[3]*h})),used=[];
 const intersects=(a,b)=>a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;
 [...over.querySelectorAll('.box-label')].forEach((label,i)=>{
  label.style.visibility='hidden';if(!w||!h)return;
  let r=rects[i],lw=label.offsetWidth,lh=label.offsetHeight;
  let cx=Math.min(Math.max(0,r.x),w-lw),cy=Math.min(Math.max(0,r.y),h-lh);
  let points=[[cx,r.y-lh-3],[cx,r.y+r.h+3],[r.x+r.w+3,cy],[r.x-lw-3,cy]];
  let pos=points.map(([x,y])=>({x,y,w:lw,h:lh})).find(a=>a.x>=0&&a.y>=0&&a.x+a.w<=w&&a.y+a.h<=h&&![...rects,...used].some(b=>intersects(a,b)));
  if(!pos)return;label.style.left=pos.x+'px';label.style.top=pos.y+'px';label.style.visibility='visible';used.push(pos)
 });
}
$('#bigPicture').addEventListener('load',()=>{let img=$('#bigPicture');if(img.naturalHeight)$('#detail').style.setProperty('--image-ratio',String(img.naturalWidth/img.naturalHeight));layoutLabels()});
new ResizeObserver(layoutLabels).observe($('#pictureWrap'));
function blurCandidate(p){return !p.reviewed&&!p.shared&&p.blur_suggested}
function qualityReason(p){
 if(p.reviewed||p.shared)return '';
 if(blurCandidate(p))return bi('Possible blur','\u53ef\u80fd\u6a21\u7cca');
 // A completed detection with zero boxes in a bird folder is a
 // review candidate, not evidence that the original is bad.
 if(p.model&&p.boxes.length===0&&folder.split('/').some(x=>x.toLowerCase()==='bird'))
   return bi('No bird detected','\u672a\u5075\u6e2c\u5230\u9ce5');
 return '';
}
function updateTrashBar(){
 if(!owner)return;
 $('#selectBlur').textContent=bi('Select possible blur','勾選可能模糊');
 $('#selectPage').textContent=bi('Select page','\u52fe\u9078\u672c\u9801');
 $('#clearSelection').textContent=bi('Clear selection','\u53d6\u6d88\u52fe\u9078');
 $('#trashSelected').textContent=bi('Move to trash','\u79fb\u81f3\u5783\u573e\u5340')+' ('+selected.size+')';
 $('#trashSelected').disabled=!selected.size;
 for(let card of $('#grid').querySelectorAll('.card')){let c=card.querySelector('.photo-check');if(c)card.classList.toggle('photo-selected',c.checked)}
}
$('#selectBlur').onclick=run(async()=>{for(let p of visible)if(blurCandidate(p))selected.add(p.id);await gallery()});
$('#selectPage').onclick=run(async()=>{for(let p of visible)selected.add(p.id);await gallery()});
$('#clearSelection').onclick=run(async()=>{selected.clear();await gallery()});
$('#trashSelected').onclick=run(async()=>{
 let ids=[...selected];if(!ids.length||!confirm(bi('Move '+ids.length+' selected original photos to the recoverable trash folder?', '\u5c07 '+ids.length+' \u5f35\u52fe\u9078\u7684\u539f\u5716\u79fb\u81f3\u53ef\u5fa9\u539f\u5783\u573e\u5340\uff1f')))return;
 let r=await api('/api/photos/trash',{method:'POST',json:{ids,confirm:'MOVE SELECTED TO TRASH'}});
 for(let id of r.moved)selected.delete(id);
 message(bi('Moved: ','\u5df2\u79fb\u52d5\uff1a')+r.moved.length+(r.skipped.length?'\n'+r.skipped.map(x=>x.reason).join('\n'):''));
 await tree();await gallery();
});
function debounce(fn,ms){let t;return(...a)=>{clearTimeout(t);t=setTimeout(()=>fn(...a),ms)}}
$('#login').onclick=run(async()=>{if(owner){token='';selected.clear();seenSuggestions.clear();sessionStorage.removeItem('bird-owner');root=null;folder='';page=0;$('#selection').textContent=t('全部照片')}else{let entered=prompt(t('輸入伺服器顯示的管理員金鑰'));if(!entered)return;token=entered.trim();try{let s=await api('/api/status');if(s.role!=='owner')throw Error(t('不是管理員金鑰'));sessionStorage.setItem('bird-owner',token)}catch(e){token='';throw e}}await refresh()});
$('#settings').onclick=run(async()=>{await fetchLocations();$('#manager').showModal()});document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>{let d=b.closest('dialog');if(d.id!=='detail'||canLeaveDetail())d.close()});
$('#all').onclick=run(()=>selectFolder(null,'',t('全部照片')));
$('#filters').onsubmit=run(async e=>{e.preventDefault();page=0;await gallery()});$('#filters').onreset=()=>setTimeout(run(async()=>{page=0;await gallery()}),0);
$('#prev').onclick=run(async()=>{if(page)page--;await gallery()});$('#next').onclick=run(async()=>{if(more)page++;await gallery()});$('#birdNames').value=localStorage.getItem('bird-name-mode')||'short';$('#birdNames').onchange=run(async()=>{localStorage.setItem('bird-name-mode',$('#birdNames').value);await gallery()});
$('#speciesLookup').oninput=debounce(run(async()=>{let q=$('#speciesLookup').value;let n=$('#speciesResults');if(!q.trim()){safeClear(n);return}let r=await api('/api/taxa?q='+encodeURIComponent(q));if($('#speciesLookup').value!==q)return;safeClear(n);for(let t of r.slice(0,10))n.append(button(t.short+'（'+t.name+'）',()=>{let input=$('#filters [name=species]');input.value=[...new Set([...input.value.split(',').filter(Boolean),t.code])].join(',');$('#speciesLookup').value='';safeClear(n)}))}),250)
$('#addRoot').onsubmit=run(async e=>{e.preventDefault();let b=Object.fromEntries(new FormData(e.target));let r=await api('/api/roots',{method:'POST',json:b});await api('/api/scan/'+r.id,{method:'POST'});$('#manager').close();await refresh();message(t('掃描已啟動；大型目錄請稍候'))});
$('#rescan').onclick=run(async()=>{if(root){await api('/api/scan/'+root,{method:'POST'});message(t('已開始掃描'))}});
for(let [id,kind,file] of [['importEbird','ebird','ebirdFile'],['importTaxonomy','taxonomy','taxonomyFile']])$('#'+id).onclick=run(async()=>{let f=$('#'+file).files[0];if(!f)throw Error(t('請選擇檔案'));$('#managerStatus').textContent=t('匯入中…');let r=await api('/api/import/'+kind,{method:'POST',body:f});$('#managerStatus').textContent=t('匯入完成 ')+JSON.stringify(r);await fetchLocations();await gallery()})
$('#aliasForm').onsubmit=run(async e=>{e.preventDefault();await api('/api/location-alias',{method:'PUT',json:Object.fromEntries(new FormData(e.target))});await fetchLocations();message(t('地點簡稱已儲存'))});
$('#folderConfig').onclick=run(async()=>{await fetchLocations();$('#folderName').textContent=$('#selection').textContent;$('#folderDialog').showModal()});
$('#folderForm').onsubmit=run(async e=>{e.preventDefault();let f=Object.fromEntries(new FormData(e.target));await api('/api/folder-context',{method:'PUT',json:{root,folder,location_id:f.location_id||null,species:f.species.split(',').map(x=>x.trim()).filter(Boolean)}});$('#folderDialog').close();message(t('資料夾候選已儲存'))});
async function queue(ids,all_pending=false){let r=await api('/api/jobs',{method:'POST',json:{ids,all_pending}});message(t('排入 ')+r.queued+t(' 張照片。請啟動 GPU 工作程式。'));await status()}
$('#queueVisible').onclick=run(()=>queue(visible.map(x=>x.id)));$('#queueAll').onclick=run(()=>queue([],true));$('#requeue').onclick=run(()=>queue([current.id]));
$('#save').onclick=run(async()=>{current=await api('/api/photo/'+current.id,{method:'PUT',json:{revision:current.revision,boxes,shared:$('#shared').checked,checklist:$('#checklist').value||null}});boxes=structuredClone(current.boxes);detailSnapshot=editState();$('#editStatus').textContent=t('已確認儲存');renderBoxes();await gallery();updateDetailNav()});
$('#draw').onclick=()=>{draw=!draw;$('#drawHelp').textContent=draw?t('在圖片上拖曳畫框'):'';updateOverlay()};
const pos=e=>{let r=$('#overlay').getBoundingClientRect();return [Math.min(1,Math.max(0,(e.clientX-r.left)/r.width)),Math.min(1,Math.max(0,(e.clientY-r.top)/r.height))]};
$('#overlay').onpointerdown=e=>{if(!draw||!owner)return;dragStart=pos(e);e.currentTarget.setPointerCapture(e.pointerId)};
$('#overlay').onpointerup=e=>{if(!dragStart)return;let [a,b]=dragStart,[c,d]=pos(e);dragStart=null;draw=false;$('#drawHelp').textContent='';updateOverlay();if(Math.abs(c-a)>.001&&Math.abs(d-b)>.001){boxes.push({box:[Math.min(a,c),Math.min(b,d),Math.abs(c-a),Math.abs(d-b)],code:null,short:t('未辨識'),candidates:[]});renderBoxes()}};
async function refresh(){await status();if(owner){await tree();await fetchLocations()}await gallery()}
let lastScan='',lastDone=-1;
setInterval(run(async()=>{if(!owner)return;let s=await status();let scan=JSON.stringify(s.scan);if(s.scan.state==='done'&&scan!==lastScan){await tree();await gallery()}lastScan=scan;let done=s.jobs.done||0;if(lastDone>=0&&done!==lastDone&&!$('#detail').open)await gallery();lastDone=done}),5000);
run(async()=>{try{await refresh()}catch(e){if(token){token='';sessionStorage.removeItem('bird-owner');await refresh()}else throw e}})();
