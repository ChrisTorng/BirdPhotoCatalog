import io, json, tempfile, unittest, zipfile
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image
from server import make_app
from catalog import digest
OW={'Authorization':'Bearer owner'}
WK={'Authorization':'Bearer worker'}
TAX=b'SPECIES_CODE,SCIENTIFIC_NAME,COMMON_NAME,FAMILY_COM_NAME,CATEGORY,REPORT_AS\ngreegr,Ardea alba,Great Egret,Herons,species,\ncomkin1,Alcedo atthis,Common Kingfisher,Kingfishers,species,\nformag1,Urocissa caerulea,Taiwan Blue Magpie,Crows,species,\n'
EB=b'Submission ID,Common Name,Scientific Name,Count,Location ID,Location,Latitude,Longitude,Date,Time,Duration (Min)\nS1,Great Egret,Ardea alba,3,L1,Park,25,121,2026-07-01,08:00,60\nS2,Common Kingfisher,Alcedo atthis,1,L2,River,25,122,2026-07-01,10:00,60\n'
class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name).resolve();self.p=self.base/'photos'/'20260701';self.p.mkdir(parents=True)
        self.file=self.p/'a.jpg';im=Image.new('RGB',(200,100),'red');ex=im.getexif();ex[36867]='2026:07:01 08:15:00';im.save(self.file,exif=ex)
        self.sha=digest(self.file);self.app=make_app(self.base/'data','owner','worker');self.cat=self.app.state.catalog;self.client=TestClient(self.app)
        self.rid=self.cat.add_root(self.p.parent,'Birds');self.cat.scan(self.rid)
    def tearDown(self):self.client.close();self.tmp.cleanup()
    def test_move_and_duplicate(self):
        new=self.p/'b.jpg';new.write_bytes(self.file.read_bytes());self.file.unlink();self.cat.scan(self.rid)
        self.assertEqual(self.cat.photo_path(self.sha),new);self.assertEqual(len(self.cat.detail(self.sha)['paths']),2)
        self.assertEqual(len(self.client.get('/api/photos',headers=OW).json()['items']),1)
    def test_missing_root_not_deleted(self):
        self.p.parent.rename(self.base/'moved')
        with self.assertRaises(ValueError):self.cat.scan(self.rid)
        self.assertEqual(self.cat.detail(self.sha)['paths'][0]['available'],1)
    def test_ebird(self):
        self.cat.import_taxonomy(TAX);self.cat.import_ebird(EB)
        ctx=self.cat.detail(self.sha)['context'];self.assertEqual(ctx['checklist']['id'],'S1')
        self.assertEqual(ctx['candidates'][0]['code'],'greegr')
        self.assertEqual(len(self.client.get('/api/photos?location=L1',headers=OW).json()['items']),1)
        self.assertEqual(len(self.client.get('/api/photos?location=L2',headers=OW).json()['items']),0)
        self.cat.import_ebird(EB)
        with self.cat.connect() as c:self.assertEqual(c.execute('SELECT count(*) FROM observations').fetchone()[0],2)
    def test_dashboard_snapshot_with_non_species(self):
        from dashboard_import import import_snapshot
        source={'taxa':[['greegr','Ardea alba','Great Egret','species','greegr'],['heron','Ardeidae sp.','Heron sp.','spuh',None]],
                'locations':[['L1','Park',25,121]],
                'checklists':[['S1','2026-07-01','08:00',60,0,[[0,3],[1,1]]]]}
        out=import_snapshot(self.cat,json.dumps(source))
        self.assertEqual(out,{'checklists':1,'observations':2,'taxa':2})
        ctx=self.cat.detail(self.sha)['context']
        self.assertEqual(ctx['checklist']['id'],'S1')
        self.assertEqual([r['code'] for r in ctx['candidates']],['greegr'])
        import_snapshot(self.cat,json.dumps(source))
        with self.cat.connect() as c:self.assertEqual(c.execute('SELECT count(*) FROM observations').fetchone()[0],2)
    def test_legacy_close_checklist_suggestion_is_read_only(self):
        self.cat.import_taxonomy(TAX)
        eb=EB+b'S1,Common Kingfisher,Alcedo atthis,1,L1,Park,25,121,2026-07-01,08:00,60\n'
        self.cat.import_ebird(eb)
        boxes=[{'code':None,'score':.53755,'uncertain':True,'box':[.1,.1,.5,.5],'candidates':[{'code':'greegr','sci':'Ardea alba','score':.53755,'in_checklist':True},{'code':'comkin1','sci':'Alcedo atthis','score':.53019,'in_checklist':True}]}]
        with self.cat.connect() as c:c.execute('INSERT INTO results(photo,model,boxes,created) VALUES(?,?,?,?)',(self.sha,'Detector v6 test',json.dumps(boxes),1))
        d=self.client.get('/api/photo/'+self.sha,headers=OW).json()
        self.assertEqual(d['boxes'][0]['code'],'greegr');self.assertTrue(d['boxes'][0]['uncertain'])
        gallery=self.client.get('/api/photos',headers=OW).json()
        self.assertEqual(gallery['items'][0]['boxes'][0]['code'],'greegr')
        self.assertTrue(gallery['items'][0]['boxes'][0]['uncertain'])
        self.assertEqual([x['code'] for x in gallery['groups']['S1']['seen']],['greegr'])
        self.assertIn('short',d['context']['candidates'][0])
        with self.cat.connect() as c:
            self.assertEqual(json.loads(c.execute('SELECT boxes FROM results WHERE photo=?',(self.sha,)).fetchone()[0]),boxes)
            c.execute('UPDATE results SET blur_suggested=1 WHERE photo=?',(self.sha,))
        self.assertIsNone(self.client.get('/api/photo/'+self.sha,headers=OW).json()['boxes'][0]['code'])

    def test_brightness_metadata_saved_on_confirm(self):
        path_before=self.file.read_bytes()
        self.assertEqual(self.client.get('/api/photo/'+self.sha,headers=OW).json()['brightness'],1.0)
        self.assertEqual(self.client.put('/api/photo/'+self.sha,headers=OW,json={'revision':0,'boxes':[],'brightness':3}).status_code,422)
        d=self.client.put('/api/photo/'+self.sha,headers=OW,json={'revision':0,'boxes':[],'brightness':1.65}).json()
        self.assertEqual(d['brightness'],1.65)
        self.assertEqual(self.file.read_bytes(),path_before)
        self.assertEqual(self.client.get('/api/photos',headers=OW).json()['items'][0]['brightness'],1.65)
        d=self.client.put('/api/photo/'+self.sha,headers=OW,json={'revision':1,'boxes':[]}).json()
        self.assertEqual(d['brightness'],1.65)
        app=make_app(self.base/'data','owner','worker',family_all=True)
        with TestClient(app) as cli:
            self.assertEqual(cli.get('/api/photo/'+self.sha).json()['brightness'],1.65)
            self.assertEqual(cli.get('/api/photos').json()['items'][0]['brightness'],1.65)
            self.assertEqual(cli.get('/api/photos').json()['groups'],{})
            self.assertNotIn('checklist_id',cli.get('/api/photos').json()['items'][0])

    def test_brightness_saves_without_review_or_revision_change(self):
        d=self.client.get('/api/photo/'+self.sha,headers=OW).json();original=self.file.read_bytes()
        path='/api/photo/'+self.sha+'/brightness'
        self.assertEqual(self.client.patch(path,json={'brightness':1.77}).status_code,403)
        self.assertEqual(self.client.patch(path,headers=OW,json={'brightness':2.6}).status_code,422)
        self.assertEqual(self.client.patch(path,headers=OW,json={'brightness':1.77}).json(),{'brightness':1.77})
        after=self.client.get('/api/photo/'+self.sha,headers=OW).json()
        self.assertEqual(after['result_version'],d['result_version']);self.assertFalse(after['reviewed'])
        self.assertEqual(after['brightness'],1.77);self.assertEqual(self.file.read_bytes(),original)
        self.assertEqual(self.client.get('/api/photos',headers=OW).json()['items'][0]['brightness'],1.77)

    def test_manual_boxes_queue_exact_geometry_and_retry(self):
        self.cat.import_taxonomy(TAX);self.cat.import_ebird(EB)
        detail='/api/photo/'+self.sha;route=detail+'/identify-boxes'
        d=self.client.get(detail,headers=OW).json();self.assertIn('S1',d['context']['checklist_species'])
        self.assertEqual(d['context']['checklist_species']['S1'][0]['code'],'greegr')
        boxes=[{'box':[.1,.1,.4,.5],'code':'greegr','name':'Great Egret','manual_choice':True},{'box':[.42,.2,.4,.6],'uncertain':True}]
        body={'revision':d['revision'],'result_version':d['result_version'],'boxes':boxes,'checklist':'S1'}
        self.assertEqual(self.client.post(route,json=body).status_code,403)
        queued=self.client.post(route,headers=OW,json=body).json()
        self.assertEqual(queued['job']['state'],'pending');self.assertTrue(queued['job']['manual']);self.assertFalse(queued['reviewed'])
        self.assertEqual([x['box'] for x in queued['boxes']],[x['box'] for x in boxes]);self.assertEqual(queued['boxes'][0]['code'],'greegr')
        self.assertEqual(self.client.post(route,headers=OW,json=body).status_code,409)
        self.assertIsNone(self.client.post('/api/worker/claim',headers=WK).json()['job'])
        self.assertEqual(self.client.put(detail,headers=OW,json={'revision':queued['revision'],'boxes':boxes}).status_code,409)
        self.client.patch(detail+'/brightness',headers=OW,json={'brightness':1.77})
        claim=self.client.post('/api/worker/claim?manual_boxes=true',headers=WK).json();self.assertEqual(claim['job'],self.sha)
        self.assertEqual(claim['brightness'],1.77);self.assertEqual([x['box'] for x in claim['manual_boxes']],[x['box'] for x in boxes])
        self.assertEqual(self.client.get(detail,headers=OW).json()['job']['state'],'running')
        finish='/api/worker/finish/'+self.sha
        wrong={'lease':claim['lease'],'model':'test','boxes':[{'box':[0,0,.4,.4],'code':'greegr'}]}
        self.assertEqual(self.client.post(finish,headers=WK,json=wrong).json(),{'ok':False})
        d=self.client.get(detail,headers=OW).json();self.assertEqual(d['job']['state'],'failed');self.assertEqual(len(d['boxes']),2)
        queued=self.client.post(route,headers=OW,json={'revision':d['revision'],'result_version':d['result_version'],'boxes':d['boxes'],'checklist':'S1'}).json()
        claim=self.client.post('/api/worker/claim?manual_boxes=true',headers=WK).json();b=claim['manual_boxes'];b[1].update(code='greegr',score=.64,uncertain=False)
        self.assertTrue(self.client.post(finish,headers=WK,json={'lease':claim['lease'],'model':'test','boxes':b}).json()['ok'])
        d=self.client.get(detail,headers=OW).json();self.assertEqual(d['job']['state'],'done');self.assertFalse(d['reviewed']);self.assertEqual([x['box'] for x in d['boxes']],[x['box'] for x in boxes]);self.assertEqual([x['code'] for x in d['boxes']],['greegr','greegr']);self.assertTrue(d['boxes'][0]['manual_choice'])
        self.assertEqual(d['brightness'],1.77)
        saved=self.client.put(detail,headers=OW,json={'revision':d['revision'],'result_version':d['result_version'],'boxes':d['boxes'],'checklist':'S1'}).json();self.assertTrue(saved['reviewed'])

    def test_checklist_group_order_across_pages_and_edits(self):
        self.cat.import_taxonomy(TAX)
        self.cat.import_ebird(EB+b'S1,Common Kingfisher,Alcedo atthis,1,L1,Park,25,121,2026-07-01,08:00,60\nS1,Taiwan Blue Magpie,Urocissa caerulea,1,L1,Park,25,121,2026-07-01,08:00,60\n')
        ids=[self.sha]
        for name,when,color in [('b','08:16:00','blue'),('c','10:15:00','green')]:
            f=self.p/(name+'.jpg');im=Image.new('RGB',(200,100),color);ex=im.getexif();ex[36867]='2026:07:01 '+when;im.save(f,exif=ex);ids.append(digest(f))
        self.cat.scan(self.rid)
        def b(code):return {'box':[.1,.1,.4,.4],'code':code}
        with self.cat.connect() as c:
            for sha,boxes in zip(ids,[[b('comkin1'),b('comkin1')],[b('greegr')],[b('comkin1')]]):
                c.execute('INSERT INTO results(photo,model,boxes,created) VALUES(?,?,?,?)',(sha,'test',json.dumps(boxes),1))
        data=self.client.get('/api/photos?limit=1',headers=OW).json();g=data['groups']['S1']
        self.assertEqual(data['items'][0]['checklist_id'],'S1')
        self.assertEqual([x['code'] for x in g['seen']],['comkin1','greegr']);self.assertEqual([x['code'] for x in g['missing']],['formag1']);self.assertEqual(g['identified'],2)
        page2=self.client.get('/api/photos?limit=1&page=1',headers=OW).json();self.assertEqual(page2['groups']['S1'],g)
        data=self.client.get('/api/photos?limit=1&page=2',headers=OW).json();self.assertEqual(data['items'][0]['checklist_id'],'S2')
        d=self.client.put('/api/photo/'+ids[0],headers=OW,json={'revision':0,'boxes':[b('formag1')]}).json();self.assertTrue(d['reviewed'])
        g=self.client.get('/api/photos?limit=1',headers=OW).json()['groups']['S1']
        self.assertEqual([x['code'] for x in g['seen']],['formag1','greegr']);self.assertEqual([x['code'] for x in g['missing']],['comkin1'])
        self.assertEqual(g['reviewed'],1)

    def test_single_checklist_outside_time(self):
        self.cat.import_ebird(EB.replace(b'08:00,60',b'06:00,60').split(b'S2,')[0]);self.assertIsNone(self.cat.detail(self.sha)['context']['checklist'])
    def test_bilingual_taxonomy(self):
        self.cat.import_taxonomy(TAX)
        zh=TAX.decode().replace('Great Egret','大白鷺').encode()
        self.cat.import_taxonomy(zh)
        self.cat.import_taxonomy(TAX)
        with self.cat.connect() as c:
            r=c.execute("SELECT * FROM taxa WHERE code='greegr'").fetchone()
            self.assertEqual(r['name'],'大白鷺');self.assertEqual(r['english'],'Great Egret')
        self.assertEqual(self.client.get('/api/taxa?q=Egret',headers=OW).json()[0]['name'],'大白鷺')
    def test_csv_zip(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:z.writestr('MyEBirdData.csv',EB)
        r=self.client.post('/api/import/ebird',content=buf.getvalue(),headers=OW)
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()['checklists'],2)
    def test_owner_guest_and_worker(self):
        self.assertEqual(self.client.get('/api/photos').json()['items'],[])
        self.assertEqual(self.client.get('/api/image/'+self.sha).status_code,404)
        self.assertEqual(self.client.get('/api/original/'+self.sha).status_code,403)
        self.assertEqual(self.client.get('/api/original/'+self.sha,headers=WK).status_code,403)
        r=self.client.get('/api/original/'+self.sha,headers=OW)
        self.assertEqual(r.content,self.file.read_bytes());self.assertEqual(r.headers['content-type'],'image/jpeg')
        self.assertEqual(self.client.post('/api/jobs',json={'all_pending':True}).status_code,403)
        self.assertEqual(self.client.get('/api/worker/image/'+self.sha,headers=WK).status_code,409)
        self.assertEqual(self.client.post('/api/jobs',headers=OW,json={'all_pending':True}).json()['queued'],1)
        job=self.client.post('/api/worker/claim',headers=WK).json()
        r=self.client.get('/api/worker/image/'+self.sha,headers={**WK,'X-Job-Lease':job['lease']})
        self.assertEqual(r.content,self.file.read_bytes())
        boxes=[{'box':[0,0,.2,.4],'code':'greegr','name':'Great Egret','sci':'Ardea alba'},{'box':[.4,.4,.2,.3],'code':'comkin1','name':'Common Kingfisher','sci':'Alcedo atthis'},{'box':[.6,.6,.2,.3]}]
        self.assertEqual(self.client.post('/api/worker/finish/'+self.sha,headers=WK,json={'lease':'bad','boxes':boxes}).status_code,409)
        self.assertEqual(self.client.post('/api/worker/finish/'+self.sha,headers=WK,json={'lease':job['lease'],'model':'test','boxes':boxes}).status_code,200)
        for query in ['species=greegr,comkin1&match=all','min_birds=3','unknown=true']:
            self.assertEqual(len(self.client.get('/api/photos?'+query,headers=OW).json()['items']),1)
        self.assertEqual(len(self.client.get('/api/photos?min_birds=4',headers=OW).json()['items']),0)
        e={'revision':0,'shared':True,'boxes':boxes[:1]}
        self.assertEqual(self.client.put('/api/photo/'+self.sha,headers=OW,json=e).status_code,200)
        self.assertEqual(self.client.put('/api/photo/'+self.sha,headers=OW,json=e).status_code,409)
        guest=self.client.get('/api/photo/'+self.sha).json()
        self.assertNotIn('paths',guest);self.assertNotIn('context',guest);self.assertNotIn('candidates',guest['boxes'][0])
        self.assertEqual(self.client.get('/api/image/'+self.sha).status_code,200)
        self.assertEqual(self.client.post('/api/jobs',headers=OW,json={'ids':[self.sha]}).status_code,200)
        job=self.client.post('/api/worker/claim',headers=WK).json()
        self.client.post('/api/worker/finish/'+self.sha,headers=WK,json={'lease':job['lease'],'boxes':boxes})
        self.assertEqual(len(self.cat.detail(self.sha)['boxes']),1) # human wins
    def test_folder_range(self):
        self.cat.import_ebird(EB);self.cat.import_taxonomy(TAX)
        r=self.client.put('/api/folder-context',headers=OW,json={'root':self.rid,'folder':'20260701','species':['comkin1'],'location_id':'L2'})
        self.assertEqual(r.status_code,200,r.text)
        ctx=self.cat.detail(self.sha)['context'];self.assertEqual(ctx['basis'],'folder');self.assertEqual(ctx['candidates'][0]['code'],'comkin1');self.assertIsNone(ctx['checklist'])
    def test_single_review_does_not_relink_entire_library(self):
        self.cat.import_ebird(EB)
        self.cat.import_taxonomy(TAX)
        self.client.put('/api/photo/'+self.sha,headers=OW,json={'revision':0,'boxes':[],'checklist':'S2'})
        def forbidden():raise AssertionError('Full library relink on a single photo review')
        self.cat.relink=forbidden
        calls=[]
        original=self.cat.context
        def counted(c,sha):
            calls.append(sha);return original(c,sha)
        self.cat.context=counted
        result=self.client.put('/api/photo/'+self.sha,headers=OW,json={'revision':1,'boxes':[],'checklist':None})
        self.assertEqual(result.status_code,200,result.text)
        self.assertTrue(result.json()['reviewed'])
        self.assertEqual(result.json()['context']['checklist']['id'],'S1')
        self.assertEqual(set(calls),{self.sha})
        self.assertLessEqual(len(calls),2)
    def test_family_all_read_only_and_sanitized(self):
        app=make_app(self.base/'data','owner','worker',family_all=True)
        with TestClient(app) as cli:
            status=cli.get('/api/status').json()
            self.assertTrue(status['family_all'])
            self.assertEqual(status['roots'],[{'id':self.rid,'label':'Birds'}])
            self.assertEqual(cli.get('/api/folders').status_code,200)
            self.assertEqual(cli.get('/api/photos',params={'root':self.rid,'folder':'20260701'}).json()['items'][0]['id'],self.sha)
            photo=cli.get('/api/photo/'+self.sha).json()
            self.assertNotIn('paths',photo);self.assertNotIn('context',photo);self.assertNotIn('archive_links',photo)
            self.assertEqual(cli.get('/api/image/'+self.sha).status_code,200)
            self.assertEqual(cli.get('/api/original/'+self.sha).status_code,403)
            self.assertEqual(cli.put('/api/photo/'+self.sha,json={'revision':0,'boxes':[]}).status_code,403)
            self.assertEqual(cli.post('/api/photos/confirm',json={'ids':[]}).status_code,403)
            self.assertEqual(cli.get('/api/locations').status_code,403)
        self.assertEqual(self.client.get('/api/photos').json()['items'],[])
    def test_batch_review_with_fresh_completed_result(self):
        self.cat.import_taxonomy(TAX); self.cat.import_ebird(EB)
        body={'ids':[self.sha],'versions':{}}
        self.assertEqual(self.client.post('/api/photos/confirm',json=body).status_code,403)
        self.client.post('/api/jobs',headers=OW,json={'ids':[self.sha]})
        item=self.client.get('/api/photos',headers=OW).json()['items'][0]
        self.assertEqual(item['job_state'],'pending')
        self.assertEqual((item['width'],item['height']),(200,100))
        self.assertFalse(item['reviewable'])
        lease=self.client.post('/api/worker/claim',headers=WK).json()['lease']
        item=self.client.get('/api/photos',headers=OW).json()['items'][0]
        self.assertEqual(item['job_state'],'running')
        self.client.post('/api/worker/finish/'+self.sha,headers=WK,json={'lease':lease,'model':'test','boxes':[{'box':[0,0,.2,.4],'code':'greegr','name':'Great Egret'}]})
        item=self.client.get('/api/photos',headers=OW).json()['items'][0]
        self.assertEqual(item['job_state'],'done');self.assertTrue(item['reviewable'])
        self.assertEqual(self.client.post('/api/photos/confirm',headers=OW,json=body).json()['skipped'][0]['reason'],'result changed')
        body['versions']={self.sha:item['result_version']}
        self.assertEqual(self.client.post('/api/photos/confirm',headers=OW,json=body).json()['confirmed'],[self.sha])
        detail=self.client.get('/api/photo/'+self.sha,headers=OW).json()
        self.assertTrue(detail['reviewed']);self.assertEqual(detail['revision'],1)
        self.assertFalse(detail['shared']);self.assertEqual(detail['boxes'][0]['code'],'greegr')
        self.assertEqual(self.client.post('/api/photos/confirm',headers=OW,json=body).json()['skipped'][0]['reason'],'already reviewed')
    def test_batch_review_rejects_uncertain_and_blur(self):
        for boxes,blur,reason in [([],False,'needs individual review'),
               ([{'box':[0,0,.2,.4],'code':'greegr','uncertain':True}],False,'needs individual review'),
               ([{'box':[0,0,.2,.4],'code':'greegr'}],True,'possible blur')]:
            self.client.post('/api/jobs',headers=OW,json={'ids':[self.sha]})
            lease=self.client.post('/api/worker/claim',headers=WK).json()['lease']
            self.client.post('/api/worker/finish/'+self.sha,headers=WK,json={'lease':lease,'model':'test','boxes':boxes,'blur_suggested':blur})
            item=self.client.get('/api/photos',headers=OW).json()['items'][0]
            self.assertFalse(item['reviewable'])
            result=self.client.post('/api/photos/confirm',headers=OW,json={'ids':[self.sha],'versions':{self.sha:item['result_version']}}).json()
            self.assertEqual(result['skipped'][0]['reason'],reason)
            self.assertEqual(result['confirmed'],[])
    def test_trash_requires_owner_and_confirmation_and_preserves_content(self):
        body={'ids':[self.sha],'confirm':'MOVE SELECTED TO TRASH'}
        self.assertEqual(self.client.post('/api/photos/trash',json=body).status_code,403)
        self.assertEqual(self.client.post('/api/photos/trash',headers=OW,json={**body,'confirm':''}).status_code,400)
        self.assertTrue(self.file.exists())
        self.client.put('/api/photo/'+self.sha,headers=OW,json={'revision':0,'boxes':[],'shared':True})
        self.assertEqual(self.client.post('/api/photos/trash',headers=OW,json=body).json()['moved'],[self.sha])
        self.assertFalse(self.file.exists())
        recovered=list((self.cat.dir/'photo-trash').glob('*/a.jpg'))
        self.assertEqual(len(recovered),1);self.assertEqual(digest(recovered[0]),self.sha)
        self.assertEqual(self.client.get('/api/photos',headers=OW).json()['items'],[])
        self.assertEqual(self.client.get('/api/image/'+self.sha).status_code,404)
        self.assertEqual(self.client.post('/api/jobs',headers=OW,json={'ids':[self.sha]}).json()['queued'],0)
    def test_trash_duplicate_refuses(self):
        (self.p/'b.jpg').write_bytes(self.file.read_bytes());self.cat.scan(self.rid)
        r=self.client.post('/api/photos/trash',headers=OW,json={'ids':[self.sha],'confirm':'MOVE SELECTED TO TRASH'}).json()
        self.assertEqual(r['moved'],[]);self.assertEqual(len(r['skipped']),1)
        self.assertTrue(self.file.exists())
    def test_exif_orientation(self):
        im=Image.new('RGB',(100,200),'blue');ex=im.getexif();ex[274]=6;p=self.p/'oriented.jpg';im.save(p,exif=ex);self.cat.scan(self.rid)
        d=self.cat.detail(digest(p));self.assertEqual((d['width'],d['height']),(200,100))
        with Image.open(self.cat.thumbnail(digest(p),400)) as pic:self.assertEqual(pic.size,(200,100));self.assertEqual(len(pic.getexif()),0)
if __name__=='__main__':unittest.main()
