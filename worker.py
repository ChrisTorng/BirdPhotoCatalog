"""Run on a compatible NVIDIA CUDA GPU PC; connect to a single catalog server."""
import argparse, getpass, hashlib, io, os, threading, time
import httpx
from PIL import Image
from inference import Pipeline,MODEL,download_models
def main():
    p=argparse.ArgumentParser();p.add_argument('--server',default='http://127.0.0.1:8765');p.add_argument('--models',default='models');p.add_argument('--device',choices=['cuda','cpu'],default='cuda');p.add_argument('--once',action='store_true');p.add_argument('--download-models',action='store_true');p.add_argument('--ca',help='Optional trusted HTTPS CA file');p.add_argument('--threshold',type=float,default=.25);a=p.parse_args()
    if a.download_models:download_models(a.models);return
    token=os.environ.get('BIRD_WORKER_TOKEN') or getpass.getpass('GPU 工作程式金鑰: ')
    pipe=Pipeline(a.models,a.device,a.threshold)
    print('辨識已啟動，裝置:',a.device,flush=True)
    with httpx.Client(base_url=a.server.rstrip('/'),headers={'Authorization':'Bearer '+token},timeout=120,verify=a.ca or True,trust_env=False) as c:
        while True:
            try:
                r=c.post('/api/worker/claim',params={'manual_boxes':True});r.raise_for_status();job=r.json()
                if not job['job']:
                    if a.once:return
                    time.sleep(3);continue
                sha,lease=job['job'],job['lease'];done=threading.Event()
                def beat():
                    while not done.wait(60):
                        try:c.post('/api/worker/heartbeat/'+sha,json={'lease':lease}).raise_for_status()
                        except httpx.HTTPError as e:print('heartbeat:',e,flush=True)
                threading.Thread(target=beat,daemon=True).start()
                try:
                    r=c.get('/api/worker/image/'+sha,headers={'X-Job-Lease':lease});r.raise_for_status()
                    if hashlib.sha256(r.content).hexdigest()!=sha:raise ValueError('照片內容已變更，請重新掃描')
                    with Image.open(io.BytesIO(r.content)) as im:
                        boxes=pipe.run_manual(im,job['context'],job['manual_boxes'],job.get('brightness',1.0)) if 'manual_boxes' in job else pipe.run(im,job['context'])
                    result={'lease':lease,'model':MODEL,'boxes':boxes,'blur_suggested':pipe.blur_suggested}
                    print(sha[:8],len(boxes),'birds detected',flush=True)
                except Exception as e:result={'lease':lease,'error':str(e)}
                finally:done.set()
                r=c.post('/api/worker/finish/'+sha,json=result);r.raise_for_status()
                if a.once:return
            except httpx.HTTPError as e:
                print('伺服器連線錯誤:',e,flush=True)
                if a.once:raise
                time.sleep(10)
if __name__=='__main__':main()
