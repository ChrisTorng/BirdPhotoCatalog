"""Archive metadata and path reconciliation. Never modifies original media."""
import datetime as dt, hashlib, json, os, sqlite3
from pathlib import Path
class ClosingConnection(sqlite3.Connection):
    def __exit__(self,*args):
        try:return super().__exit__(*args)
        finally:self.close()
SCHEMA="""
CREATE TABLE IF NOT EXISTS archive_checklists(
 id TEXT PRIMARY KEY,date TEXT NOT NULL,start TEXT,end TEXT,location TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS archive_matches(
 photo TEXT NOT NULL,day TEXT NOT NULL,fingerprint TEXT NOT NULL,capture TEXT,
 status TEXT NOT NULL,reason TEXT NOT NULL,checklist_ids TEXT NOT NULL,verified TEXT NOT NULL,
 PRIMARY KEY(photo,day,fingerprint));
CREATE TABLE IF NOT EXISTS archive_file_links(
 root INTEGER NOT NULL,path TEXT NOT NULL,photo TEXT NOT NULL,day TEXT NOT NULL,
 fingerprint TEXT NOT NULL,status TEXT NOT NULL,checklist_ids TEXT NOT NULL,
 PRIMARY KEY(root,path));
CREATE INDEX IF NOT EXISTS archive_links_photo ON archive_file_links(photo);
"""
class ArchiveIndex:
    def __init__(self,dbpath,source):
        self.path=Path(dbpath);self.source=Path(source).resolve()
        self.db=sqlite3.connect(self.path,timeout=30)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript(SCHEMA)
        roots=[(r['id'],Path(r['path']).resolve()) for r in self.db.execute('SELECT id,path FROM roots')]
        matching=[r for r in roots if self.source.is_relative_to(r[1])]
        if not matching:self.db.close();raise ValueError('Register the Pictures root before archiving')
        self.root,self.base=max(matching,key=lambda x:len(x[1].parts))
        self.files={r['path']:dict(r) for r in self.db.execute('SELECT * FROM files WHERE root=?',(self.root,))}
        self.reused=0;self.relinked=0;self.new=0
    def __enter__(self):return self
    def __exit__(self,a,b,c):
        if a:self.db.rollback()
        else:self.db.commit()
        self.db.close()
    def rel(self,p):return Path(p).absolute().relative_to(self.base).as_posix()
    def checksum(self,p,st,digest):
        r=self.files.get(self.rel(p))
        if r and r['available'] and (r['size'],r['mtime'])==(st.st_size,st.st_mtime_ns):return r['photo']
        return digest(p)
    def fingerprint(self,day,rows,coverage):
        def t(x):return x.isoformat(' ') if x else None
        relevant=[(r['id'],r['date'].isoformat(),t(r['start']),t(r['end']),r['location']) for r in rows]
        cover=None if coverage is None else sorted(x for x in coverage if x in {day.isoformat(),(day-dt.timedelta(days=1)).isoformat()})
        return hashlib.sha256(json.dumps(['strict-v1',sorted(relevant),cover],ensure_ascii=False).encode()).hexdigest()
    def save_checklists(self,rows):
        self.db.executemany('INSERT INTO archive_checklists VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET date=excluded.date,start=excluded.start,end=excluded.end,location=excluded.location',[(r['id'],r['date'].isoformat(),r['start'].isoformat(' ') if r['start'] else None,r['end'].isoformat(' ') if r['end'] else None,r['location']) for r in rows])
        self.db.commit()
    def cached(self,sha,day,fingerprint,capture,rows):
        r=self.db.execute('SELECT * FROM archive_matches WHERE photo=? AND day=? AND fingerprint=?',(sha,day,fingerprint)).fetchone()
        if r and r['capture']==capture:
            ids=json.loads(r['checklist_ids']);mapping={x['id']:x for x in rows}
            if all(i in mapping for i in ids):
                self.reused+=1
                return r['status'],r['reason'],[mapping[i] for i in ids]
        return None
    def record(self,p,sha,st,captured,source,width,height,day,fingerprint,status,reason,matches):
        """Hash identity is authoritative; existing result/edit rows are not replaced."""
        rel=self.rel(p);known=self.db.execute('SELECT 1 FROM photos WHERE id=?',(sha,)).fetchone()
        before=self.files.get(rel)
        if not known:
            self.db.execute('INSERT INTO photos(id,captured,date_source,width,height) VALUES(?,?,?,?,?)',(sha,captured,source,width,height));self.new+=1
        # Old file aliases stay in the database but paths that actually disappeared are marked unavailable.
        for old in self.db.execute('SELECT path FROM files WHERE root=? AND photo=? AND available=1',(self.root,sha)).fetchall():
            oldp=self.base/old['path']
            if old['path']!=rel and not oldp.exists():
                self.db.execute('UPDATE files SET available=0 WHERE root=? AND path=? AND photo=?',(self.root,old['path'],sha))
                self.relinked+=1
        self.db.execute('INSERT INTO files(root,path,photo,size,mtime,available) VALUES(?,?,?,?,?,1) ON CONFLICT(root,path) DO UPDATE SET photo=excluded.photo,size=excluded.size,mtime=excluded.mtime,available=1',(self.root,rel,sha,st.st_size,st.st_mtime_ns))
        ids=json.dumps([x['id'] for x in matches])
        self.db.execute('INSERT OR REPLACE INTO archive_matches VALUES(?,?,?,?,?,?,?,?)',(sha,day,fingerprint,captured if source=='EXIF' else '',status,reason,ids,dt.datetime.now().isoformat()))
        self.db.execute('INSERT OR REPLACE INTO archive_file_links VALUES(?,?,?,?,?,?,?)',(self.root,rel,sha,day,fingerprint,status,ids))
        result=self.db.execute('SELECT 1 FROM results WHERE photo=?',(sha,)).fetchone()
        edit=self.db.execute('SELECT 1 FROM edits WHERE photo=?',(sha,)).fetchone()
        self.db.commit()
        return ('reviewed' if edit else 'recognized' if result else 'not recognized')
def update_after_move(dbpath,src,dest,sha,st):
    """Update paths only after an actual same-volume rename. A failed index update is recoverable by checksum."""
    with sqlite3.connect(dbpath,timeout=30,factory=ClosingConnection) as c:
        c.row_factory=sqlite3.Row
        roots=[(r['id'],Path(r['path']).resolve()) for r in c.execute('SELECT id,path FROM roots')]
        candidate=[r for r in roots if src.absolute().is_relative_to(r[1]) and dest.absolute().is_relative_to(r[1])]
        if not candidate:raise ValueError('No catalog root contains both paths')
        rid,base=max(candidate,key=lambda r:len(r[1].parts))
        old=src.absolute().relative_to(base).as_posix();new=dest.absolute().relative_to(base).as_posix()
        row=c.execute('SELECT * FROM files WHERE root=? AND path=? AND photo=?',(rid,old,sha)).fetchone()
        if row is None:raise ValueError('Source index record not verified')
        collision=c.execute('SELECT photo FROM files WHERE root=? AND path=? AND available=1',(rid,new)).fetchone()
        if collision and collision['photo']!=sha:raise ValueError('Existing active destination index conflicts')
        c.execute('INSERT INTO files(root,path,photo,size,mtime,available) VALUES(?,?,?,?,?,1) ON CONFLICT(root,path) DO UPDATE SET photo=excluded.photo,size=excluded.size,mtime=excluded.mtime,available=1',(rid,new,sha,st.st_size,st.st_mtime_ns))
        c.execute('UPDATE files SET available=0 WHERE root=? AND path=? AND photo=?',(rid,old,sha))
        link=c.execute('SELECT * FROM archive_file_links WHERE root=? AND path=? AND photo=?',(rid,old,sha)).fetchone()
        if link:
            c.execute('INSERT OR REPLACE INTO archive_file_links VALUES(?,?,?,?,?,?,?)',(rid,new,sha,link['day'],link['fingerprint'],link['status'],link['checklist_ids']))
        else:raise ValueError('Archived checklist link missing')
        # Keep the old path link as history; active availability is determined by files.available.

def verify_before_move(dbpath,src,dest,sha,status,checklist_ids,fingerprint):
    with sqlite3.connect(dbpath,timeout=30,factory=ClosingConnection) as c:
        c.row_factory=sqlite3.Row
        roots=[(r['id'],Path(r['path']).resolve()) for r in c.execute('SELECT id,path FROM roots')]
        pairs=[r for r in roots if src.absolute().is_relative_to(r[1]) and dest.absolute().is_relative_to(r[1])]
        if not pairs:raise ValueError('No shared catalog root')
        rid,base=max(pairs,key=lambda r:len(r[1].parts))
        old=src.absolute().relative_to(base).as_posix();new=dest.absolute().relative_to(base).as_posix()
        if not c.execute('SELECT 1 FROM files WHERE root=? AND path=? AND photo=? AND available=1',(rid,old,sha)).fetchone():raise ValueError('Source absent from verified active index')
        link=c.execute('SELECT * FROM archive_file_links WHERE root=? AND path=? AND photo=?',(rid,old,sha)).fetchone()
        if not fingerprint or not link or link['fingerprint']!=fingerprint or link['status']!=status or json.loads(link['checklist_ids'])!=checklist_ids:raise ValueError('Checklist link missing or has changed; regenerate preview')
        existing=c.execute('SELECT photo FROM files WHERE root=? AND path=? AND available=1',(rid,new)).fetchone()
        if existing and existing['photo']!=sha:raise ValueError('Destination index conflicts')
