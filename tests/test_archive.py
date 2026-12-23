import datetime as dt,json,os,sqlite3,tempfile,unittest
from pathlib import Path
from PIL import Image
from catalog import Catalog
from archive_preview import build,report,classify
from archive_apply import apply,manifest_hash
from server import make_app
from fastapi.testclient import TestClient

def check(id,start,end):
    return dict(id=id,date=dt.date(2026,7,1),start=dt.datetime.fromisoformat('2026-07-01 '+start) if start else None,end=dt.datetime.fromisoformat('2026-07-01 '+end) if end else None,location='Test')
def make(p,when,color='blue'):
    p.parent.mkdir(parents=True,exist_ok=True)
    im=Image.new('RGB',(16,16),color);e=im.getexif()
    if when:e[36867]=when
    im.save(p,exif=e)
class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name).resolve();self.pictures=self.base/'Pictures';self.pictures.mkdir()
        self.inbox=self.pictures/'ToArchive';self.inbox.mkdir()
        self.dest=self.pictures/'2026 eBird';self.manual=self.pictures/'ManualReview'/'2026'
        self.db=self.base/'data';self.cat=Catalog(self.db);self.cat.add_root(self.pictures,'Test')
        self.a=self.inbox/'2026-07-01'/'a.jpg';self.b=self.inbox/'2026-07-01'/'b.jpg';self.unknown=self.inbox/'2026-07-01'/'unknown.jpg'
        make(self.a,'2026:07:01 08:15:00');make(self.b,'2026:07:01 12:00:00','red');make(self.unknown,None,'green')
        self.checks=[check('A','08:00','09:00')]
    def tearDown(self):self.tmp.cleanup()
    def preview(self,n='preview',checks=None):
        rows,dates=build(self.inbox,self.dest,2026,checks or self.checks,None,self.cat.db,self.manual)
        out=self.base/n;result=report(rows,dates,out,self.inbox,self.dest);return rows,out/'archive-plan.json',result
    def test_single_interval(self):
        self.assertEqual(classify(dt.datetime(2026,7,1,8,30),dt.date(2026,7,1),self.checks,None)[0],'matched')
        self.assertEqual(classify(dt.datetime(2026,7,1,12),dt.date(2026,7,1),self.checks,None)[0],'unmatched')
    def test_overlap_and_missing_duration(self):
        now=dt.datetime(2026,7,1,8,30);day=now.date()
        self.assertEqual(classify(now,day,[*self.checks,check('B','08:20','08:40')],None)[0],'review')
        self.assertEqual(classify(now,day,[*self.checks,check('B','08:10',None)],None)[0],'review')
        self.assertEqual(classify(now,day,[],set())[0],'review')
    def test_scope_preview_cache_and_conflict(self):
        make(self.inbox/'2026-07-01 with description'/'ignored.jpg','2026:07:01 08:05:00')
        make(self.inbox/'2025-07-01'/'ignored.jpg','2025:07:01 08:05:00')
        rows,plan,r=self.preview()
        self.assertEqual(r['status'],{'matched':1,'unmatched':1,'review':1})
        self.assertFalse(self.dest.exists());self.assertFalse(self.manual.exists());self.assertTrue(self.a.exists())
        self.assertEqual(self.preview('second')[2]['pairing_reused'],3)
        self.dest.joinpath('Bird','2026-07-01').mkdir(parents=True)
        self.dest.joinpath('Bird','2026-07-01','a.jpg').write_bytes(b'existing')
        rows,_,_=self.preview('collision')
        self.assertEqual(next(x for x in rows if x['relative'].endswith('a.jpg'))['status'],'review')
        self.assertEqual(self.dest.joinpath('Bird','2026-07-01','a.jpg').read_bytes(),b'existing')
    def test_path_reconciliation_preserves_model(self):
        old=self.pictures/'2026-07-01'/'old.jpg';make(old,'2026:07:01 08:45:00','black');self.cat.scan(1)
        with self.cat.connect() as c:
            sha=c.execute("SELECT photo FROM files WHERE path='2026-07-01/old.jpg'").fetchone()[0]
            c.execute("INSERT INTO results(photo,model,boxes,global_candidates,created,error) VALUES(?,?,?,?,?,NULL)",(sha,'test','[]','[]',1.0))
        new=self.inbox/'2026-07-01'/'old.jpg';old.rename(new)
        rows,_,_=self.preview()
        row=next(x for x in rows if x['relative'].endswith('old.jpg'))
        self.assertEqual(row['recognition'],'recognized')
        with self.cat.connect() as c:
            self.assertEqual(c.execute("SELECT photo FROM files WHERE path='ToArchive/2026-07-01/old.jpg'").fetchone()[0],sha)
            self.assertEqual(c.execute("SELECT available FROM files WHERE path='2026-07-01/old.jpg'").fetchone()[0],0)
            self.assertEqual(json.loads(c.execute("SELECT checklist_ids FROM archive_file_links WHERE path='ToArchive/2026-07-01/old.jpg'").fetchone()[0]),['A'])
    def test_apply_only_synthetic(self):
        rows,plan,r=self.preview();self.assertEqual(apply(plan,self.pictures,2026,catalog=self.cat.db)['ready'],1);self.assertTrue(self.a.exists())
        if os.name=='nt':
            with self.assertRaises(ValueError):apply(plan,self.pictures,2026,execute=True,confirm_sha256='wrong',catalog=self.cat.db)
            res=apply(plan,self.pictures,2026,selection='both',execute=True,confirm_sha256=manifest_hash(plan),catalog=self.cat.db)
            self.assertEqual(res['moved'],2,res);self.assertFalse(res.get('index_pending'))
            self.assertTrue(self.dest.joinpath('Bird','2026-07-01','a.jpg').is_file())
            self.assertTrue(self.manual.joinpath('2026-07-01','b.jpg').is_file())
            self.assertTrue(self.unknown.is_file());self.assertTrue(self.a.parent.is_dir())
            with self.cat.connect() as c:
                self.assertEqual(json.loads(c.execute("SELECT checklist_ids FROM archive_file_links WHERE path='2026 eBird/Bird/2026-07-01/a.jpg'").fetchone()[0]),['A'])
                self.assertEqual(c.execute("SELECT available FROM files WHERE path='ToArchive/2026-07-01/a.jpg'").fetchone()[0],0)
    def test_modified_after_preview_and_destination_conflict(self):
        _,plan,_=self.preview()
        self.a.write_bytes(b'changed')
        self.assertEqual(apply(plan,self.pictures,2026,catalog=self.cat.db)['ready'],0)
        self.assertTrue(self.a.exists())
    def test_archive_admin_routes(self):
        app=make_app(self.db,'owner','worker')
        c=TestClient(app)
        self.assertEqual(c.get('/api/archive/info').status_code,403)
        self.assertEqual(c.get('/api/archive/info',headers={'Authorization':'Bearer owner'}).status_code,200)
        self.assertEqual(c.get('/archive/').status_code,200)
        self.assertEqual(c.get('/assets/archive.js').status_code,200)
        self.assertEqual(c.post('/api/archive/apply',headers={'Authorization':'Bearer owner'},json={'root':1,'year':2026,'mode':'inbox','preview':'not-found','sha256':'none','confirmation':'No'}).status_code,400)
if __name__=='__main__':unittest.main()
