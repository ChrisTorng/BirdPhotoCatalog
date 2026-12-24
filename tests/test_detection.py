import unittest
from PIL import Image, ImageDraw, ImageFilter
from inference import combine_detections, suggest_blur, localized_blur, focus_score

class DetectionTests(unittest.TestCase):
    def test_fragment_and_separate_bird(self):
        whole=([.45,.2,.7,.9],.99)
        head=([.45,.2,.60,.4],.94)
        tail=([.55,.65,.7,.91],.90)
        leaves=([.1,.1,.2,.2],.49)
        second=([.75,.35,.8,.45],.91)
        self.assertEqual(combine_detections([whole],[head,tail,leaves,second]),[whole,second])
    def test_blur(self):
        im=Image.new("L",(256,256),128);d=ImageDraw.Draw(im)
        for x in range(0,256,8):d.rectangle((x,0,x+3,255),fill=220)
        self.assertFalse(suggest_blur([im]))
        self.assertTrue(suggest_blur([im.filter(ImageFilter.GaussianBlur(9))]))
        self.assertFalse(suggest_blur([Image.new("L",(15,15))]))
        self.assertFalse(suggest_blur([]))
    def test_sharp_background_soft_center(self):
        im=Image.new("L",(256,256),128);d=ImageDraw.Draw(im)
        for x in range(0,256,8):d.rectangle((x,0,x+3,255),fill=220)
        d.rectangle((80,80,176,176),fill=75)
        self.assertTrue(suggest_blur([im],im,[([.35,.35,.65,.65],.99)]))
        self.assertFalse(suggest_blur([im],im,[([.0,.0,.25,.25],.99)]))
        self.assertFalse(suggest_blur([],im,[])) # a uniform undetected center alone is not evidence

    def test_local_subject_blur_with_sharp_background(self):
        # An off-center soft subject can occupy a local cluster while sharp
        # background foliage dominates the global/center Laplacian.
        im=Image.new('L',(1024,1024),128);d=ImageDraw.Draw(im)
        for x in range(0,1024,12):d.rectangle((x,0,x+5,1023),fill=220)
        self.assertFalse(localized_blur(im))
        self.assertFalse(suggest_blur([],im,[]))
        patch=Image.new('L',(350,350),90);d=ImageDraw.Draw(patch)
        d.ellipse((20,20,330,330),fill=180);d.rectangle((120,40,250,220),fill=45)
        im.paste(patch.filter(ImageFilter.GaussianBlur(12)),(440,180))
        self.assertGreater(focus_score(im.crop((358,358,666,666))),40)
        self.assertTrue(localized_blur(im))
        self.assertTrue(suggest_blur([],im,[]))
        # Smooth sky is not enough for this local-cluster criterion.
        self.assertFalse(localized_blur(Image.new('L',(1024,1024),128)))
        self.assertFalse(suggest_blur([],Image.new('L',(1024,1024),128),[]))

    def test_checklist_priority_and_outside_review(self):
        from inference import Classifier
        import numpy as np
        from types import SimpleNamespace
        classifier=Classifier.__new__(Classifier)
        classifier.labels=[('Listed','A a','aa'),('Outside','B b','bb'),('Other','C c','cc')]
        classifier.by_code={'aa':0,'bb':1,'cc':2}
        classifier.by_sci={'A a':0,'B b':1,'C c':2}
        classifier.matrix=np.array([[.60],[.63],[.25]],dtype=np.float32)
        classifier.session=SimpleNamespace(run=lambda *a:[np.ones((1,1),dtype=np.float32)])
        image=Image.new('RGB',(224,224))
        context={'candidates':[{'code':'aa','sci':'A a'}]}
        result=classifier.classify([image],context)[0]
        self.assertEqual(result['code'],'aa')
        self.assertIsNone(result['outside'])
        self.assertEqual([r['code'] for r in result['candidates']],['bb','aa','cc'])
        self.assertEqual([r['global_rank'] for r in result['candidates']],[1,2,3])
        self.assertTrue(result['candidates'][1]['in_checklist'])
        classifier.matrix[1,0]=.85
        result=classifier.classify([image],context)[0]
        self.assertEqual(result['code'],'aa')
        self.assertTrue(result['uncertain'])
        self.assertEqual(result['outside']['code'],'bb')

    def test_close_checklist_preselects_but_stays_uncertain(self):
        from inference import Classifier
        import numpy as np
        from types import SimpleNamespace
        c=Classifier.__new__(Classifier)
        c.labels=[('Listed','A a','aa'),('Listed second','B b','bb'),('Outside','C c','cc')]
        c.by_code={'aa':0,'bb':1,'cc':2};c.by_sci={'A a':0,'B b':1,'C c':2}
        c.matrix=np.array([[.53755],[.53019],[.55626]],dtype=np.float32)
        c.session=SimpleNamespace(run=lambda *a:[np.ones((1,1),dtype=np.float32)])
        im=Image.new('RGB',(224,224));context={'candidates':[{'code':'aa'},{'code':'bb'}]}
        r=c.classify([im],context)[0]
        self.assertEqual(r['code'],'aa');self.assertTrue(r['uncertain'])
        self.assertEqual([a['code'] for a in r['candidates']],['cc','aa','bb'])
        c.matrix[:]=.1
        self.assertIsNone(c.classify([im],context)[0]['code'])

    def test_blurred_raw_candidates_preserved(self):
        from inference import Pipeline
        from types import SimpleNamespace
        pipe=Pipeline.__new__(Pipeline)
        pipe.detector=SimpleNamespace(detect=lambda im:[([.3,.3,.7,.7],.99)])
        pipe.classifier=SimpleNamespace(classify=lambda crops,context:[{
            'code':None,'name':None,'sci':None,'candidates':[{'code':'listed'},{'code':'other'}],
            'outside':{'code':'other','gap':.2}}])
        image=Image.new('L',(512,512),100)
        result=pipe.run(image,{'candidates':[{'code':'listed'}]})[0]
        self.assertTrue(pipe.blur_suggested)
        self.assertIsNone(result['code'])
        self.assertIsNone(result['outside'])
        self.assertTrue(result['uncertain'])
        self.assertEqual([c['code'] for c in result['candidates']],['listed','other'])
