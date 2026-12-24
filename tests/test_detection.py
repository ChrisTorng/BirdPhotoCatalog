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
