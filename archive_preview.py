"""Read-only eBird archive preview (no move/copy/delete operations)."""
import argparse, collections, csv, datetime as dt, hashlib, html, json, os, re, sqlite3
from pathlib import Path
from PIL import Image

IMAGE_EXT={'.jpg','.jpeg','.png','.webp','.tif','.tiff','.bmp'}
MEDIA_EXT=IMAGE_EXT|{'.heic','.heif','.avif','.raw','.arw','.cr2','.cr3','.nef','.nrw','.dng','.raf','.rw2','.orf','.mp4','.mov','.avi','.mkv','.mts','.m4v'}
def parse_date(s):
    for fmt in ('%Y-%m-%d','%m/%d/%Y','%Y/%m/%d'):
        try:return dt.datetime.strptime(s,fmt).date()
        except (ValueError,TypeError):pass
    return None
def parse_time(s):
    for fmt in ('%H:%M:%S','%H:%M','%I:%M %p','%I:%M:%S %p'):
        try:return dt.datetime.strptime(s,fmt).time()
        except (ValueError,TypeError):pass
    return None
def load_checklists(p):
    if p.suffix.lower()=='.json':
        obj=json.loads(p.read_text(encoding='utf-8-sig'))
        raw=obj['checklists'] if isinstance(obj,dict) else obj
        coverage=set(obj.get('coverage_dates',[])) if isinstance(obj,dict) and obj.get('coverage_dates') else None
        rows=[dict(zip(('id','date','time','duration','location'),r)) if isinstance(r,list) else r for r in raw]
    else:
        coverage=None
        with p.open(encoding='utf-8-sig',newline='') as f:
            rows=[{'id':r.get('Submission ID'),'date':r.get('Date'),'time':r.get('Time'),'duration':r.get('Duration (Min)'),'location':r.get('Location')} for r in csv.DictReader(f)]
    unique={}
    for row in rows:
        date=parse_date(row.get('date')); t=parse_time(row.get('time'))
        if not date or not row.get('id'):continue
        start=dt.datetime.combine(date,t) if t else None
        try:duration=float(row.get('duration')) if row.get('duration') not in ('',None) else None
        except (ValueError,TypeError):duration=None
        end=start+dt.timedelta(minutes=duration) if start and duration and duration>0 else None
        item={'id':row['id'],'date':date,'start':start,'end':end,'location':row.get('location') or ''}
        if row['id'] in unique and item!=unique[row['id']]:raise ValueError('Conflicting checklist rows for '+row['id'])
        unique[row['id']]=item
    return list(unique.values()),coverage
def capture_info(p):
    # DateTime (EXIF 306) can describe an edited file; it is not a capture timestamp.
    with Image.open(p) as im:
        e=im.getexif()
        raw=e.get(36867)
        if not raw:
            try:raw=e.get_ifd(34665).get(36867)
            except (ValueError,KeyError,AttributeError):pass
        w,h=im.size
        if e.get(274) in (5,6,7,8):w,h=h,w
        if not raw:return None,w,h
        try:return dt.datetime.strptime(str(raw)[:19],'%Y:%m:%d %H:%M:%S'),w,h
        except (ValueError,TypeError):return None,w,h
def capture_original(p):return capture_info(p)[0]
def classify(captured,day,rows,coverage):
    if not captured:return 'review','Missing EXIF DateTimeOriginal',[]
    if captured.date()!=day:return 'review','EXIF capture date differs from folder date',[]
    if coverage is not None and any(x.isoformat() not in coverage for x in (day-dt.timedelta(days=1),day)):
        return 'review','Checklist coverage is incomplete for this date',[]
    valid=[r for r in rows if r['start'] and r['end'] and r['start']<=captured<=r['end']]
    # Missing end time may overlap any later capture on that date; no assumed duration.
    incomplete=[r for r in rows if r['date']==day and not r['end'] and (not r['start'] or r['start']<=captured)]
    if len(valid)>1:return 'review','Overlapping complete checklist intervals',valid+incomplete
    if incomplete:return 'review','Potential overlap with checklist missing start/duration',valid+incomplete
    if len(valid)==1:return 'matched','One complete checklist interval',valid
    return 'unmatched','Outside every complete checklist interval',[]
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while block:=f.read(1024*1024):h.update(block)
    return h.hexdigest()
def indexed(dbpath,root):
    if not dbpath:return {}
    uri=dbpath.resolve().as_uri()+'?mode=ro'
    from contextlib import closing
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        roots=db.execute('SELECT id,path FROM roots').fetchall()
        rid=next((i for i,p in roots if os.path.normcase(os.path.abspath(p))==os.path.normcase(str(root))),None)
        if rid is None:return {}
        return {r[0]:(r[1],r[2],r[3],r[4]) for r in db.execute('SELECT path,photo,size,mtime,available FROM files WHERE root=?',(rid,))}
def build(source,target,year,checklists,coverage,dbpath=None,manual=None):
    if dbpath:
        from archive_index import ArchiveIndex
        with ArchiveIndex(dbpath,source) as ix:
            ix.save_checklists(checklists)
            return _build(source,target,year,checklists,coverage,None,manual,ix)
    return _build(source,target,year,checklists,coverage,None,manual,None)
def _build(source,target,year,checklists,coverage,dbpath=None,manual=None,ix=None):
    manual=manual or target.parent/'ManualReview'/str(year)
    rows=[]; idx=indexed(dbpath,source)
    candidates=[]
    for p in sorted(source.iterdir()):
        if p.is_dir() and not p.is_symlink() and not p.is_junction() and re.fullmatch(fr'{year}-\d{{2}}-\d{{2}}',p.name) and parse_date(p.name):
            candidates.append(p)
    for folder in candidates:
        day=parse_date(folder.name)
        relevant=[r for r in checklists if r['date'] in (day,day-dt.timedelta(days=1)) or (r['end'] and r['end'].date()>=day and r['date']<=day)]
        fingerprint=ix.fingerprint(day,relevant,coverage) if ix else ''
        for directory,dirs,files in os.walk(folder,followlinks=False):
            base=Path(directory);dirs[:]=sorted(x for x in dirs if not (base/x).is_symlink() and not (base/x).is_junction())
            for name in sorted(files):
                p=base/name
                if p.suffix.lower() not in MEDIA_EXT:continue
                rel=p.relative_to(source).as_posix()
                row={'date':folder.name,'source':str(p),'relative':rel,'capture':'','status':'review','reason':'','checklists':'','destination':'','sha256':'','size':0,'mtime_ns':0,'recognition':'not checked','pairing_reused':False,'checklist_ids':[],'fingerprint':''}
                try:
                    if p.is_symlink() or not p.resolve().is_relative_to(folder.resolve()):raise ValueError('Link or path outside date folder')
                    st=p.stat();row.update(size=st.st_size,mtime_ns=st.st_mtime_ns)
                    if p.suffix.lower() not in IMAGE_EXT:raise ValueError('Unsupported media format; no automatic movement')
                    captured,w,h=capture_info(p);row['capture']=captured.isoformat(' ') if captured else ''
                    sha=ix.checksum(p,st,digest) if ix else digest(p)
                    after=p.stat()
                    if (after.st_size,after.st_mtime_ns)!=(st.st_size,st.st_mtime_ns):raise ValueError('Source changed during preview')
                    cached=ix.cached(sha,day.isoformat(),fingerprint,row['capture'],relevant) if ix else None
                    status,reason,matches=cached or classify(captured,day,relevant,coverage)
                    row.update(sha256=sha,pairing_reused=bool(cached),checklist_ids=[m['id'] for m in matches],fingerprint=fingerprint)
                    if ix:
                        row['recognition']=ix.record(p,sha,st,row['capture'] or day.isoformat(),'EXIF' if captured else 'folder',w,h,day.isoformat(),fingerprint,status,reason,matches)
                    row.update(status=status,reason=reason,checklists='; '.join(m['id']+' '+m['location']+' '+(m['start'].strftime('%H:%M') if m['start'] else '?')+'–'+(m['end'].strftime('%H:%M') if m['end'] else '?') for m in matches))
                    if status in ('matched','unmatched'):
                        dest=(target/'Bird' if status=='matched' else manual)/p.relative_to(source)
                        row['destination']=str(dest)
                        if dest.exists() or dest.is_symlink():
                            row.update(status='review',reason='Destination exists; never overwrite')
                        else:
                            pass
                except (OSError,ValueError,Image.DecompressionBombError) as ex:row.update(status='review',reason=str(ex))
                rows.append(row)
    # Check case-insensitive destination collisions even when the output tree does not exist.
    destinations=collections.Counter(os.path.normcase(r['destination']) for r in rows if r['status'] in ('matched','unmatched'))
    for row in rows:
        if row['status'] in ('matched','unmatched') and destinations[os.path.normcase(row['destination'])]>1:row.update(status='review',reason='Multiple proposed sources share a destination')
    return sorted(rows,key=lambda r:(r['date'],r['capture'] or '9999',r['relative'])),[p.name for p in candidates]
def report(rows,folders,out,source,target):
    out.mkdir(parents=True,exist_ok=False)
    counter=collections.Counter(r['status'] for r in rows)
    columns=['date','relative','capture','status','reason','checklists','destination','sha256','size','mtime_ns','source','recognition','pairing_reused','checklist_ids','fingerprint']
    with (out/'archive-plan.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=columns);w.writeheader();w.writerows(rows)
    (out/'archive-plan.json').write_text(json.dumps({'source':str(source),'target':str(target),'folders':folders,'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
    def esc(s):return html.escape(str(s))
    parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>eBird Archive Preview</title><style>body{font:14px/1.5 Segoe UI,Microsoft JhengHei,sans-serif;margin:12px;color:#22372b}h1{font-size:23px;margin:0}details{border:1px solid #ccd6cc;margin:6px 0;padding:6px}summary{cursor:pointer;font-weight:bold}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #dfe7df;text-align:left;padding:4px;vertical-align:top;font-size:12px;overflow-wrap:anywhere}.matched{color:#236040}.review{color:#a35b0a}.unmatched{color:#68706b}caption{text-align:left}button{font:inherit;margin:4px}p{margin:4px 0}</style><h1>eBird Archive Preview</h1><p><b>READ ONLY — NO PHOTOS MOVED, RENAMED OR DELETED</b></p>',f'<p>Source: {esc(source)}<br>Proposed target: {esc(target)}</p>',f'<p>{len(folders)} date folders · {len(rows)} media files · <b>{counter["matched"]} matched</b> · {counter["unmatched"]} unmatched · {counter["review"]} review</p>','<p>Matched photos are proposed for Bird; confirmed unmatched photos for ManualReview. Ambiguous photos remain in place. Nothing has been moved.</p><button onclick="document.querySelectorAll(\'details\').forEach(x=>x.open=true)">Expand all</button><button onclick="document.querySelectorAll(\'details\').forEach(x=>x.open=false)">Collapse all</button>']
    groups=collections.defaultdict(list)
    for row in rows:groups[row['date']].append(row)
    for day in folders:
        group=groups[day];n=collections.Counter(r['status'] for r in group)
        parts.append(f'<details><summary>{esc(day)} · {len(group)} files · <span class="matched">{n["matched"]} matched</span> / {n["unmatched"]} unmatched / <span class="review">{n["review"]} review</span></summary><table><thead><tr><th>Filename</th><th>Capture time</th><th>Status / reason</th><th>Checklist interval</th><th>Recognition</th><th>Proposed destination</th></tr></thead><tbody>')
        for r in group:
            parts.append(f'<tr><td>{esc(r["relative"])}</td><td>{esc(r["capture"])}</td><td class="{r["status"]}">{esc(r["status"])} — {esc(r["reason"])}</td><td>{esc(r["checklists"])}</td><td>{esc(r.get("recognition","not checked"))}</td><td>{esc(r["destination"]) if r["status"] in ("matched","unmatched") else "Keep in place"}</td></tr>')
        parts.append('</tbody></table></details>')
    parts.append('</html>')
    (out/'archive-preview.html').write_text(''.join(parts),encoding='utf-8')
    return {'folders':len(folders),'media_files':len(rows),'status':dict(counter),'reasons':dict(collections.Counter(r['reason'] for r in rows if r['status']=='review')),'matched_bytes':sum(r['size'] for r in rows if r['status']=='matched'),'recognition':dict(collections.Counter(r.get('recognition','not checked') for r in rows)),'pairing_reused':sum(bool(r.get('pairing_reused')) for r in rows)}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,required=True);ap.add_argument('--target',type=Path,required=True);ap.add_argument('--year',type=int,required=True);ap.add_argument('--checklists',type=Path,required=True);ap.add_argument('--catalog',type=Path);ap.add_argument('--out',type=Path,required=True);ap.add_argument('--manual-review',type=Path);a=ap.parse_args()
    source=a.source.resolve();target=a.target.resolve();out=a.out.resolve()
    if out.is_relative_to(source) or out.is_relative_to(target):raise ValueError('Preview output must be outside source and destination')
    if target==source:raise ValueError('Source and destination must differ')
    checklists,coverage=load_checklists(a.checklists)
    rows,folders=build(source,target,a.year,checklists,coverage,a.catalog,a.manual_review.resolve() if a.manual_review else None)
    print(json.dumps(report(rows,folders,out,source,target),ensure_ascii=False))
if __name__=='__main__':main()
