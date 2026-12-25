"""Local reference contact sheets plus visual change candidates, with original presentation times."""
import argparse
import csv
from pathlib import Path
import av
import numpy as np
from PIL import Image, ImageDraw

def extract(file,out,step):
    out.mkdir(parents=True,exist_ok=False)
    page=Image.new('RGB',(6*240,5*170),'#141416')
    sample=0
    prev=None
    changes=[]
    with av.open(str(file)) as src:
        stream=src.streams.video[0]
        stream.codec_context.thread_count=2
        for i,frame in enumerate(src.decode(stream)):
            if i==0:first=frame.time
            t=float(frame.time-first)
            sm=frame.reformat(width=128,height=72,format='rgb24').to_ndarray().astype('f')
            if prev is not None:changes.append((i,t,float(np.abs(sm-prev).mean())))
            prev=sm
            if t+1e-5<sample*step:continue
            x,y=(sample%6)*240,((sample//6)%5)*170
            if sample%30==0:page.paste('#141416',(0,0,*page.size))
            scale=min(236/frame.width,138/frame.height)
            thumb=frame.reformat(width=round(frame.width*scale),height=round(frame.height*scale),format='rgb24').to_image()
            page.paste(thumb,(x+(240-thumb.width)//2,y+(138-thumb.height)//2))
            ImageDraw.Draw(page).text((x+6,y+142),f'{t:07.3f} s      f {i}',fill='#f0e9de',font_size=16)
            sample+=1
            if sample%30==0:page.save(out/f'{sample//30:03d}.jpg',quality=93)
    if not sample:raise ValueError('no decoded frames')
    if sample%30:page.save(out/f'{sample//30+1:03d}.jpg',quality=93)
    with (out/'changes.csv').open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['帧','秒','缩图平均帧差','疑似剪点或闪光'])
        vals=np.array([v for _,_,v in changes])
        if not len(vals):return
        threshold=max(15,float(np.median(vals)+4*np.median(np.abs(vals-np.median(vals)))))
        for i,t,v in changes:
            hit=v>threshold and v>=max(vals[max(0,i-3):i+2])
            writer.writerow([i,round(t,5),round(v,3),int(hit)])
    print(f'{len(changes)+1} frames / {sample} samples')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('file',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--step',type=float,default=.5)
    a=ap.parse_args()
    if a.step<=0:ap.error('positive step required')
    extract(a.file,a.out,a.step)
