import argparse, hmac, json, os, re, secrets, threading, time, uuid, math
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from catalog import Catalog

STATIC=Path(__file__).with_name('static')
class Root(BaseModel):
    path:str
    label:str=''
class Box(BaseModel):
    box:list[float]=Field(min_length=4,max_length=4)
    code:str|None=None
    name:str|None=None
    english:str|None=None
    sci:str|None=None
    detection:float|None=None
    score:float|None=None
    candidates:list[dict]=Field(default_factory=list,max_length=20)
    outside:dict|None=None
    uncertain:bool=False
    in_checklist:bool=False
    global_rank:int|None=None
    manual_choice:bool=False
class Edit(BaseModel):
    revision:int
    result_version:str|None=None
    boxes:list[Box]=Field(max_length=1000)
    shared:bool|None=None
    checklist:str|None=None
    brightness:float|None=Field(default=None,ge=.5,le=2.5,allow_inf_nan=False)
class Brightness(BaseModel):
    brightness:float=Field(ge=.5,le=2.5,allow_inf_nan=False)
class Queue(BaseModel):
    ids:list[str]=Field(default_factory=list,max_length=500)
    all_pending:bool=False
class ConfirmBatch(BaseModel):
    ids:list[str]=Field(max_length=500)
    versions:dict[str,str]=Field(default_factory=dict,max_length=500)
class Finish(BaseModel):
    lease:str
    model:str=''
    boxes:list[Box]=Field(default_factory=list,max_length=1000)
    error:str|None=None
    blur_suggested:bool=False
class Lease(BaseModel):
    lease:str
class Loc(BaseModel):
    alias:str
    location_id:str
class Folder(BaseModel):
    root:int
    folder:str
    location_id:str|None=None
    species:list[str]=Field(default_factory=list,max_length=100)
def validated_boxes(boxes):
    for b in boxes:
        x,y,w,h=b.box
        if not all(math.isfinite(v) for v in (x,y,w,h)) or min(x,y,w,h)<0 or w<=0 or h<=0 or x+w>1.00001 or y+h>1.00001:raise HTTPException(400,'無效鳥框')
    return [b.model_dump() for b in boxes]
def make_app(directory,owner_token,worker_token,allowed_hosts=None,*,family_all=False):
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    if allowed_hosts:
        from starlette.middleware.trustedhost import TrustedHostMiddleware
        app.add_middleware(TrustedHostMiddleware,allowed_hosts=allowed_hosts,www_redirect=False)
    cat=Catalog(directory)
    def role(req):
        header=req.headers.get('authorization','')
        token=header[7:] if header.startswith('Bearer ') else ''
        if token and hmac.compare_digest(token.encode(),owner_token.encode()):return 'owner'
        if token and hmac.compare_digest(token.encode(),worker_token.encode()):return 'worker'
        if header:raise HTTPException(401,'驗證失敗')
        return 'guest'
    def family_view(r):
        return bool(family_all and r=='guest')
    def require(req,*roles):
        r=role(req)
        if r not in roles:raise HTTPException(403,'僅管理員或辨識工作程式可操作')
        return r
    @app.middleware('http')
    async def headers(req,call_next):
        resp=await call_next(req)
        resp.headers['Cache-Control']='no-store';resp.headers['X-Content-Type-Options']='nosniff'
        resp.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' blob:; object-src 'none'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
        return resp
    @app.get('/')
    def home():return FileResponse(STATIC/'index.html')
    @app.get('/assets/{name}')
    def assets(name:str):
        if name not in ('app.js','style.css','archive.js'):raise HTTPException(404)
        return FileResponse(STATIC/name)
    @app.get('/api/status')
    def status(req:Request):
        r=role(req)
        if r!='owner':
            if family_view(r):return {'role':'guest','family_all':True,'roots':[{'id':x['id'],'label':x['label']} for x in cat.roots()]}
            return {'role':'guest'}
        with cat.connect() as c:
            counts={r['state']:r['n'] for r in c.execute('SELECT state,count(*) n FROM jobs GROUP BY state')}
        return {'role':r,'roots':cat.roots(),'scan':cat.scan_status,'jobs':counts}
    @app.post('/api/roots')
    def root(req:Request,body:Root):
        require(req,'owner')
        try:return {'id':cat.add_root(body.path,body.label)}
        except ValueError as e:raise HTTPException(400,str(e))
    @app.post('/api/scan/{rid}')
    def scan(rid:int,req:Request):
        require(req,'owner')
        if cat.scan_lock.locked():raise HTTPException(409,'正在掃描')
        if not any(x['id']==rid for x in cat.roots()):raise HTTPException(404)
        def run():
            try:cat.scan(rid)
            except Exception as e:cat.scan_status={'state':'error','error':str(e)}
        threading.Thread(target=run,daemon=True).start()
        return {'state':'started'}
    @app.get('/api/folders')
    def folders(req:Request):
        r=role(req)
        if r!='owner' and not family_view(r):raise HTTPException(403)
        return cat.folders()
    @app.post('/api/import/{kind}')
    async def import_csv(kind:str,req:Request):
        require(req,'owner')
        data=bytearray()
        async for chunk in req.stream():
            if len(data)+len(chunk)>64*1024*1024:raise HTTPException(413,'檔案超過 64 MB')
            data.extend(chunk)
        try:
            if kind=='ebird':return cat.import_ebird(bytes(data))
            if kind=='taxonomy':return {'taxa':cat.import_taxonomy(bytes(data))}
            if kind=='dashboard':
                from dashboard_import import import_snapshot
                return import_snapshot(cat,bytes(data))
            raise HTTPException(404)
        except (ValueError,KeyError,UnicodeError) as e:raise HTTPException(400,str(e))
    @app.get('/api/taxa')
    def taxa(req:Request,q:str='',limit:int=40):
        role(req)
        from catalog import ALIASES,short_name
        aliases=[k for k,v in ALIASES.items() if q and q in k]
        codes=list({ALIASES[k]['code'] for k in aliases})
        with cat.connect() as c:
            qlike='%'+q+'%';sql="SELECT code,name,english,sci,family,genus FROM taxa WHERE category='species' AND (name LIKE ? OR sci LIKE ? OR code LIKE ? OR family LIKE ? OR english LIKE ?"
            params=[qlike]*5
            if codes:sql+=' OR code IN ('+','.join('?' for _ in codes)+')';params+=codes
            rows=[dict(r) for r in c.execute(sql+') ORDER BY name LIMIT ?',params+[min(max(limit,1),100)])]
        for row in rows:row['short']=short_name(row['code'],row['name'])
        if q:
            for code in codes:
                if code not in {r['code'] for r in rows}:
                    name=next(v['name'] for v in ALIASES.values() if v['code']==code)
                    rows.append({'code':code,'name':name,'short':short_name(code,name),'sci':'','family':'','genus':''})
        return rows[:100]
    @app.get('/api/locations')
    def locations(req:Request):
        require(req,'owner')
        with cat.connect() as c:
            return {'locations':[dict(r) for r in c.execute('SELECT DISTINCT location_id,location FROM checklists ORDER BY location')],'aliases':[dict(r) for r in c.execute('SELECT * FROM location_alias')]}
    @app.put('/api/location-alias')
    def loc_alias(req:Request,b:Loc):
        require(req,'owner')
        if not b.alias.strip():raise HTTPException(400)
        with cat.connect() as c:
            if not c.execute('SELECT 1 FROM checklists WHERE location_id=?',(b.location_id,)).fetchone():raise HTTPException(400,'未知地點')
            c.execute('INSERT OR REPLACE INTO location_alias VALUES(?,?)',(b.alias.strip(),b.location_id))
        cat.relink()
        return {'ok':True}
    @app.put('/api/folder-context')
    def folder_context(req:Request,b:Folder):
        require(req,'owner')
        if not any(x['id']==b.root for x in cat.roots()) or '..' in Path(b.folder).parts:raise HTTPException(400)
        with cat.connect() as c:c.execute('INSERT OR REPLACE INTO folder_context VALUES(?,?,?,?)',(b.root,b.folder,b.location_id,json.dumps(b.species)))
        cat.relink()
        return {'ok':True}
    @app.get('/api/photos')
    def photos(req:Request,root:int|None=None,folder:str='',start:str='',end:str='',location:str='',species:str='',family:str='',genus:str='',match:str='any',min_birds:int=0,unknown:bool=False,unreviewed:bool=False,page:int=0,limit:int=80):
        r=role(req);owner=r=='owner';family_access=family_view(r)
        if not owner and (location or unreviewed or (not family_access and (root or folder))):raise HTTPException(403)
        limit=min(max(limit,1),120);page=max(page,0)
        cond=["EXISTS(SELECT 1 FROM files WHERE photo=p.id AND available=1)"];params=[]
        if not owner and not family_access:cond+=['p.shared=1']
        if root:
            cond+=["EXISTS(SELECT 1 FROM files f WHERE f.photo=p.id AND f.available=1 AND f.root=? AND (?='' OR ?='.' OR substr(f.path,1,length(?)+1)=?||'/'))"]
            params += [root,folder,folder,folder,folder]
        if start:cond+=['substr(p.captured,1,10)>=?'];params+=[start]
        if end:cond+=['substr(p.captured,1,10)<=?'];params+=[end]
        if location:
            cond+=["EXISTS(SELECT 1 FROM checklists cl WHERE cl.location_id=? AND (cl.id=COALESCE(p.checklist,p.auto_checklist)))"];params+=[location]
        if unreviewed:cond+=['p.reviewed=0']
        source="COALESCE(e.boxes,r.boxes,'[]')"
        if min_birds:cond += [f'json_array_length({source})>=?'];params += [min_birds]
        if unknown:cond += [f"EXISTS(SELECT 1 FROM json_each({source}) WHERE json_extract(value,'$.code') IS NULL)"]
        codes=[s.strip() for s in species.split(',') if s.strip()][:100]
        if codes:
            if match=='all':
                for code in codes:
                    cond += [f"EXISTS(SELECT 1 FROM json_each({source}) WHERE json_extract(value,'$.code')=?)"];params += [code]
            else:
                cond += [f"EXISTS(SELECT 1 FROM json_each({source}) WHERE json_extract(value,'$.code') IN ({','.join('?' for _ in codes)}))"];params += codes
        for key,value in [('family',family),('genus',genus)]:
            if value:cond += [f"EXISTS(SELECT 1 FROM json_each({source}) b JOIN taxa t ON t.code=json_extract(b.value,'$.code') WHERE t.{key} LIKE ?)"];params += ['%'+value+'%']
        from catalog import short_name
        with cat.connect() as c:
            rows=c.execute("SELECT p.id,p.captured,p.width,p.height,p.revision,p.reviewed,p.shared,p.brightness,COALESCE(p.checklist,p.auto_checklist) AS checklist_id,e.photo IS NOT NULL AS has_edit,r.model,r.created,r.blur_suggested,j.state AS job_state,COALESCE(e.boxes,r.boxes,'[]') AS boxes FROM photos p LEFT JOIN results r ON r.photo=p.id LEFT JOIN edits e ON e.photo=p.id LEFT JOIN jobs j ON j.photo=p.id WHERE "+' AND '.join(cond)+' ORDER BY p.captured,(SELECT MIN(f.path) FROM files f WHERE f.photo=p.id AND f.available=1),p.id LIMIT ? OFFSET ?',params+[limit+1,page*limit]).fetchall()
            # Gallery returns only compact labels, not candidate lists, paths, or checklist details.
            raw=[cat.review_suggestions(c,row,json.loads(row['boxes']),row['model'],row['blur_suggested'],row['has_edit']) for row in rows[:limit]]
            codes={b['code'] for bs in raw for b in bs if b.get('code')}
            lookup={}
            if codes:
                for t in c.execute('SELECT code,sci,name,english FROM taxa WHERE code IN ('+','.join('?' for _ in codes)+')',list(codes)):
                    lookup[t['code']]=dict(t)
            items=[]
            for row,bs in zip(rows,raw):
                labels=[]
                for b in bs:
                    t=lookup.get(b.get('code'));name=b.get('name')
                    if t and (not b.get('sci') or t['sci']==b['sci']):name=t['name']
                    labels.append({'code':b.get('code'),'name':name,'english':(t.get('english') if t else None) or b.get('english'),'uncertain':bool(b.get('uncertain')),'short':short_name(b.get('code'),name or '未辨識')})
                item={'id':row['id'],'captured':row['captured'],'width':row['width'],'height':row['height'],'boxes':labels,'brightness':row['brightness']}
                if owner:item.update(checklist_id=row['checklist_id'],reviewed=row['reviewed'],shared=row['shared'],model=row['model'],
                    job_state=row['job_state'],result_version=f"{row['revision']}:{row['created']}",
                    reviewable=bool(not row['reviewed'] and row['model'] and row['job_state']=='done'
                                    and not row['blur_suggested'] and bs and all(b.get('code') and not b.get('uncertain') for b in bs)),
                    blur_suggested=bool(row['blur_suggested']) and not row['reviewed'] and (family_all or not row['shared']))
                items.append(item)
            groups=cat.checklist_groups(c,{row['checklist_id'] for row in rows[:limit] if row['checklist_id']}) if owner else {}
        return {'items':items,'more':len(rows)>limit,'groups':groups}
    @app.get('/api/photo/{sha}')
    def photo(sha:str,req:Request):
        r=role(req)
        d=cat.detail(sha,r=='owner',family_view(r))
        if not d:raise HTTPException(404)
        return d
    @app.get('/api/image/{sha}')
    def image(sha:str,req:Request,size:int=400):
        r=role(req);size=400 if size<=400 else 1600
        with cat.connect() as c:
            if not c.execute('SELECT 1 FROM photos p WHERE p.id=? AND (?=1 OR p.shared=1) AND EXISTS(SELECT 1 FROM files f WHERE f.photo=p.id AND f.available=1)',(sha,int(r=='owner' or family_view(r)))).fetchone():raise HTTPException(404)
        try:return FileResponse(cat.thumbnail(sha,size),media_type='image/jpeg')
        except (OSError,ValueError):raise HTTPException(404,'圖片離線')
    @app.get('/api/original/{sha}')
    def owner_original(sha:str,req:Request):
        require(req,'owner')
        if not re.fullmatch(r'[0-9a-f]{64}',sha):raise HTTPException(404)
        from catalog import EXTENSIONS
        import mimetypes
        try:
            path=cat.photo_path(sha)
            if path.suffix.lower() not in EXTENSIONS:raise HTTPException(404)
            return FileResponse(path,media_type=mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
        except (OSError,ValueError):raise HTTPException(404)
    @app.patch('/api/photo/{sha}/brightness')
    def save_brightness(sha:str,req:Request,b:Brightness):
        require(req,'owner')
        with cat.connect() as c:
            if not c.execute('UPDATE photos SET brightness=? WHERE id=? AND EXISTS(SELECT 1 FROM files f WHERE f.photo=photos.id AND f.available=1)',(b.brightness,sha)).rowcount:raise HTTPException(404)
        # Independent presentation metadata: no review or recognition version changes.
        return {'brightness':b.brightness}
    @app.post('/api/photo/{sha}/identify-boxes')
    def identify_boxes(sha:str,req:Request,b:Edit):
        require(req,'owner');boxes=validated_boxes(b.boxes)
        if not boxes or not any(not box.get('code') for box in boxes):raise HTTPException(400,'Draw an unclassified bird box first')
        with cat.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute("SELECT p.revision,r.created,j.state FROM photos p LEFT JOIN results r ON r.photo=p.id LEFT JOIN jobs j ON j.photo=p.id WHERE p.id=? AND EXISTS(SELECT 1 FROM files f WHERE f.photo=p.id AND f.available=1)",(sha,)).fetchone()
            if not row:raise HTTPException(404)
            if b.revision!=row['revision'] or b.result_version!=f"{row['revision']}:{row['created']}" or row['state'] in ('pending','running'):raise HTTPException(409,'Photo or recognition result changed; reload first')
            if b.checklist and not c.execute('SELECT 1 FROM checklists WHERE id=?',(b.checklist,)).fetchone():raise HTTPException(400,'Unknown checklist')
            revision=row['revision']+1;payload=json.dumps(cat.align_boxes(c,boxes),ensure_ascii=False)
            c.execute('UPDATE photos SET revision=?,reviewed=0,checklist=? WHERE id=?',(revision,b.checklist,sha))
            if not b.checklist:cat.relink_one(c,sha)
            # Persist the exact user geometry as an unconfirmed draft. Old workers
            # cannot claim this job; failed jobs retain the draft for retry.
            c.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?)',(sha,payload,time.time()))
            c.execute("INSERT INTO jobs(photo,state,requested_boxes,request_revision) VALUES(?,'pending',?,?) ON CONFLICT(photo) DO UPDATE SET state='pending',lease=NULL,deadline=NULL,attempts=0,error=NULL,requested_boxes=excluded.requested_boxes,request_revision=excluded.request_revision",(sha,payload,revision))
        return cat.detail(sha)
    @app.put('/api/photo/{sha}')
    def edit(sha:str,req:Request,b:Edit):
        require(req,'owner');boxes=validated_boxes(b.boxes)
        with cat.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT p.revision,r.created,j.state FROM photos p LEFT JOIN results r ON r.photo=p.id LEFT JOIN jobs j ON j.photo=p.id WHERE p.id=?',(sha,)).fetchone()
            if not row or row['state'] in ('pending','running') or (b.result_version is not None and b.result_version!=f"{row['revision']}:{row['created']}"):
                raise HTTPException(409,'Photo or recognition result changed; reload first')
            if b.checklist and not c.execute('SELECT 1 FROM checklists WHERE id=?',(b.checklist,)).fetchone():raise HTTPException(400,'找不到鳥單')
            cur=c.execute('UPDATE photos SET revision=revision+1,shared=COALESCE(?,shared),brightness=COALESCE(?,brightness),reviewed=1,checklist=? WHERE id=? AND revision=?',(None if b.shared is None else int(b.shared),b.brightness,b.checklist,sha,b.revision))
            if not cur.rowcount:raise HTTPException(409,'另一台已更新，請重新開啟')
            c.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?)',(sha,json.dumps(boxes,ensure_ascii=False),time.time()))
            c.execute('UPDATE jobs SET requested_boxes=NULL,request_revision=NULL WHERE photo=?',(sha,))
            if not b.checklist:cat.relink_one(c,sha)
        return cat.detail(sha)
    @app.post('/api/photos/confirm')
    def confirm_batch(req:Request,b:ConfirmBatch):
        require(req,'owner')
        confirmed=[];skipped=[]
        with cat.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            for sha in dict.fromkeys(b.ids):
                row=c.execute("SELECT p.revision,p.reviewed,r.created,r.boxes,r.model,r.blur_suggested,j.state FROM photos p LEFT JOIN results r ON r.photo=p.id LEFT JOIN jobs j ON j.photo=p.id WHERE p.id=? AND EXISTS(SELECT 1 FROM files f WHERE f.photo=p.id AND f.available=1)",(sha,)).fetchone()
                reason=None
                if not row:reason='missing'
                elif row['reviewed']:reason='already reviewed'
                elif b.versions.get(sha)!=f"{row['revision']}:{row['created']}":reason='result changed'
                elif row['state']!='done' or not row['model']:reason='not completed'
                elif row['blur_suggested']:reason='possible blur'
                else:
                    boxes=json.loads(row['boxes'] or '[]')
                    if not boxes or any(not x.get('code') or x.get('uncertain') for x in boxes):reason='needs individual review'
                if reason:skipped.append({'id':sha,'reason':reason});continue
                # Freeze exactly the reviewed worker result as a human edit;
                # later recognition never overwrites it or changes sharing.
                c.execute('UPDATE photos SET revision=revision+1,reviewed=1 WHERE id=?',(sha,))
                c.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?)',(sha,row['boxes'],time.time()))
                c.execute('UPDATE jobs SET requested_boxes=NULL,request_revision=NULL WHERE photo=?',(sha,))
                confirmed.append(sha)
        return {'confirmed':confirmed,'skipped':skipped}
    @app.post('/api/jobs')
    def queue(req:Request,b:Queue):
        require(req,'owner')
        with cat.connect() as c:
            if b.all_pending:
                ids=[r[0] for r in c.execute("SELECT id FROM photos p WHERE reviewed=0 AND NOT EXISTS(SELECT 1 FROM results WHERE photo=p.id) AND EXISTS(SELECT 1 FROM files WHERE photo=p.id AND available=1)")]
            else:ids=b.ids
            count=0
            for sha in ids:
                draft=c.execute("SELECT p.revision,e.boxes FROM photos p JOIN edits e ON e.photo=p.id JOIN jobs j ON j.photo=p.id WHERE p.id=? AND p.reviewed=0 AND j.requested_boxes IS NOT NULL AND j.state IN ('done','failed')",(sha,)).fetchone()
                if draft and not any(not x.get('code') for x in json.loads(draft['boxes'])):continue
                cur=c.execute("INSERT INTO jobs(photo,requested_boxes,request_revision) SELECT id,?,? FROM photos WHERE id=? AND EXISTS(SELECT 1 FROM files WHERE photo=photos.id AND available=1) ON CONFLICT(photo) DO UPDATE SET state='pending',lease=NULL,deadline=NULL,attempts=0,error=NULL,requested_boxes=excluded.requested_boxes,request_revision=excluded.request_revision WHERE jobs.state IN ('done','failed')",(draft['boxes'] if draft else None,draft['revision'] if draft else None,sha));count+=cur.rowcount
        return {'queued':count}
    @app.post('/api/worker/claim')
    def claim(req:Request,manual_boxes:bool=False):
        require(req,'worker')
        with cat.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            now=time.time()
            c.execute("UPDATE jobs SET state=CASE WHEN attempts>=3 THEN 'failed' ELSE 'pending' END,lease=NULL,error='工作程式中斷或逾時' WHERE state='running' AND deadline<?",(now,))
            row=c.execute("SELECT photo,requested_boxes FROM jobs WHERE state='pending' AND (requested_boxes IS NULL OR ?) ORDER BY rowid LIMIT 1",(int(manual_boxes),)).fetchone()
            if not row:return {'job':None}
            sha=row['photo'];lease=secrets.token_hex(24)
            c.execute("UPDATE jobs SET state='running',lease=?,deadline=?,attempts=attempts+1,error=NULL WHERE photo=?",(lease,now+900,sha))
            out={'job':sha,'lease':lease,'context':cat.context(c,sha)}
            if row['requested_boxes'] is not None:
                out['manual_boxes']=json.loads(row['requested_boxes'])
                out['brightness']=c.execute('SELECT brightness FROM photos WHERE id=?',(sha,)).fetchone()[0]
            return out
    @app.get('/api/worker/image/{sha}')
    def original(sha:str,req:Request):
        require(req,'worker')
        lease=req.headers.get('x-job-lease','')
        with cat.connect() as c:
            if not c.execute("SELECT 1 FROM jobs WHERE photo=? AND state='running' AND lease=? AND deadline>?",(sha,lease,time.time())).fetchone():raise HTTPException(409)
        try:return FileResponse(cat.photo_path(sha),media_type='application/octet-stream')
        except FileNotFoundError as e:raise HTTPException(404,str(e))
    @app.post('/api/worker/heartbeat/{sha}')
    def heartbeat(sha:str,req:Request,b:Lease):
        require(req,'worker')
        with cat.connect() as c:
            if not c.execute("UPDATE jobs SET deadline=? WHERE photo=? AND lease=? AND state='running' AND deadline>?",(time.time()+900,sha,b.lease,time.time())).rowcount:raise HTTPException(409)
        return {'ok':True}
    @app.post('/api/worker/finish/{sha}')
    def finish(sha:str,req:Request,b:Finish):
        require(req,'worker');boxes=validated_boxes(b.boxes)
        with cat.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            job=c.execute("SELECT requested_boxes,request_revision FROM jobs WHERE photo=? AND state='running' AND lease=? AND deadline>?",(sha,b.lease,time.time())).fetchone()
            if not job:raise HTTPException(409)
            manual=json.loads(job['requested_boxes']) if job['requested_boxes'] is not None else None
            if manual is not None and not b.error:
                rev=c.execute('SELECT revision,reviewed FROM photos WHERE id=?',(sha,)).fetchone()
                if not rev or rev['revision']!=job['request_revision'] or rev['reviewed'] or len(manual)!=len(boxes) or any(a['box']!=z['box'] or (a.get('code') and a['code']!=z.get('code')) for a,z in zip(manual,boxes)):
                    c.execute("UPDATE jobs SET state='failed',lease=NULL,error='Manual box result did not match the current draft' WHERE photo=?",(sha,))
                    return {'ok':False}
            if b.error:
                c.execute("UPDATE jobs SET state='failed',lease=NULL,error=? WHERE photo=?",(b.error[:500],sha))
            else:
                payload=json.dumps(cat.align_boxes(c,boxes),ensure_ascii=False)
                c.execute('INSERT OR REPLACE INTO results(photo,model,boxes,global_candidates,created,error,blur_suggested) VALUES(?,?,?,?,?,NULL,?)',(sha,b.model,payload,'[]',time.time(),int(b.blur_suggested)))
                if manual is not None:c.execute('INSERT OR REPLACE INTO edits VALUES(?,?,?)',(sha,payload,time.time()))
                c.execute("UPDATE jobs SET state='done',lease=NULL,error=NULL WHERE photo=?",(sha,))
        return {'ok':True}
    from photo_trash import install_trash_routes
    install_trash_routes(app,cat,require)
    from archive_routes import install_archive_routes
    install_archive_routes(app,cat,require)
    app.state.catalog=cat;return app
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--data',default='data');ap.add_argument('--host',default='127.0.0.1');ap.add_argument('--port',type=int,default=8765);ap.add_argument('--ssl-certfile');ap.add_argument('--ssl-keyfile');ap.add_argument('--allow-host',action='append',default=[],help='LAN URLs allowed Host name or IP, no wildcard');ap.add_argument('--family-all',action='store_true',help='Allow read-only access to all indexed photos on a trusted private LAN');args=ap.parse_args()
    if args.host not in ('127.0.0.1','localhost','::1') and not args.allow_host:ap.error('LAN 模式請以 --allow-host 指定伺服器名稱或 IP（可重複）')
    if any('*' in x for x in args.allow_host):ap.error('不允許萬用 Host')
    directory=Path(args.data);directory.mkdir(parents=True,exist_ok=True);secret=directory/'tokens.json'
    if secret.exists():tokens=json.loads(secret.read_text())
    else:
        tokens={'owner':secrets.token_urlsafe(32),'worker':secrets.token_urlsafe(32)}
        with open(secret,'x',encoding='utf-8') as f:json.dump(tokens,f)
        if os.name!='nt':secret.chmod(0o600)
    print('管理員金鑰：'+tokens['owner']);print('GPU 工作程式金鑰：'+tokens['worker'])
    print('家用 LAN 服務請限制 Windows Firewall 範圍，切勿做 Internet port forwarding。')
    import uvicorn
    uvicorn.run(make_app(directory,tokens['owner'],tokens['worker'],['localhost','127.0.0.1',*args.allow_host],family_all=args.family_all),host=args.host,port=args.port,ssl_certfile=args.ssl_certfile,ssl_keyfile=args.ssl_keyfile)
if __name__=='__main__':main()
