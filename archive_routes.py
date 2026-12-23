"""Owner-only archive planning UI. No archive job runs automatically."""
import collections, datetime as dt, json, re, threading, uuid
from pathlib import Path
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from archive_preview import load_checklists, build, report
from archive_apply import apply, manifest_hash

class PreviewRequest(BaseModel):
    root:int
    year:int
    mode:str='inbox'
    snapshot:str
class ApplyRequest(BaseModel):
    root:int
    year:int
    mode:str
    preview:str
    selection:str='matched'
    sha256:str
    confirmation:str
def install_archive_routes(app,cat,require):
    folder=cat.dir/'archive-previews'
    lock=cat.maintenance_lock
    state={'state':'idle'}
    def base_name(s):
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,120}',s) or s in ('.','..'):raise HTTPException(400,'Invalid identifier')
        return s
    def rootpath(rid):
        row=next((x for x in cat.roots() if x['id']==rid),None)
        if row is None:raise HTTPException(404,'Photo root not registered')
        return Path(row['path']).resolve()
    def plan_path(name):
        p=folder/base_name(name)/'archive-plan.json'
        if not p.is_file() or not p.resolve().is_relative_to(folder.resolve()):raise HTTPException(404,'Preview not found')
        return p
    def summarize(p):
        plan=json.loads(p.read_text(encoding='utf-8'))
        rows=plan['rows']
        return {'id':p.parent.name,'source':plan['source'],'target':plan['target'],'folders':len(plan['folders']),'counts':dict(collections.Counter(r['status'] for r in rows)),'sha256':manifest_hash(p)}
    def start(kind,fn):
        if not lock.acquire(blocking=False):raise HTTPException(409,'Archive task already running')
        state.clear();state.update(state='running',kind=kind)
        def run():
            try:result=fn();state.clear();state.update(state='done',kind=kind,result=result)
            except Exception as e:state.clear();state.update(state='error',kind=kind,error=str(e))
            finally:lock.release()
        threading.Thread(target=run,daemon=True).start()
        return {'state':'started','kind':kind}
    @app.get('/archive/')
    def archive_page():
        return FileResponse(Path(__file__).with_name('static')/'archive.html')
    @app.get('/api/archive/info')
    def info(req:Request):
        require(req,'owner')
        previews=[];snapshots=[]
        if folder.exists():
            for p in sorted(folder.iterdir(),key=lambda x:x.name,reverse=True):
                if p.is_file() and p.suffix.lower() in ('.json','.csv') and p.name.startswith('checklists-'):
                    snapshots.append(p.name)
                elif p.is_dir() and (p/'archive-plan.json').is_file():
                    try:previews.append(summarize(p/'archive-plan.json'))
                    except (OSError,ValueError,KeyError):pass
        return {'roots':cat.roots(),'snapshots':snapshots,'previews':previews,'job':dict(state)}
    @app.post('/api/archive/checklists')
    async def upload(req:Request):
        require(req,'owner'); kind=req.query_params.get('kind','csv')
        if kind not in ('csv','json'):raise HTTPException(400,'CSV or JSON required')
        data=bytearray()
        async for chunk in req.stream():
            if len(data)+len(chunk)>64*1024*1024:raise HTTPException(413,'Snapshot exceeds 64 MB')
            data.extend(chunk)
        folder.mkdir(parents=True,exist_ok=True)
        name='checklists-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]+'.'+kind
        p=folder/name
        try:
            p.write_bytes(data);rows,coverage=load_checklists(p)
            if not rows:raise ValueError('No checklist rows')
        except (OSError,ValueError,KeyError,TypeError) as e:
            p.unlink(missing_ok=True);raise HTTPException(400,str(e))
        return {'snapshot':name,'checklists':len(rows)}
    @app.get('/api/archive/preview/{name}')
    def get_preview(name:str,req:Request):
        require(req,'owner');p=plan_path(name)
        result=summarize(p);plan=json.loads(p.read_text(encoding='utf-8'))
        result['rows']=plan['rows'];return result
    @app.get('/api/archive/download/{name}/{file}')
    def download(name:str,file:str,req:Request):
        require(req,'owner');p=plan_path(name)
        if file not in ('archive-preview.html','archive-plan.csv','archive-plan.json'):raise HTTPException(404)
        return FileResponse(p.parent/file,filename=file)
    @app.post('/api/archive/preview')
    def preview(req:Request,b:PreviewRequest):
        require(req,'owner')
        if b.mode not in ('legacy','inbox') or not 1900<=b.year<=2100:raise HTTPException(400,'Invalid scope')
        root=rootpath(b.root);source=root if b.mode=='legacy' else root/'ToArchive'
        if not source.is_dir() or source.is_symlink() or source.is_junction():raise HTTPException(400,'Source folder missing or linked')
        snapshot=folder/base_name(b.snapshot)
        if not snapshot.is_file() or not snapshot.resolve().is_relative_to(folder.resolve()):raise HTTPException(404,'Checklist snapshot missing')
        target=root/f'{b.year} eBird'
        manual=root/'ManualReview'/str(b.year)
        def work():
            checks,cov=load_checklists(snapshot)
            rows,dates=build(source.resolve(),target,b.year,checks,cov,cat.db,manual)
            out=folder/(str(b.year)+'-'+b.mode+'-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
            result=report(rows,dates,out,source.resolve(),target);result['preview']=out.name
            return result
        return start('preview',work)
    @app.post('/api/archive/apply')
    def apply_endpoint(req:Request,b:ApplyRequest):
        require(req,'owner')
        if b.mode not in ('legacy','inbox') or b.selection not in ('matched','unmatched','both') or not 1900<=b.year<=2100:raise HTTPException(400,'Invalid scope')
        if b.confirmation!='MOVE REVIEWED FILES':raise HTTPException(400,'Explicit confirmation required')
        p=plan_path(b.preview);root=rootpath(b.root)
        if manifest_hash(p)!=b.sha256:raise HTTPException(409,'Preview changed; review again')
        # The only execution entry point; the user must select a reviewed plan and confirm.
        return start('apply',lambda:apply(p,root,b.year,b.mode,b.selection,True,b.sha256,cat.db))
