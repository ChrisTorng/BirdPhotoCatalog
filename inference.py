"""Optional GPU worker inference; no photos are uploaded to a model provider."""
import argparse, io, json, math, os, time
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance
import numpy as np
MODEL_REPO='johnlian/WingCLIP-0.3'
MODEL_REV='7bbeae7f1529d33a58f51257e43c511f2dc56afc'
FILES=['labels.json','text_classifier_fp32.npy','bird_probe.json','onnx/wingclip_visual_fp32.onnx']
MODEL='Detector v8 manual box classification + WingCLIP-0.3@'+MODEL_REV[:8]+' + torchvision Faster R-CNN ResNet50 FPN v2 COCO'
def download_models(directory):
    # Model files are directly downloaded from the pinned public revision, never committed.
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id=MODEL_REPO,revision=MODEL_REV,allow_patterns=FILES,local_dir=directory)
def preprocess(im):
    im=im.convert('RGB');w,h=im.size;ratio=248/min(w,h)
    im=im.resize((max(248,round(w*ratio)),max(248,round(h*ratio))),Image.Resampling.BICUBIC)
    x=(im.width-224)//2;y=(im.height-224)//2
    a=np.asarray(im.crop((x,y,x+224,y+224)),dtype=np.float32)/255
    a=(a-np.array([.48145466,.4578275,.40821073],np.float32))/np.array([.26862954,.26130258,.27577711],np.float32)
    return a.transpose(2,0,1)
class Classifier:
    def __init__(self,directory,device):
        import onnxruntime as ort
        if device=='cuda':
            if hasattr(ort,'preload_dlls'):ort.preload_dlls()
            if 'CUDAExecutionProvider' not in ort.get_available_providers():raise RuntimeError('ONNX Runtime CUDA provider unavailable; install GPU dependencies')
        providers=['CUDAExecutionProvider','CPUExecutionProvider'] if device=='cuda' else ['CPUExecutionProvider']
        p=Path(directory)
        self.session=ort.InferenceSession(str(p/FILES[3]),providers=providers)
        if device=='cuda' and self.session.get_providers()[0]!='CUDAExecutionProvider':raise RuntimeError('CUDA initialization failed; no silent CPU fallback')
        self.labels=json.loads((p/FILES[0]).read_text(encoding='utf-8'))
        self.matrix=np.load(p/FILES[1],allow_pickle=False)
        if self.matrix.shape!=(len(self.labels),768):raise ValueError('模型分類矩陣不一致')
        self.probe=json.loads((p/FILES[2]).read_text())
        self.by_code={r[2]:i for i,r in enumerate(self.labels)}
        self.by_sci={r[1]:i for i,r in enumerate(self.labels)}
    def classify(self,images,context):
        if not images:return []
        features=[]
        for start in range(0,len(images),16):
            batch=np.stack([preprocess(x) for x in images[start:start+16]]).astype(np.float32)
            emb=self.session.run(None,{'image':batch})[0];features.extend(emb)
        sims=np.asarray(features)@self.matrix.T
        target=set()
        for row in context.get('candidates',[]):
            a=self.by_code.get(row.get('code'));b=self.by_sci.get(row.get('sci'))
            # Scientific-name mismatch is not silently treated as same species.
            if a is not None and row.get('sci') and self.labels[a][1]!=row['sci']:
                if b is not None:target.add(b)
            elif a is not None:target.add(a)
            elif b is not None:target.add(b)
        def row(i,score,rank=None):
            common,sci,code=self.labels[i]
            return {'code':code,'sci':sci,'name':common,'score':float(score),
                    'in_checklist':i in target and context.get('basis')!='folder','global_rank':rank}
        out=[]
        for s in sims:
            ranked=np.argsort(s)[-10:][::-1].tolist()
            ranks={i:n+1 for n,i in enumerate(ranked)}
            global_best=ranked[0];preferred=sorted(target,key=lambda i:s[i],reverse=True)
            best=preferred[0] if preferred else global_best
            # The global top ten are preserved verbatim, alongside up to ten
            # checklist candidates, ordered by unmodified visual similarity.
            alternatives=sorted(set(ranked+preferred[:10]),key=lambda i:(-float(s[i]),i))
            outside=row(global_best,s[global_best],1) if target and global_best not in target else None
            if outside:
                outside['gap']=float(s[global_best]-s[best])
                if not (outside['gap']>=.08 and float(s[global_best])>=.50):outside=None
            runner=preferred[1] if len(preferred)>1 else next((i for i in ranked if i!=best),best)
            uncertain=float(s[best])<.20 or (len(preferred)!=1 and float(s[best]-s[runner])<.008)
            unsupported=bool(context.get('candidates') and not target)
            item=row(best,s[best],ranks.get(best))
            item.update(candidates=[row(i,s[i],ranks.get(i)) for i in alternatives],
                        outside=outside,uncertain=bool(uncertain or outside or unsupported))
            # Keep the best supported checklist species selected even if two
            # listed species are close; uncertainty still requires individual
            # review. Very weak evidence, no supported candidate, or a global
            # ambiguity without a preferred list stays unknown.
            if float(s[best])<.20 or unsupported or (uncertain and not preferred):
                item.update(code=None,name=None,sci=None)
            out.append(item)
        return out

def iou(a,b):
    x=max(a[0],b[0]);y=max(a[1],b[1]);r=min(a[2],b[2]);d=min(a[3],b[3])
    inter=max(0,r-x)*max(0,d-y)
    return inter/max(1e-8,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)
def coverage(inner, outer):
    x=max(inner[0],outer[0]); y=max(inner[1],outer[1])
    r=min(inner[2],outer[2]); d=min(inner[3],outer[3])
    return max(0,r-x)*max(0,d-y)/max(1e-8,(inner[2]-inner[0])*(inner[3]-inner[1]))

def dedup(boxes):
    # Whole-image detections are authoritative over clipped tile fragments.
    # Keep distinct adjacent birds; reject near-contained part boxes.
    result=[]
    for b,s in sorted(boxes,key=lambda x:-x[1]):
        if not any(iou(b,a)>.45 or coverage(b,a)>.78 or coverage(a,b)>.78 for a,_ in result):
            result.append((b,s))
    return result

def combine_detections(full, tiles, threshold=.25):
    anchors=dedup([(b,s) for b,s in full if s>=max(.55,threshold)])
    tiles=[(b,s) for b,s in tiles if s>=max(.75,threshold)
           and not any(iou(b,a)>.20 or coverage(b,a)>.55 or coverage(a,b)>.65 for a,_ in anchors)]
    return anchors+dedup(tiles)

def focus_score(im):
    # Normalize crop size; a low Laplacian response is a suggestion, not proof.
    im=im.convert('L')
    if min(im.size)<64:return None
    im.thumbnail((256,256),Image.Resampling.LANCZOS)
    a=np.asarray(im,dtype=np.float32)
    lap=4*a[1:-1,1:-1]-a[:-2,1:-1]-a[2:,1:-1]-a[1:-1,:-2]-a[1:-1,2:]
    return float(np.var(lap))

def focus_patch(im):
    # Fixed-scale local edge energy and contrast. A featureless area alone
    # (e.g. smooth sky) is not enough to support the local-blur fallback.
    im=im.convert('L')
    if min(im.size)<64:return None
    im.thumbnail((256,256),Image.Resampling.LANCZOS)
    a=np.asarray(im,dtype=np.float32)
    lap=4*a[1:-1,1:-1]-a[:-2,1:-1]-a[2:,1:-1]-a[1:-1,:-2]-a[1:-1,2:]
    grad=float(np.mean(np.diff(a,axis=0)**2)+np.mean(np.diff(a,axis=1)**2))
    return float(np.var(lap)),float(np.std(a)),grad

def localized_blur(image):
    # Search a contiguous central area rather than averaging sharp foliage
    # and a soft subject. Require multiple overlapping patches with real
    # contrast/edge energy; a lone low-texture patch is insufficient.
    w,h=image.size
    xs=(.31,.38,.45,.52,.59,.66,.73)
    ys=(.3,.4,.5,.6,.7)
    grid=[[focus_patch(image.crop((int(w*(x-.07)),int(h*(y-.07)),
                                  int(w*(x+.07)),int(h*(y+.07))))) for x in xs] for y in ys]
    for y in range(len(ys)-1):
        for x in range(len(xs)-1):
            cells=[grid[j][i] for j in (y,y+1) for i in (x,x+1)]
            if any(v is None for v in cells):continue
            if max(v[0] for v in cells)>45:continue
            if sum(lap<28 and contrast>=12 and grad>=3 for lap,contrast,grad in cells)>=3:
                return True
    return False

def suggest_blur(crops,image=None,found=None):
    scores=[focus_score(im) for im in crops]
    if scores and all(s is not None and s<12 for s in scores):return True
    # The padded bird crop can include sharply focused branches behind
    # an out-of-focus bird. For a single centered subject also measure
    # the center independently. This is only a review suggestion.
    if image is None or found is None or len(found)>1:return False
    if found:
        (x,y,r,d),_=found[0]
        if not (x<=.5<=r and y<=.5<=d):return False
    w,h=image.size
    center=image.crop((int(w*.35),int(h*.35),int(w*.65),int(h*.65)))
    if found:
        center_score=focus_score(center)
        if center_score is not None and center_score<40:return True
    else:
        center_metrics=focus_patch(center)
        if center_metrics and center_metrics[0]<40 and center_metrics[1]>=12 and center_metrics[2]>=1:return True
    # For missed detections, inspect a finer central grid instead of counting
    # sharp branches and foliage around the blurred subject as in-focus.
    if not found:
        patches=[image.crop((int(w*x),int(h*y),int(w*(x+.14)),int(h*(y+.14))))
                 for x in (.36,.43,.50) for y in (.36,.43,.50)]
        local=[v for patch in patches if (v:=focus_patch(patch)) is not None]
        if len(local)>=5 and sum(lap<28 and contrast>=12 and grad>=1 for lap,contrast,grad in local)>=5:return True
        if localized_blur(image):return True
    return False
class Detector:
    def __init__(self,device,threshold=.25):
        import torch
        from torchvision.models.detection import fasterrcnn_resnet50_fpn_v2,FasterRCNN_ResNet50_FPN_V2_Weights
        if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('PyTorch CUDA unavailable')
        self.torch=torch;self.device=device;self.threshold=threshold
        weights=FasterRCNN_ResNet50_FPN_V2_Weights.DEFAULT
        self.bird=weights.meta['categories'].index('bird')
        self.net=fasterrcnn_resnet50_fpn_v2(weights=weights,box_score_thresh=threshold,box_detections_per_img=300).eval().to(device)
    def detect(self,im):
        origw,origh=im.size
        if max(im.size)>4096:
            im=im.copy();im.thumbnail((4096,4096))
        w,h=im.size
        def starts(n):
            if n<=1152:return [0]
            return sorted(set([*range(0,max(1,n-1152),896),n-1152]))
        regions=[(0,0,w,h)]
        if max(w,h)>1500:regions.extend((x,y,min(x+1152,w),min(y+1152,h)) for y in starts(h) for x in starts(w))
        full=[];tiles=[]
        for x,y,r,d in regions:
            tile=im.crop((x,y,r,d));a=np.array(tile,dtype=np.float32)/255
            tensor=self.torch.from_numpy(a.transpose(2,0,1)).to(self.device)
            with self.torch.inference_mode():pred=self.net([tensor])[0]
            for box,label,score in zip(pred['boxes'].cpu().tolist(),pred['labels'].cpu().tolist(),pred['scores'].cpu().tolist()):
                if label!=self.bird or score<self.threshold:continue
                b=[max(0,min(1,(box[0]+x)/w)),max(0,min(1,(box[1]+y)/h)),max(0,min(1,(box[2]+x)/w)),max(0,min(1,(box[3]+y)/h))]
                if b[2]<=b[0] or b[3]<=b[1]:continue
                if (x,y,r,d)==(0,0,w,h):full.append((b,score))
                else:
                    # A tile-edge box is likely only a cropped part. Overlapping
                    # neighboring tiles can still detect complete small birds.
                    if (x>0 and box[0]<8) or (y>0 and box[1]<8) or (r<w and box[2]>tile.width-8) or (d<h and box[3]>tile.height-8):continue
                    tiles.append((b,score))
        return combine_detections(full,tiles,self.threshold)[:1000]
class Pipeline:
    def __init__(self,directory,device,threshold=.25):
        self.detector=Detector(device,threshold);self.classifier=Classifier(directory,device)
    def run(self,im,context):
        im=ImageOps.exif_transpose(im).convert('RGB');w,h=im.size
        found=self.detector.detect(im);crops=[]
        for (x,y,r,d),score in found:
            pad=.1*max(r-x,d-y)
            crops.append(im.crop((int(max(0,x-pad)*w),int(max(0,y-pad)*h),min(w,math.ceil((r+pad)*w)),min(h,math.ceil((d+pad)*h)))))
        self.blur_suggested=suggest_blur(crops,im,found)
        predictions=self.classifier.classify(crops,context)
        output=[]
        for ((x,y,r,d),s),p in zip(found,predictions):
            # Preserve raw rankings even for blurred images, but avoid suggesting
            # a definite species when the underlying evidence is poor.
            if self.blur_suggested or min((r-x)*w,(d-y)*h)<32:
                p.update(code=None,name=None,sci=None,uncertain=True,outside=None)
            output.append(dict(p,box=[x,y,r-x,d-y],detection=float(s)))
        return output

    def run_manual(self,im,context,boxes,brightness=1.0):
        # User rectangles are authoritative: do not detect, merge, deduplicate,
        # expand or reorder them. Recognize only unlabelled boxes.
        im=ImageOps.exif_transpose(im).convert('RGB');w,h=im.size
        if brightness!=1.0:im=ImageEnhance.Brightness(im).enhance(float(brightness))
        pending=[i for i,b in enumerate(boxes) if not b.get('code')];crops=[];dimensions=[]
        for i in pending:
            x,y,bw,bh=boxes[i]['box'];left,top=max(0,int(x*w)),max(0,int(y*h));right,bottom=min(w,math.ceil((x+bw)*w)),min(h,math.ceil((y+bh)*h))
            crop=im.crop((left,top,right,bottom));crops.append(crop);dimensions.append(min(crop.size))
        self.blur_suggested=bool(crops and suggest_blur(crops))
        output=[dict(b) for b in boxes]
        for i,p,dim in zip(pending,self.classifier.classify(crops,context),dimensions):
            if dim<32 or self.blur_suggested:p.update(code=None,name=None,sci=None,uncertain=True,outside=None)
            output[i]={**p,'box':list(boxes[i]['box']),'detection':boxes[i].get('detection')}
        return output
