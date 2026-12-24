import unittest
from PIL import Image, ImageDraw, ImageFilter
from inference import combine_detections, suggest_blur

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
        self.assertTrue(suggest_blur([],im,[]))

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
        self.assertEqual([r['code'] for r in result['candidates']],['aa'])
        classifier.matrix[1,0]=.85
        result=classifier.classify([image],context)[0]
        self.assertIsNone(result['code'])
        self.assertEqual(result['outside']['code'],'bb')
