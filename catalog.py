"""Local-only photo catalog. Originals are never modified."""
import csv, hashlib, io, json, os, re, sqlite3, threading, time, uuid, zipfile
from datetime import datetime, timedelta
from pathlib import Path
from PIL import Image, ImageOps

EXTENSIONS={'.jpg','.jpeg','.png','.webp','.tif','.tiff','.bmp'}
ALIASES=json.loads(Path(__file__).with_name('aliases.json').read_text(encoding='utf-8'))
SCHEMA="""
CREATE TABLE IF NOT EXISTS roots(id INTEGER PRIMARY KEY,path TEXT UNIQUE NOT NULL,label TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS photos(id TEXT PRIMARY KEY,captured TEXT,date_source TEXT,width INTEGER,height INTEGER,revision INTEGER DEFAULT 0,shared INTEGER DEFAULT 0,checklist TEXT,auto_checklist TEXT,reviewed INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS files(root INTEGER,path TEXT,photo TEXT,size INTEGER,mtime INTEGER,available INTEGER DEFAULT 1, PRIMARY KEY(root,path), FOREIGN KEY(root) REFERENCES roots(id), FOREIGN KEY(photo) REFERENCES photos(id));
CREATE INDEX IF NOT EXISTS files_photo ON files(photo,available);
CREATE INDEX IF NOT EXISTS photos_date ON photos(captured,id);
CREATE TABLE IF NOT EXISTS taxa(code TEXT PRIMARY KEY,sci TEXT NOT NULL,name TEXT NOT NULL,family TEXT DEFAULT '',genus TEXT DEFAULT '',category TEXT DEFAULT 'species',report_as TEXT DEFAULT '',english TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS taxa_sci ON taxa(sci);
CREATE TABLE IF NOT EXISTS checklists(id TEXT PRIMARY KEY,date TEXT,time TEXT,location_id TEXT,location TEXT,lat REAL,lon REAL,duration REAL);
CREATE INDEX IF NOT EXISTS checklists_date ON checklists(date);
CREATE TABLE IF NOT EXISTS observations(checklist TEXT,sci TEXT,name TEXT,count TEXT,PRIMARY KEY(checklist,sci));
CREATE TABLE IF NOT EXISTS location_alias(alias TEXT PRIMARY KEY,location_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS folder_context(root INTEGER,folder TEXT,location_id TEXT,species TEXT DEFAULT '[]',PRIMARY KEY(root,folder));
CREATE TABLE IF NOT EXISTS results(photo TEXT PRIMARY KEY,model TEXT,boxes TEXT,global_candidates TEXT,created REAL,error TEXT);
CREATE TABLE IF NOT EXISTS edits(photo TEXT PRIMARY KEY,boxes TEXT,updated REAL);
CREATE TABLE IF NOT EXISTS jobs(photo TEXT PRIMARY KEY,state TEXT DEFAULT 'pending',lease TEXT,deadline REAL,attempts INTEGER DEFAULT 0,error TEXT);
"""
def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()
def date_from_folder(path):
    for part in reversed(Path(path).parts):
        for m in re.finditer(r'(?<!\d)(20\d{2})[-_./ 年]?(\d{2})[-_./ 月]?(\d{2})(?!\d)',part):
            try:return datetime(*map(int,m.groups())).date().isoformat()
            except ValueError:pass
    return None
def metadata(path):
    with Image.open(path) as im:
        e=im.getexif(); raw=e.get(36867)
        if not raw:
            try:raw=e.get_ifd(34665).get(36867)
            except (ValueError,KeyError,AttributeError):pass
        w,h=im.size
        if e.get(274) in (5,6,7,8):w,h=h,w
        if raw:
            try:return datetime.strptime(str(raw)[:19],'%Y:%m:%d %H:%M:%S').isoformat(' '),'EXIF',w,h
            except ValueError:pass
    date=date_from_folder(path)
    return date or datetime.fromtimestamp(path.stat().st_mtime).date().isoformat(),'folder' if date else 'file date',w,h
def fields(raw):
    return {re.sub(r'[ _-]+','_',k.strip().upper()):str(v or '').strip() for k,v in raw.items() if k}
def csv_rows(data):
    if data.startswith(b'PK'):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            files=[i for i in z.infolist() if i.filename.lower().endswith('.csv') and not i.is_dir()]
            if len(files)!=1 or files[0].file_size>128*1024*1024:raise ValueError('ZIP 必須包含且僅包含一個 CSV，解壓後不超過 128 MB')
            data=z.read(files[0])
    return csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
def normdate(s):
    for fmt in ('%Y-%m-%d','%m/%d/%Y','%Y/%m/%d'):
        try:return datetime.strptime(s,fmt).date().isoformat()
        except ValueError:pass
    raise ValueError('日期格式無法解析：'+s)
def number(s):
    try:return float(s) if s else None
    except ValueError:return None
def normalize_time(s):
    for fmt in ('%H:%M','%H:%M:%S','%I:%M %p','%I:%M:%S %p'):
        try:return datetime.strptime(s,fmt).strftime('%H:%M:%S')
        except ValueError:pass
    return ''
def short_name(code,name):
    aliases=[k for k,v in ALIASES.items() if v['code']==code or code in v.get('codes',[])]
    return min(aliases,key=len) if aliases else name
class ClosingConnection(sqlite3.Connection):
    def __exit__(self,*args):
        try:return super().__exit__(*args)
        finally:self.close()
class Catalog:
    def __init__(self,directory):
        self.dir=Path(directory).resolve(); self.dir.mkdir(parents=True,exist_ok=True)
        self.db=self.dir/'catalog.sqlite3'; self.cache=self.dir/'thumbs'; self.cache.mkdir(exist_ok=True)
        self.thumbnail_slots=threading.BoundedSemaphore(2);self.scan_lock=threading.Lock();self.maintenance_lock=threading.Lock();self.scan_status={'state':'idle'}
        with self.connect() as c:
            c.executescript(SCHEMA)
            if "blur_suggested" not in {r["name"] for r in c.execute("PRAGMA table_info(results)")}:c.execute("ALTER TABLE results ADD COLUMN blur_suggested INTEGER NOT NULL DEFAULT 0")
            if 'auto_checklist' not in {r['name'] for r in c.execute('PRAGMA table_info(photos)')}:c.execute('ALTER TABLE photos ADD COLUMN auto_checklist TEXT')
            c.execute('CREATE INDEX IF NOT EXISTS photos_auto ON photos(auto_checklist)')
            if 'brightness' not in {r['name'] for r in c.execute('PRAGMA table_info(photos)')}:c.execute('ALTER TABLE photos ADD COLUMN brightness REAL NOT NULL DEFAULT 1.0')
            c.execute('CREATE INDEX IF NOT EXISTS photos_checklist_order ON photos(COALESCE(checklist,auto_checklist),captured,id)')
            jobcols={r['name'] for r in c.execute('PRAGMA table_info(jobs)')}
            if 'requested_boxes' not in jobcols:c.execute('ALTER TABLE jobs ADD COLUMN requested_boxes TEXT')
            if 'request_revision' not in jobcols:c.execute('ALTER TABLE jobs ADD COLUMN request_revision INTEGER')
            if 'english' not in {r['name'] for r in c.execute('PRAGMA table_info(taxa)')}:c.execute("ALTER TABLE taxa ADD COLUMN english TEXT DEFAULT ''")
    def connect(self):
        db=sqlite3.connect(self.db,timeout=30,factory=ClosingConnection);db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA journal_mode=WAL');return db
    def roots(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM roots ORDER BY id')]
    def add_root(self,path,label):
        p=Path(path).expanduser()
        if not p.is_absolute() or not p.is_dir():raise ValueError('請輸入伺服器上存在的完整資料夾路徑')
        p=p.resolve()
        with self.connect() as c:
            c.execute('INSERT OR IGNORE INTO roots(path,label) VALUES(?,?)',(str(p),label.strip() or p.name))
            return c.execute('SELECT id FROM roots WHERE path=?',(str(p),)).fetchone()[0]
    def scan(self,rid):
        if not self.scan_lock.acquire(blocking=False):raise ValueError('已有掃描進行中')
        try:
            with self.connect() as c:
                root=c.execute('SELECT * FROM roots WHERE id=?',(rid,)).fetchone()
            if not root:raise ValueError('找不到資料夾')
            base=Path(root['path']);seen=set();errors=[];n=0
            self.scan_status={'state':'running','root':rid,'files':0,'errors':[]}
            if not base.is_dir():raise ValueError('資料夾離線，保留既有紀錄')
            def onerror(err):errors.append(str(err))
            for folder,dirs,files in os.walk(base,followlinks=False,onerror=onerror):
                dirs[:]=[d for d in dirs if not (Path(folder)/d).is_symlink()]
                for name in files:
                    p=Path(folder)/name
                    if p.suffix.lower() not in EXTENSIONS or p.is_symlink():continue
                    rel=p.relative_to(base).as_posix();seen.add(rel)
                    try:
                        stat=p.stat()
                        with self.connect() as c:
                            old=c.execute('SELECT * FROM files WHERE root=? AND path=?',(rid,rel)).fetchone()
                            if old and old['size']==stat.st_size and old['mtime']==stat.st_mtime_ns:
                                c.execute('UPDATE files SET available=1 WHERE root=? AND path=?',(rid,rel))
                            else:
                                sha=digest(p);captured,source,w,h=metadata(p);after=p.stat()
                                if (after.st_size,after.st_mtime_ns)!=(stat.st_size,stat.st_mtime_ns):raise ValueError('檔案掃描中變更，請重試')
                                c.execute('INSERT OR IGNORE INTO photos(id,captured,date_source,width,height) VALUES(?,?,?,?,?)',(sha,captured,source,w,h))
                                c.execute('INSERT INTO files(root,path,photo,size,mtime,available) VALUES(?,?,?,?,?,1) ON CONFLICT(root,path) DO UPDATE SET photo=excluded.photo,size=excluded.size,mtime=excluded.mtime,available=1',(rid,rel,sha,stat.st_size,stat.st_mtime_ns))
                        n+=1;self.scan_status['files']=n
                    except (OSError,ValueError,sqlite3.Error,Image.DecompressionBombError) as e:
                        errors.append(f'{rel}: {e}')
            if not errors:
                with self.connect() as c:
                    for r in c.execute('SELECT path FROM files WHERE root=? AND available=1',(rid,)).fetchall():
                        if r['path'] not in seen:c.execute('UPDATE files SET available=0 WHERE root=? AND path=?',(rid,r['path']))
            self.relink()
            self.scan_status={'state':'done','files':n,'error_count':len(errors),'errors':errors[:20]}
            return self.scan_status
        except Exception as e:
            self.scan_status={'state':'error','error':str(e)};raise
        finally:self.scan_lock.release()
    def import_taxonomy(self,data):
        rows=list(csv_rows(data));taxa=[]
        for r in rows:
            f=fields(r)
            code,sci,name=f.get('SPECIES_CODE'),f.get('SCIENTIFIC_NAME'),f.get('COMMON_NAME') or f.get('PRIMARY_COM_NAME')
            if code and sci and name:
                taxa.append((code,sci,name,f.get('FAMILY_COM_NAME') or f.get('FAMILY_SCI_NAME',''),sci.split()[0],f.get('CATEGORY','species'),f.get('REPORT_AS',''),'' if re.search(r'[\u3400-\u9fff]',name) else name))
        if not taxa:raise ValueError('找不到 eBird 分類名錄欄位')
        with self.connect() as c:
            c.executemany("INSERT INTO taxa(code,sci,name,family,genus,category,report_as,english) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(code) DO UPDATE SET sci=excluded.sci,name=CASE WHEN excluded.english='' OR taxa.name=taxa.english OR taxa.sci!=excluded.sci THEN excluded.name ELSE taxa.name END,family=CASE WHEN excluded.family!='' OR taxa.sci!=excluded.sci THEN excluded.family ELSE taxa.family END,genus=excluded.genus,category=excluded.category,report_as=excluded.report_as,english=CASE WHEN excluded.english!='' OR taxa.sci!=excluded.sci THEN excluded.english ELSE taxa.english END",taxa)
        return len(taxa)
    def import_ebird(self,data):
        reader=csv_rows(data);required={'SUBMISSION_ID','SCIENTIFIC_NAME','COMMON_NAME','DATE','LOCATION_ID','LOCATION'}
        head={re.sub(r'[ _-]+','_',s.strip().upper()) for s in (reader.fieldnames or [])}
        if not required<=head:raise ValueError('請提供 eBird Download My Data 原始 CSV / ZIP')
        checks={};obs={}
        for r in reader:
            f=fields(r);cid=f['SUBMISSION_ID'];sci=f['SCIENTIFIC_NAME']
            if not cid or not sci:raise ValueError('鳥單 ID 或學名缺漏')
            current=(cid,normdate(f['DATE']),normalize_time(f.get('TIME','')),f['LOCATION_ID'],f['LOCATION'],number(f.get('LATITUDE')),number(f.get('LONGITUDE')),number(f.get('DURATION_(MIN)')))
            if cid in checks and current!=checks[cid]:raise ValueError('同一鳥單的基本資訊不一致：'+cid)
            checks[cid]=current;obs[(cid,sci)]=(cid,sci,f['COMMON_NAME'],f.get('COUNT',''))
        if not obs:raise ValueError('沒有可匯入觀察')
        with self.connect() as c:
            c.executemany('INSERT INTO checklists VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET date=excluded.date,time=excluded.time,location_id=excluded.location_id,location=excluded.location,lat=excluded.lat,lon=excluded.lon,duration=excluded.duration',checks.values())
            # Full replacement only for checklists present in this export; other checklists remain.
            c.executemany('DELETE FROM observations WHERE checklist=?',[(x,) for x in checks])
            c.executemany('INSERT INTO observations VALUES(?,?,?,?)',obs.values())
        self.relink()
        return {'checklists':len(checks),'observations':len(obs)}
    def relink_one(self,c,sha):
        # Review changes only this photo's effective checklist; avoid scanning
        # the entire library after each keyboard confirmation.
        ctx=self.context(c,sha);check=ctx['checklist']
        c.execute('UPDATE photos SET auto_checklist=? WHERE id=? AND checklist IS NULL',(check['id'] if check else None,sha))
    def relink(self):
        # Global recomputation is reserved for imports, scans and alias changes.
        with self.connect() as c:
            ids=[r[0] for r in c.execute('SELECT id FROM photos WHERE checklist IS NULL')]
        for start in range(0,len(ids),500):
            with self.connect() as c:
                for sha in ids[start:start+500]:self.relink_one(c,sha)
    def photo_path(self,sha):
        with self.connect() as c:
            files=c.execute('SELECT r.path AS base,f.path,f.size,f.mtime FROM files f JOIN roots r ON f.root=r.id WHERE photo=? AND available=1',(sha,)).fetchall()
        for f in files:
            base=Path(f['base']).resolve();p=(base/f['path']).resolve()
            if not p.is_relative_to(base):continue
            try:
                st=p.stat()
                if p.is_file() and st.st_size==f['size'] and st.st_mtime_ns==f['mtime']:return p
            except OSError:pass
        raise FileNotFoundError('原始檔案離線或已變更，請重新掃描')
    def thumbnail(self,sha,size):
        p=self.photo_path(sha);out=self.cache/f'{sha}-{size}.jpg'
        if not out.is_file():
            with self.thumbnail_slots:
                if not out.is_file():
                    with Image.open(p) as im:
                        im.draft('RGB',(size,size));im=ImageOps.exif_transpose(im);im.thumbnail((size,size));im=im.convert('RGB')
                        tmp=out.with_name(out.name+uuid.uuid4().hex+'.tmp')
                        try:im.save(tmp,format='JPEG',quality=85);os.replace(tmp,out)
                        finally:tmp.unlink(missing_ok=True)
        return out
    def align_boxes(self,c,boxes):
        def align(b):
            if not b or not b.get('code'):return
            t=c.execute('SELECT * FROM taxa WHERE code=?',(b['code'],)).fetchone()
            if t and b.get('sci') and t['sci']!=b['sci']:t=None
            if not t and b.get('sci'):
                rows=c.execute("SELECT * FROM taxa WHERE sci=? AND category='species'",(b['sci'],)).fetchall()
                if len(rows)==1:t=rows[0]
            if t:b.update(code=t['code'],name=t['name'],sci=t['sci'],english=t['english'] or b.get('english') or b.get('name'))
            elif b.get('name') and not re.search(r'[\u3400-\u9fff]',b['name']):b['english']=b.get('english') or b['name']
            if not t and b.get('code'):
                # No scientific-name matches, retain raw label as candidate rather than falsely mapping.
                known=next((v for v in ALIASES.values() if v['code']==b['code']),None)
                if known:b['name']=known['name']
        for b in boxes:
            align(b)
            for a in b.get('candidates',[]):align(a)
            align(b.get('outside'))
        return boxes
    def species_for(self,c,ids):
        if not ids:return []
        qs=','.join('?' for _ in ids)
        ret=[]
        for o in c.execute(f'SELECT DISTINCT sci,name FROM observations WHERE checklist IN ({qs})',ids):
            taxa=c.execute('SELECT * FROM taxa WHERE sci=?',(o['sci'],)).fetchall()
            species=[t for t in taxa if t['category']=='species']
            t=species[0] if len(species)==1 else taxa[0] if len(taxa)==1 else None
            if t and t['category']!='species' and t['report_as'] and t['category'] in ('issf','intergrade','form','domestic'):
                t=c.execute("SELECT * FROM taxa WHERE code=? AND category='species'",(t['report_as'],)).fetchone()
            if t and t['category']=='species':ret.append(dict(t))
            elif not t:ret.append({'sci':o['sci'],'name':o['name'],'code':None})
        return ret
    def context(self,c,sha):
        p=c.execute('SELECT * FROM photos WHERE id=?',(sha,)).fetchone()
        paths=c.execute('SELECT root,path FROM files WHERE photo=? AND available=1 ORDER BY root,path',(sha,)).fetchall()
        path=paths[0] if paths else None
        explicit=[];location=None;matches=[]
        if path:
            folder=Path(path['path']).parent.as_posix()
            for anc in [Path(folder),*Path(folder).parents]:
                row=c.execute('SELECT * FROM folder_context WHERE root=? AND folder=?',(path['root'],anc.as_posix())).fetchone()
                if row:
                    if not explicit:explicit=json.loads(row['species'])
                    if not location:location=row['location_id']
            # Only whole separated tokens, not ambiguous substrings. Explicit overrides take priority.
            parts=re.split(r'[,，、+＋;；_\s()（）\[\]／/]+',folder)
            auto={ALIASES[s]['code'] for s in parts if s in ALIASES}
            if not explicit:explicit=sorted(auto)
            if not location:
                aliases=c.execute('SELECT * FROM location_alias').fetchall()
                locs={a['location_id'] for a in aliases if a['alias'] in parts}
                if len(locs)==1:location=next(iter(locs))
        if p['captured'] and p['date_source']!='file date':
            day=p['captured'][:10]
            prev=(datetime.fromisoformat(day)-timedelta(days=1)).date().isoformat()
            matches=[dict(r) for r in c.execute('SELECT * FROM checklists WHERE date IN (?,?) ORDER BY time,id',(prev,day))]
        if location:matches=[m for m in matches if m['location_id']==location]
        if p['checklist']:
            selected=c.execute('SELECT * FROM checklists WHERE id=?',(p['checklist'],)).fetchone()
            selected=dict(selected) if selected else None
        else:
            # A single checklist on the same day is NOT enough: check actual interval.
            selected=None
            if p['captured'] and p['date_source']=='EXIF':
                when=datetime.fromisoformat(p['captured']);inside=[];incomplete=[]
                for m in matches:
                    try:
                        start=datetime.fromisoformat(m['date']+' '+m['time']) if m['time'] else None
                        duration=m['duration']
                        if start is not None and duration is not None and duration>0:
                            if start<=when<=start+timedelta(minutes=duration):inside.append(m)
                        elif m['date']==when.date().isoformat() and (not start or start<=when):incomplete.append(m)
                    except (ValueError,TypeError):
                        if m['date']==when.date().isoformat():incomplete.append(m)
                if len(inside)==1 and not incomplete:selected=inside[0]
        candidates=[]
        if explicit:
            for code in explicit:
                t=c.execute('SELECT * FROM taxa WHERE code=?',(code,)).fetchone()
                candidates.append(dict(t) if t else {'code':code,'sci':None,'name':next((a['name'] for a in ALIASES.values() if a['code']==code),code)})
        elif selected:candidates=self.species_for(c,[selected['id']])
        # No one guessed checklist if several same-day checklists remain ambiguous.
        for candidate in candidates:
            candidate['short']=short_name(candidate.get('code'),candidate.get('name',''))
        return {'checklist':selected,'matches':matches,'candidates':candidates,'basis':'folder' if explicit else 'checklist' if selected else 'global'}
    def review_suggestions(self,c,p,boxes,model,blur,has_edit,context=None):
        # One projection for detail, gallery and checklist summaries. Restore
        # provisional v6 ambiguity, without changing raw scores or saved edits.
        if has_edit or p['reviewed'] or blur or not (model or '').startswith('Detector v6 ') or not any(not b.get('code') and b.get('uncertain') for b in boxes):return boxes
        context=context if context is not None else self.context(c,p['id'])
        if context['basis']!='checklist':return boxes
        listed={v.get('code') for v in context['candidates'] if v.get('code')}
        for b in boxes:
            if b.get('code') or not b.get('uncertain') or b.get('outside') or not p['width'] or not p['height'] or len(b.get('box',[]))!=4:continue
            if min(b['box'][2]*p['width'],b['box'][3]*p['height'])<32:continue
            self.align_boxes(c,[b])
            choices=sorted((v for v in b.get('candidates',[]) if v.get('in_checklist') and v.get('code') in listed and isinstance(v.get('score'),(int,float))),key=lambda v:v['score'],reverse=True)
            if len(choices)<2 or choices[0]['score']<.20 or choices[0]['score']-choices[1]['score']>=.008 or abs(choices[0]['score']-float(b.get('score') or 0))>1e-6:continue
            b.update({k:choices[0][k] for k in ('code','name','sci','english','score','in_checklist','global_rank') if k in choices[0]})
        return boxes
    def checklist_groups(self,c,ids):
        # Only checklists represented on the current page. Summaries count all
        # available photos in the itinerary, not just this page or a filter.
        groups={}
        for cid in ids:
            cl=c.execute('SELECT id,date,time,duration,location FROM checklists WHERE id=?',(cid,)).fetchone()
            if not cl:continue
            species=self.species_for(c,[cid]); listed={}
            for v in species:
                if not v.get('code'):continue
                listed[v['code']]={k:v.get(k) for k in ('code','name','english')}
                listed[v['code']]['short']=short_name(v['code'],v['name'])
            seen={};identified=reviewed=total=0
            rows=c.execute("SELECT p.id,p.captured,p.width,p.height,p.reviewed,r.model,r.blur_suggested,e.photo IS NOT NULL AS has_edit,COALESCE(e.boxes,r.boxes,'[]') AS boxes FROM photos p LEFT JOIN results r ON r.photo=p.id LEFT JOIN edits e ON e.photo=p.id WHERE COALESCE(p.checklist,p.auto_checklist)=? AND EXISTS(SELECT 1 FROM files f WHERE f.photo=p.id AND f.available=1) ORDER BY p.captured,(SELECT MIN(f.path) FROM files f WHERE f.photo=p.id AND f.available=1),p.id",(cid,))
            for row in rows:
                total+=1;reviewed+=int(bool(row['reviewed']));identified+=int(bool(row['has_edit'] or row['model']))
                boxes=self.review_suggestions(c,row,json.loads(row['boxes']),row['model'],row['blur_suggested'],row['has_edit'])
                for b in boxes:
                    code=b.get('code')
                    if not code or code in seen:continue
                    if code in listed:seen[code]=listed[code];continue
                    tax=c.execute('SELECT name,english,sci FROM taxa WHERE code=?',(code,)).fetchone()
                    name=tax['name'] if tax and (not b.get('sci') or tax['sci']==b['sci']) else b.get('name') or code
                    seen[code]={'code':code,'name':name,'english':(tax['english'] if tax else None) or b.get('english'),'short':short_name(code,name)}
            groups[cid]={**dict(cl),'species':list(listed.values()),'seen':list(seen.values()),'missing':[v for k,v in listed.items() if k not in seen],'identified':identified,'reviewed':reviewed,'total':total}
        return groups
    def detail(self,sha,owner=True,family_all=False):
        with self.connect() as c:
            p=c.execute('SELECT * FROM photos WHERE id=?',(sha,)).fetchone()
            if not p or (not owner and ((not family_all and not p['shared']) or not c.execute('SELECT 1 FROM files WHERE photo=? AND available=1',(sha,)).fetchone())):return None
            r=c.execute('SELECT * FROM results WHERE photo=?',(sha,)).fetchone()
            edit=c.execute('SELECT * FROM edits WHERE photo=?',(sha,)).fetchone()
            boxes=self.align_boxes(c,json.loads(edit['boxes'] if edit else r['boxes'] if r else '[]'))
            context=self.context(c,sha) if owner else None
            boxes=self.review_suggestions(c,p,boxes,r['model'] if r else None,r['blur_suggested'] if r else False,bool(edit),context)
            for b in boxes:
                t=c.execute('SELECT * FROM taxa WHERE code=?',(b.get('code'),)).fetchone()
                if t and (not b.get('sci') or t['sci']==b['sci']):b.update(name=t['name'],family=t['family'],genus=t['genus'],english=t['english'] or b.get('english'))
                b['short']=short_name(b.get('code'),b.get('name') or '未辨識')
                for candidate in [*b.get('candidates',[]),*([b['outside']] if b.get('outside') else [])]:
                    t=c.execute('SELECT name,sci FROM taxa WHERE code=?',(candidate.get('code'),)).fetchone()
                    if t and t['sci']==candidate.get('sci'):candidate['name']=t['name']
                    candidate['short']=short_name(candidate.get('code'),candidate.get('name',''))
            data={**dict(p),'boxes':boxes,'model':r['model'] if r else None}
            if owner:
                data['result_version']=f"{p['revision']}:{r['created'] if r else None}"
                data['blur_suggested']=bool(r['blur_suggested']) if r else False
                data['paths']=[dict(f) for f in c.execute('SELECT root,path,available FROM files WHERE photo=?',(sha,))]
                context['checklist_species']={}
                for cid in {m['id'] for m in context['matches']} | ({context['checklist']['id']} if context['checklist'] else set()):
                    context['checklist_species'][cid]=[{**{k:v.get(k) for k in ('code','name','english','sci')},'short':short_name(v.get('code'),v.get('name',''))} for v in self.species_for(c,[cid]) if v.get('code')]
                data['context']=context
                data['archive_links']=[]
                if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='archive_file_links'").fetchone():
                    for a in c.execute('SELECT a.* FROM archive_file_links a JOIN files f ON a.root=f.root AND a.path=f.path AND a.photo=f.photo WHERE f.available=1 AND a.photo=?',(sha,)):
                        ids=json.loads(a['checklist_ids']);checks=[]
                        for cid in ids:
                            r=c.execute('SELECT * FROM archive_checklists WHERE id=?',(cid,)).fetchone()
                            if r:checks.append(dict(r))
                        data['archive_links'].append({'path':a['path'],'status':a['status'],'checklists':checks})
                data['job']=dict(j) if (j:=c.execute('SELECT state,attempts,error,requested_boxes IS NOT NULL AS manual FROM jobs WHERE photo=?',(sha,)).fetchone()) else None
            else:
                data={k:data[k] for k in ('id','captured','width','height','boxes','brightness')}
                data['boxes']=[{k:b[k] for k in ('box','code','name','english','short','family','genus') if k in b} for b in boxes]
            return data
    def folders(self):
        with self.connect() as c:
            out=[]
            for r in c.execute('SELECT root,path FROM files WHERE available=1 ORDER BY root,path'):
                out.append({'root':r['root'],'folder':Path(r['path']).parent.as_posix()})
            return [dict(root=k[0],folder=k[1],count=v) for k,v in __import__('collections').Counter((x['root'],x['folder']) for x in out).items()]
