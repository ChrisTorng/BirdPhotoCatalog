"""Apply a previously reviewed archive plan, with no overwrite or folder deletion.

Default is a dry run. Execute only after explicitly selecting records and
confirming the SHA-256 of the reviewed plan. Windows only for real moves.
"""
import argparse, datetime as dt, hashlib, json, os, re
from pathlib import Path, PurePosixPath
from archive_preview import digest, parse_date

def manifest_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def guarded_path(root, relative):
    p=PurePosixPath(relative)
    if p.is_absolute() or not p.parts or any(x in ('..','.') or ':' in x or '\\' in x for x in p.parts):
        raise ValueError('Unsafe relative path')
    root=root.absolute()
    if root.is_symlink() or root.is_junction():raise ValueError('Root is a link or junction')
    cur=root
    for part in p.parts:
        cur=cur/part
        if cur.is_symlink() or cur.is_junction():raise ValueError('Link or junction in path')
    if not cur.resolve().is_relative_to(root.resolve()):raise ValueError('Path outside expected root')
    return cur

def prepare(plan,pictures,year,mode,selection,verify_hash=True):
    pictures=pictures.resolve()
    source=pictures if mode=='legacy' else pictures/'ToArchive'
    target=pictures/f'{year} eBird'/'Bird'
    manual=pictures/'ManualReview'/str(year)
    if Path(plan['source']).resolve()!=source.resolve() or Path(plan['target']).resolve()!=target.parent.resolve():
        raise ValueError('Plan source or target differs from the explicitly selected scope')
    chosen={'matched','unmatched'} if selection=='both' else {selection}
    seen=set(); ready=[]; skipped=[]
    for row in plan['rows']:
        if row['status'] not in chosen:continue
        try:
            relative=row['relative'];date=PurePosixPath(relative).parts[0]
            if not re.fullmatch(fr'{year}-\d{{2}}-\d{{2}}',date) or not parse_date(date) or date!=row['date']:
                raise ValueError('Not a pure date item in the selected year')
            src=guarded_path(source,relative)
            if row['status']=='matched':dest=guarded_path(pictures,f'{year} eBird/Bird/'+relative)
            else:dest=guarded_path(pictures,'ManualReview/'+str(year)+'/'+relative)
            if Path(row['source']).absolute()!=src.absolute() or Path(row['destination']).absolute()!=dest.absolute():
                raise ValueError('Proposed path changed')
            key=os.path.normcase(str(dest))
            if key in seen:raise ValueError('Duplicate destination')
            seen.add(key)
            if dest.exists() or dest.is_symlink() or dest.is_junction():raise FileExistsError('Destination exists')
            if not src.is_file():raise ValueError('Source missing')
            if src.drive.casefold()!=dest.drive.casefold():raise ValueError('Cross-volume move refused')
            st=src.stat()
            if (st.st_size,st.st_mtime_ns)!=(row['size'],row['mtime_ns']):raise ValueError('Source changed since preview')
            expected=row.get('sha256','')
            if not re.fullmatch('[0-9a-f]{64}',expected):raise ValueError('Missing verified checksum')
            if verify_hash and digest(src)!=expected:raise ValueError('Source checksum differs')
            after=src.stat()
            if (after.st_size,after.st_mtime_ns)!=(st.st_size,st.st_mtime_ns):raise ValueError('Source changed during verification')
            ready.append((row,src,dest))
        except (OSError,ValueError,KeyError,TypeError) as e:
            skipped.append({'relative':row.get('relative'),'reason':str(e)})
    return ready,skipped

def apply(plan_file,pictures,year,mode='inbox',selection='matched',execute=False,confirm_sha256=None,catalog=None):
    plan_file=plan_file.resolve()
    sha=manifest_hash(plan_file);plan=json.loads(plan_file.read_text(encoding='utf-8'))
    if execute and (confirm_sha256!=sha or os.name!='nt'):
        raise ValueError('Execute requires the exact reviewed plan checksum and Windows')
    if execute and not catalog:raise ValueError('Catalog DB is required for a real move')
    ready,skipped=prepare(plan,pictures,year,mode,selection,verify_hash=not execute)
    result={'plan_sha256':sha,'selection':selection,'ready':len(ready),'skipped':skipped,'moved':0,'executed':execute}
    if not execute:return result
    journal=plan_file.parent/('move-journal-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.jsonl')
    # Journal lives with the preview, not in the photo library.
    with journal.open('x',encoding='utf-8') as f:
        def log(item):f.write(json.dumps(item,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
        for row,src,dest in ready:
            try:
                # Recheck all path components, conflicts and expected content immediately before rename.
                relative=row['relative']
                src2=guarded_path(pictures if mode=='legacy' else pictures/'ToArchive',relative)
                dest2=guarded_path(pictures,(f'{year} eBird/Bird/' if row['status']=='matched' else f'ManualReview/{year}/')+relative)
                if src2!=src or dest2!=dest:raise ValueError('Path changed')
                if dest.exists() or dest.is_symlink() or dest.is_junction():raise FileExistsError('Destination exists')
                st=src.stat()
                if (st.st_size,st.st_mtime_ns)!=(row['size'],row['mtime_ns']) or digest(src)!=row['sha256']:raise ValueError('Source changed after preflight')
                after=src.stat()
                if (after.st_size,after.st_mtime_ns)!=(st.st_size,st.st_mtime_ns):raise ValueError('Source changed during verification')
                from archive_index import verify_before_move,update_after_move
                verify_before_move(catalog,src,dest,row['sha256'],row['status'],row.get('checklist_ids',[]),row.get('fingerprint',''))
                dest.parent.mkdir(parents=True,exist_ok=True)
                if guarded_path(pictures,(f'{year} eBird/Bird/' if row['status']=='matched' else f'ManualReview/{year}/')+relative)!=dest:raise ValueError('Destination path changed')
                log({'state':'intent','source':str(src),'destination':str(dest),'sha256':row['sha256']})
                # On Windows os.rename fails if destination exists, unlike POSIX overwrite semantics.
                # Same volume only: a rename is a move, not a copy. No directory is ever removed.
                os.rename(src,dest)
                result['moved']+=1
                log({'state':'moved','source':str(src),'destination':str(dest)})
                try:
                    update_after_move(catalog,src,dest,row['sha256'],dest.stat())
                    log({'state':'indexed','source':str(src),'destination':str(dest)})
                except Exception as ex:
                    log({'state':'moved_index_pending','source':str(src),'destination':str(dest),'reason':str(ex)})
                    result.setdefault('index_pending',[]).append({'relative':row['relative'],'reason':str(ex)})
            except (OSError,ValueError) as ex:
                log({'state':'skipped','relative':row['relative'],'reason':str(ex)})
                result['skipped'].append({'relative':row['relative'],'reason':str(ex)})
    result['journal']=str(journal)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--pictures',type=Path,required=True)
    p.add_argument('--year',type=int,required=True)
    p.add_argument('--mode',choices=['legacy','inbox'],default='inbox')
    p.add_argument('--selection',choices=['matched','unmatched','both'],default='matched')
    p.add_argument('--execute',action='store_true')
    p.add_argument('--confirm-sha256')
    p.add_argument('--catalog',type=Path)
    a=p.parse_args()
    print(json.dumps(apply(a.plan,a.pictures.resolve(),a.year,a.mode,a.selection,a.execute,a.confirm_sha256,a.catalog),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
