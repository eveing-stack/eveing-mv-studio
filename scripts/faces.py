"""Local visual consistency triage. Never fit cast labels to similarity scores."""
import argparse
import csv
import json
import subprocess
from contextlib import contextmanager
from pathlib import Path

import av
import cv2 as cv
from imageio_ffmpeg import get_ffmpeg_exe
import numpy as np
from PIL import Image,ImageDraw,ImageFont

from timeline import read,tc,participants,require,local

MODELS=Path(__file__).resolve().parents[1]/'assets'/'face'
cv.setNumThreads(2)

def square(im,b,size):
    x,y,w,h=b[:4]
    s=min(round(h*1.55),*im.shape[:2])
    left=int(np.clip(x+(w-s)/2,0,im.shape[1]-s))
    top=int(np.clip(y+(h-s)/2,0,im.shape[0]-s))
    return cv.resize(im[top:top+s,left:left+s],(size,size),interpolation=cv.INTER_AREA if s>=size else cv.INTER_CUBIC)

def arrange(faces,rows):
    todo=sorted(faces,key=lambda f:f[1]+f[3]/2)
    result=[]
    for row in rows:
        n=len(row)
        result.extend(sorted(todo[:n],key=lambda f:f[0]+f[2]/2))
        todo=todo[n:]
    return result

class Review:
    def __init__(self,base,cast):
        self.det=cv.FaceDetectorYN.create(str(MODELS/'face_detection_yunet_2023mar.onnx'),'',(640,640),.66,.3,3200)
        self.rec=cv.FaceRecognizerSF.create(str(MODELS/'face_recognition_sface_2021dec.onnx'),'')
        self.ids=list(cast)
        self.images={}
        embeddings=[]
        for key,r in cast.items():
            im=cv.imdecode(np.fromfile(local(base,r['photo']),np.uint8),cv.IMREAD_COLOR)
            require(im is not None,key+' unreadable photo')
            found=self.find(im,1056)
            require(len(found)==1,f'{key} has {len(found)} reference faces. Select a clear single-person working copy.')
            self.images[key]=square(im,found[0],448)
            embeddings.append(self.embed(im,found[0]))
        self.refs=np.array(embeddings)

    def find(self,im,width):
        h,w=im.shape[:2]
        scale=width/w
        size=(width,round(scale*h))
        small=cv.resize(im,size,interpolation=cv.INTER_AREA if scale<1 else cv.INTER_LINEAR)
        self.det.setInputSize(size)
        boxes=self.det.detect(small)[1]
        if boxes is None:return []
        boxes[:,:14]/=scale
        return list(boxes)

    def embed(self,im,face):
        x=self.rec.alignCrop(im,face)
        v=(self.rec.feature(x).copy()+self.rec.feature(cv.flip(x,1)))[0]
        return v/max(1e-8,np.linalg.norm(v))

    def match(self,im,rows,widths):
        count=sum(map(len,rows))
        for width in widths:
            faces=self.find(im,width)
            if len(faces)==count:
                boxes=arrange(faces,rows)
                return width,count,boxes,np.array([self.embed(im,f)@self.refs.T for f in boxes])
        return width,len(faces),[],None

def label(im,pos,text,size=.75,color=(233,232,234)):
    cv.putText(im,text,pos,cv.FONT_HERSHEY_DUPLEX,size,color,1,cv.LINE_AA)

def overview(out,review,plan,picks):
    fontpath=Path('C:/Windows/Fonts/msyhbd.ttc')
    font=ImageFont.truetype(str(fontpath),23) if fontpath.exists() else ImageFont.load_default(size=22)
    small=ImageFont.load_default(size=18)
    for start in range(0,len(review.ids),9):
        ids=review.ids[start:start+9]
        cols=min(3,len(ids))
        board=Image.new('RGB',(cols*640,64+((len(ids)+cols-1)//cols)*324),'#f9f7f4')
        draw=ImageDraw.Draw(board)
        draw.text((24,17),'SOURCE    /    SOLO    /    GROUP        +        MM : SS : FF',fill='#a52338',font=small)
        for i,who in enumerate(ids):
            x,y=(i%cols)*640+24,(i//cols)*324+64
            name=who+'    '+plan['cast'][who]['name'] if fontpath.exists() else who
            draw.line((x,y,x+590,y),fill='#aaa6a1')
            draw.text((x,y+10),name,fill='#171719',font=font)
            for j,kind in enumerate(['SOURCE','SOLO','GROUP']):
                left=x+j*200
                key=(who,kind)
                if j and key not in picks:
                    draw.text((left,y+139),'NO CROP',font=small,fill='#777777')
                    continue
                _,stamp,pix=picks[key] if j else (None,'ORIGINAL',review.images[who])
                thumb=cv.resize(pix,(190,190),interpolation=cv.INTER_AREA)
                board.paste(Image.fromarray(cv.cvtColor(thumb,cv.COLOR_BGR2RGB)),(left,y+55))
                draw.text((left,y+258),stamp,fill='#a52338' if not j else '#333333',font=small)
        board.save(out/f'overview_{start//9+1:02d}.jpg',quality=95,subsampling=0)

def page(im,n,c,t,review,boxes):
    panel=np.full((1080,1920,3),18,'u1')
    h,w=im.shape[:2]
    scale=min(906/w,864/h)
    view=cv.resize(im,(round(w*scale),round(h*scale)),interpolation=cv.INTER_AREA)
    y=(1080-view.shape[0])//2
    panel[y:y+view.shape[0],40:40+view.shape[1]]=view
    label(panel,(40,72),f'{n:03}    /    {c["label"]}    /    {t}    /    0.5x',.95)
    ids=participants(c)
    cols=1 if len(ids)<=5 else 2
    rows=(len(ids)+cols-1)//cols
    pitch=min(470,912//rows)
    s=min(pitch-12,404 if cols==1 else 186)
    label(panel,(40,1031),'Each pair: original photo  /  decoded frame',.72)
    for j,person in enumerate(ids):
        x=967+j//rows*(908//cols)
        y=(1080-pitch*rows)//2+j%rows
        label(panel,(x,y+s//2),person,.63)
        x+=64
        panel[y:y+s,x:x+s]=cv.resize(review.images[person],(s,s),interpolation=cv.INTER_AREA)
        if boxes:
            panel[y:y+s,x+s+10:x+s*2+10]=square(im,boxes[j],s)
    if not boxes:label(panel,(40,976),'REVIEW   /   Check visible count and occlusion',.7,(120,186,255))
    return panel

@contextmanager
def reel(out,fps,enabled):
    if not enabled:
        yield None
        return
    args=[get_ffmpeg_exe(),'-v','error','-nostdin','-n','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080',
          '-framerate',f'{fps}/2','-i','pipe:0','-an','-vf',f'scale=out_color_matrix=bt709,fps={fps},setsar=1',
          '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-pix_fmt','yuv420p',
          '-c:v','libx264','-crf','16','-threads','3','-movflags','+faststart',str(out/'compare_0.5x.mp4')]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        try:yield proc.stdin
        finally:
            proc.stdin.close()
            if proc.wait():raise RuntimeError('reel failed')

def run(base,plan,video,out,step=1,slow=False,recheck=False):
    require(step>0 and (not slow or step==1),'half speed requires every frame')
    fps,N=plan['fps'],plan['frames']
    review=Review(base,plan['cast'])
    cuts=plan['cuts']
    cursor=0
    require(not slow or all(len(key)<=5 and key.isascii() and key.isalnum() for key in review.ids),
            'use short IDs such as R01. Keep stage names in the separate name field.')
    for c in cuts:
        ids=participants(c)
        require(c['frame']==cursor<c['end'] and bool(ids)!=bool(c.get('skip')),'review ranges need explicit coverage')
        require(len(set(ids))==len(ids) and set(ids)<=set(review.ids),'invalid slot labels')
        cursor=c['end']
    require(cursor==N and any(participants(c) for c in cuts),'no comparable shots or incorrect total length')
    out.mkdir(parents=True,exist_ok=False)
    report=dict(step=step,frames_checked=0,positions=0,matched_count=0,nearest=0,count_mismatch_frames=0,
                reference_count=len(review.ids),checked_shots=sum(bool(participants(c)) for c in cuts),
                flagged_positions=0,excluded=[(i,c['skip']) for i,c in enumerate(cuts,1) if c.get('skip')])
    picks={}
    idx=0
    decoded=0
    with av.open(str(video)) as v,(out/'face.csv').open('x',encoding='utf-8-sig',newline='') as log,reel(out,fps,slow) as pipe:
        stream=v.streams.video[0]
        stream.codec_context.thread_count=2
        require(stream.average_rate==fps,'wrong fps')
        w=csv.writer(log)
        w.writerow(['镜号','实际帧','时间码 分秒帧','预期ID','姓名','检测宽','检测人数','预期人数','脸高按1344宽','目标余弦','最接近ID','领先其他最高分','复查原因','五档复查各宽度与第一名','有效档平均第一名'])
        for k,fr in enumerate(v.decode(stream)):
            require(k<N and fr.pts*fr.time_base*fps==k,'unexpected frame time')
            decoded+=1
            if k>=cuts[idx]['end']:idx+=1
            c=cuts[idx]
            ids=participants(c)
            if not ids or (k-c['frame'])%step:continue
            im=fr.reformat(format='bgr24',threads=2).to_ndarray()
            rows=c['faces']
            widths=c.get('widths',[768,1088,1344,512] if len(ids)==1 else [1088,1344,1664])
            width,found,boxes,scores=review.match(im,rows,widths)
            t=tc(k,fps)
            report['positions']+=len(ids)
            report['frames_checked']+=1
            if not boxes:report['count_mismatch_frames']+=1
            if pipe:pipe.write(page(im,idx+1,c,t,review,boxes).tobytes())
            rechecks=None
            for slot,person in enumerate(ids):
                record=[idx+1,k,t,person,plan['cast'][person]['name'],width,found,len(ids)]
                if not boxes:
                    w.writerow(record+['','','','','人数不符，未分配位置','',''])
                    report['flagged_positions']+=1
                    continue
                score=scores[slot]
                key=(person,'SOLO' if len(ids)==1 else 'GROUP')
                # Prefer the midpoint of the first solo or the largest group. Never select by score.
                priority=(-len(ids),idx,abs(k-(c['frame']+c['end'])//2))
                if key not in picks or priority<picks[key][0]:
                    picks[key]=(priority,t,square(im,boxes[slot],288))
                j=review.ids.index(person)
                top=review.ids[score.argmax()]
                gap=float(score[j]-np.delete(score,j).max()) if len(score)>1 else None
                height=round(boxes[slot][3]*1344/im.shape[1])
                report['matched_count']+=1
                report['nearest']+=int(top==person)
                flags=[]
                if height<80:flags.append('小脸')
                if score[j]<.50:flags.append('低分')
                if gap is not None and gap<.025:flags.append('接近' if top==person else '排序变化')
                if flags:report['flagged_positions']+=1
                details=winner=''
                if recheck and top!=person:
                    if rechecks is None:
                        rechecks=[review.match(im,rows,[s]) for s in (960,1088,1344,1536,1920)]
                    valid=[arr[slot] for _,_,_,arr in rechecks if arr is not None]
                    details=' / '.join(f'{s} '+(review.ids[arr[slot].argmax()] if arr is not None else '人数不符') for s,_,_,arr in rechecks)
                    if valid:winner=review.ids[np.mean(valid,axis=0).argmax()]
                w.writerow(record+[height,round(float(score[j]),4),top,'' if gap is None else round(gap,4),' '.join(flags),details,winner])
    require(decoded==N,'short decode')
    overview(out,review,plan,picks)
    if slow:
        with av.open(str(out/'compare_0.5x.mp4')) as m:
            require(m.streams.video[0].frames==2*report['frames_checked'] and not m.streams.audio,'reel length or audio')
    (out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ['base','plan','film','out']:p.add_argument(field,type=Path)
    p.add_argument('--step',type=int,default=1)
    p.add_argument('--reel',action='store_true')
    p.add_argument('--recheck',action='store_true')
    a=p.parse_args()
    print(json.dumps(run(a.base.resolve(),read(a.plan),a.film,a.out,a.step,a.reel,a.recheck),ensure_ascii=False,indent=2))
