"""Validate a zero-based, exclusive-out MV plan and map every cut to real source frames."""
import argparse
from collections import Counter
import json
from pathlib import Path
import wave

import av
import numpy as np
from PIL import Image

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def tc(frame,fps):
    return f'{frame//(60*fps):02d}:{frame//fps%60:02d}:{frame%fps:02d}'

def require(ok,msg):
    if not ok:raise ValueError(msg)

def local(base,name):
    path=(base/name).resolve(strict=True)
    require(path.is_relative_to(base) and path.is_file(),f'outside project or not a file: {name}')
    return path

def mapping(a,b,n,curve):
    require(0<=a<b and b-a>=n>0, f'insufficient source [{a},{b}) for {n} frames')
    u=np.linspace(0.,1.,n)
    shape={'L':u, 'A':u**2.45, 'D':1-(1-u)**2.45, 'S':u*u*(3-2*u)}[curve]
    return (a+np.arange(n)+np.rint((b-a-n)*shape).astype(int)).tolist()

def participants(cut):
    return [v for row in cut.get('faces',[]) for v in row]

def validate(base,plan):
    fps,N=plan['fps'],plan['frames']
    W,H=plan['size']
    pw,ph=plan['play_size']
    require(type(fps)==int and fps>0 and type(N)==int and N>0,'fps/frames')
    require(W*ph==H*pw and all(type(v)==int and v>0 and v%2==0 for v in [W,H,pw,ph]),'output aspect/size')
    for person,r in plan['cast'].items():
        require(person!='LOGO' and r['name'].strip(),person)
        local(base,r['photo'])
    with wave.open(str(local(base,plan['music']))) as sound:
        require((sound.getframerate(),sound.getnchannels(),sound.getsampwidth())==(48000,2,3),'WAV must be 48k/24-bit stereo')
        require(sound.getnframes()==round(N*48000/fps),'WAV sample count does not match frame grid')
    meta,used,exposure={}, {},Counter()
    cursor=0
    for i,c in enumerate(plan['cuts'],1):
        end=c['end']
        require(c['frame']==cursor and type(end)==int and cursor<end<=N, f'gap/overlap at cut {i}')
        n=end-cursor
        cursor=end
        c['index']=i
        rows=c.get('faces',[])
        require(all(isinstance(row,list) and row for row in rows),f'faces must be a list of rows #{i}')
        people=participants(c)
        require(len(people)==len(set(people)) and set(people)<=plan['cast'].keys(),f'cast #{i}')
        require(bool(people) != bool(c.get('skip')),f'define either visible face rows or skip reason #{i}')
        exposure.update({who:n for who in people})
        if c['label']=='LOGO':
            require(not people and not c.get('src'),'LOGO is a black plate with title overlay')
            continue
        if not c.get('src'):
            key=c['label']
            require(Path(key).name==key,'invalid label')
            file=read(local(base,'09_工作流与日志/'+key+'.done'))['file']
            c['src']=f'05_MiniMax原片/{key}/{file}'
        p=local(base,c['src'])
        if p not in meta:
            with av.open(str(p)) as src:
                v=src.streams.video[0]
                require(v.average_rate==fps and v.frames>0,'conform to output CFR first: '+p.name)
                meta[p]=(v.codec_context.width,v.codec_context.height,v.frames)
        w,h,limit=meta[p]
        a,b=c['first'],c['outside']
        require(b<=limit,f'out of range #{i}')
        order=mapping(a,b,n,c.get('curve','L'))
        if 'source_frames' in c:
            order=c['source_frames']
            require(len(order)==n and all(type(j)==int and a<=j<b for j in order) and order==sorted(set(order)),f'invalid custom remap #{i}')
        prior=used.setdefault(p,set())
        require(not prior.intersection(order),f'reused frames #{i} / {p.name}')
        prior.update(order)
        c['source_frames']=order
        if 'crop' not in c:
            require(w>=W and h>=H, f'set explicit crop #{i}')
            c['crop']=[(w-W)//2,(h-H)//2,W,H]
        x,y,cw,ch=c['crop']
        require(0<=x<x+cw<=w and 0<=y<y+ch<=h and cw*H==ch*W, f'crop #{i}')
        require(all(z>=0 for z in c.get('zoom',[0,0])),'zoom is percent above base crop')
    require(cursor==N,'length mismatch')
    previous=0
    credited=Counter()
    for card in plan['cards']:
        who=card['id']
        require(who=='LOGO' or who in plan['cast'],who)
        require(previous<=card['frame']<card['end']<=N,'cards out of order or overlapping')
        previous=card['end']
        if who!='LOGO':
            credited[who]+=1
            visible=sum(max(0,min(card['end'],c['end'])-max(card['frame'],c['frame']))
                        for c in plan['cuts'] if participants(c)==[who])
            require(visible==card['end']-card['frame'],'name must stay on correct solo shot: '+who)
        with Image.open(local(base,card['png'])) as img:
            require('A' in img.getbands() and img.getchannel('A').getextrema()[0]<255 and img.getchannel('A').getextrema()[1]>0,'card must have visible and transparent pixels')
            h=round(img.height*card['w']/img.width)
            require(0<=card['x']<card['x']+card['w']<=W and 0<=card['y']<card['y']+h<=H,'card outside frame')
    for c in plan['cuts']:
        if c['label']=='LOGO':
            require(any(card['id']=='LOGO' and card['frame']<c['end'] and card['end']>c['frame']
                        for card in plan['cards']),'blank LOGO plate')
    return dict(frames=N,cuts=len(plan['cuts']),sources=len(meta),face_frames=dict(exposure),cards=dict(credited),
                no_visible_face=sorted(plan['cast'].keys()-exposure.keys()),missing_credit=sorted(plan['cast'].keys()-credited.keys()),
                logo_events=sum(q['id']=='LOGO' for q in plan['cards']))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    p.add_argument('plan',type=Path)
    args=p.parse_args()
    print(json.dumps(validate(args.base.resolve(),read(args.plan)),ensure_ascii=False,indent=2))
