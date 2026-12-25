"""Baseline conform. For custom finishing, adapt a copy in the current project."""
import argparse
import csv
import json
from contextlib import contextmanager
from pathlib import Path
import subprocess

import av
import cv2 as cv
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from timeline import local,read,require,validate,tc
from tracks import write_xml

FF=[get_ffmpeg_exe(),'-v','error','-nostdin','-n']
COLOR=['-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv']
TAGS=',setsar=1,setparams=field_mode=prog:range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709'
cv.setNumThreads(2)

def frames(base,plan,c):
    W,H=plan['size']
    n=c['end']-c['frame']
    if c['label']=='LOGO':
        for _ in range(n):yield np.zeros((H,W,3),'f')
        return
    x,y,w,h=c['crop']
    with av.open(str(local(base,c['src']))) as source:
        stream=source.streams.video[0]
        stream.codec_context.thread_count=2
        targets=iter(c['source_frames'])
        target=next(targets)
        z0,z1=c.get('zoom',[0,0])
        cx,cy=c.get('pivot',[.5,.42])
        require(0<=cx<=1 and 0<=cy<=1,'pivot outside crop')
        i=0
        for idx,f in enumerate(source.decode(stream)):
            if idx<target:continue
            require(idx==target,'missing source frame')
            pix=f.reformat(format='bgr48le',threads=2).to_ndarray()[y:y+h,x:x+w]
            u=i/max(n-1,1)
            z=1+(z0+(z1-z0)*u*u*(3-2*u))/100
            if z!=1 or (w,h)!=(W,H):
                M=np.float32([[W*z/w,0,W*cx*(1-z)],[0,H*z/h,H*cy*(1-z)]])
                pix=cv.warpAffine(pix,M,(W,H),flags=cv.INTER_LANCZOS4,borderMode=cv.BORDER_REPLICATE)
            yield pix.astype('f')/65535.
            i+=1
            target=next(targets,None)
            if target is None:return
    raise RuntimeError('short source '+c['label'])

def load_card(base,c):
    raw=cv.imdecode(np.fromfile(local(base,c['png']),np.uint8),cv.IMREAD_UNCHANGED)
    require(raw.ndim==3 and raw.shape[2]==4,'RGBA PNG required')
    z=raw.astype('f')/np.iinfo(raw.dtype).max
    z[:,:,:3]*=z[:,:,3:4]
    return cv.resize(z,(c['w'],round(z.shape[0]*c['w']/z.shape[1])),interpolation=cv.INTER_AREA)

def graphic(shape,c,pixels,t):
    out=np.zeros((*shape,4),'f')
    if c:
        z=pixels.copy()
        n=c['end']-c['frame']
        i=t-c['frame']
        enter=min(1,(i+1)/max(1,min(n//3,6)))
        leave=min(1,(n-i)/max(1,min(n//3,4))) if c.get('fade_out',True) else 1.
        if c.get('shine',False):
            h,w=z.shape[:2]
            y,x=np.ogrid[:h,:w]
            beam=np.exp(-((x/w+.18*y/h-(1.6*(i+.5)/n-.2))/.08)**2)
            z[:,:,:3]+=.45*beam[:,:,None]*(z[:,:,3:4]-z[:,:,:3])
        x,y=c['x'],c['y']
        out[y:y+z.shape[0],x:x+z.shape[1]]=z*(enter*leave)
    return out

def pack(arr):return np.rint(arr.clip(0,1)*65535.).astype('<u2').tobytes()

@contextmanager
def prores(dest,plan,alpha=False,wav=None):
    w,h=plan['size']
    args=FF+['-f','rawvideo','-pixel_format','bgra64le' if alpha else 'bgr48le','-video_size',f'{w}x{h}',
             '-framerate',str(plan['fps']),'-i','pipe:0']
    args+=['-i',str(wav),'-map','0:v','-map','1:a:0','-c:a','pcm_s24le'] if wav else ['-an']
    args+=['-vf','scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int'+TAGS,'-c:v','prores_ks','-profile:v','4',
           '-pix_fmt','yuva444p10le' if alpha else 'yuv444p10le','-alpha_bits','16' if alpha else '0','-q:v','1','-threads','2',*COLOR,str(dest)]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        try:yield proc.stdin.write
        finally:
            proc.stdin.close()
            if proc.wait():raise RuntimeError(str(dest))

def render(base,plan,version):
    require(Path(version).name==version and version not in ('','.','..'),'invalid version')
    info=validate(base,plan)
    print(info,flush=True)
    require(not info['no_visible_face'],'missing cast member')
    if plan.get('credits',True):require(not info['missing_credit'],'missing name')
    project=base/'06_剪辑工程'/version
    delivery=base/'07_成片'/version
    require(not delivery.exists() and not project.exists(),'new version required')
    for d in (project,delivery):d.mkdir()
    plate,titles=project/'clean.mov',project/'titles.mov'
    master,main=delivery/'master.mov',delivery/'play.mp4'
    wav=local(base,plan['music'])
    (project/'conform.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf8')
    with (project/'cuts.csv').open('x',encoding='utf-8-sig',newline='') as log:
        w=csv.writer(log)
        w.writerow(['镜号','成片入点','出点不含','原片','源入点','源出点不含','逐帧取样','动作','文件'])
        for c in plan['cuts']:
            w.writerow([c['index'],tc(c['frame'],plan['fps']),tc(c['end'],plan['fps']),c['label'],c.get('first'),c.get('outside'),c.get('source_frames'),c.get('action'),c.get('src')])
    cards={i:c for c in plan['cards'] for i in range(c['frame'],c['end'])}
    pix=None
    with prores(plate,plan) as write_plate,prores(titles,plan,True) as write_titles,prores(master,plan,wav=wav) as write_master:
        for cut in plan['cuts']:
            for t,im in enumerate(frames(base,plan,cut),cut['frame']):
                card=cards.get(t)
                if card and t==card['frame']:pix=load_card(base,card)
                fg=graphic(im.shape[:2],card,pix,t)
                rgb=pack(im)
                write_plate(rgb)
                a=fg[:,:,3:4]
                write_master(pack(fg[:,:,:3]+im*(1-a)) if card else rgb)
                if card:fg[:,:,:3]/=np.maximum(a,1e-7)
                write_titles(pack(fg) if card else bytes(fg.size*2))
            print(cut['index'],cut['label'],cut['end'],flush=True)
    pw,ph=plan['play_size']
    subprocess.run(FF+['-i',str(master),'-map','0:v:0','-map','0:a:0','-vf',f'scale={pw}:{ph}:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709,format=yuv420p'+TAGS,
                       '-c:v','libx264','-pix_fmt','yuv420p','-profile:v','high','-crf','14','-g',str(plan['fps']*2),'-threads','3',
                       '-c:a','aac','-b:a','320k','-ar','48000','-movflags','+faststart',*COLOR,str(main)],check=True)
    write_xml(project/'edit.xml',plan,plate,titles,wav)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('base',type=Path)
    ap.add_argument('plan',type=Path)
    ap.add_argument('version')
    a=ap.parse_args()
    render(a.base.resolve(),read(a.plan),a.version)
