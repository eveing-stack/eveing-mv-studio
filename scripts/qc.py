"""Decode a rendered version. Report failures separately from subjective review items."""
import argparse
from itertools import zip_longest
import json
import hashlib
from pathlib import Path
import re
import subprocess

import av
import cv2 as cv
from imageio_ffmpeg import get_ffmpeg_exe
import numpy as np

from timeline import read,local,require,tc

FF=[get_ffmpeg_exe(),'-nostdin','-hide_banner']
cv.setNumThreads(2)

def decode(p,plan,kind):
    with av.open(str(p)) as v:
        s=v.streams.video[0]
        c=s.codec_context
        c.thread_count=2
        is_play=kind=='play'
        audio=kind in ('master','play')
        size=plan['play_size'] if is_play else plan['size']
        require([c.width,c.height]==size and s.average_rate==plan['fps'],p.name+' geometry')
        require(c.name==('h264' if is_play else 'prores'),p.name+' codec')
        require(c.pix_fmt=='yuv420p' if is_play else '4444' in str(c.profile),p.name+' profile')
        require(tuple(map(int,[c.colorspace,c.color_range,c.color_primaries,c.color_trc]))==(1,1,1,1),p.name+' color')
        require(len(v.streams.audio)==int(audio),p.name+' tracks')
        if audio:
            a=v.streams.audio[0]
            require(a.codec_context.name==('aac' if is_play else 'pcm_s24le') and a.codec_context.sample_rate==48000 and a.codec_context.channels==2,p.name+' audio format')
            require(a.duration is not None and abs(float(a.duration*a.time_base)-plan['frames']/plan['fps'])<.001,p.name+' audio duration')
            require(abs(float((a.start_time or 0)*a.time_base))<.001,p.name+' audio start')
        if kind=='titles':require('yuva' in c.pix_fmt,'missing alpha')
        count=0
        for f in v.decode(s):
            require(f.time_base*f.pts*plan['fps']==count,p.name+' discontinuous pts')
            count+=1
            yield f.reformat(format='bgra' if kind=='titles' else 'bgr24',src_colorspace='ITU709',threads=1).to_ndarray()
        require(count==plan['frames'],p.name+' frame count')

def audio(path,period):
    out=subprocess.check_output(FF+['-v','error','-i',str(path),'-map','0:a:0','-t',str(period),'-f','f32le','pipe:1'])
    return np.frombuffer(out,'<f4').reshape((-1,2))

def loudness(p):
    result=subprocess.run(FF+['-i',str(p),'-map','0:a:0','-af','ebur128=peak=true','-f','null','-'],
                          check=True,stderr=subprocess.PIPE)
    txt=result.stderr.decode(errors='replace').split('Summary:')[-1]
    return {k:float(re.search(tag+r':\s+([-\d.]+|-inf)',txt)[1]) for k,tag in [('lufs','I'),('dBTP','Peak')]}

def audit(base,version):
    project=base/'06_剪辑工程'/version
    films=base/'07_成片'/version
    out=base/'08_验收'/version
    plan=read(local(base,f'06_剪辑工程/{version}/conform.json'))
    paths={'plate':project/'clean.mov','titles':project/'titles.mov','master':films/'master.mov','play':films/'play.mp4'}
    out.mkdir(exist_ok=False)
    wav=local(base,plan['music'])
    period=plan['frames']/plan['fps']
    x=audio(wav,period)
    require(len(x)==round(period*48000) and np.array_equal(x,audio(paths['master'],period)),'WAV / master differ')
    y=audio(paths['play'],period)
    require(x.shape==y.shape,'AAC length')
    energy=float(np.sum(x*x)*np.sum(y*y))
    require(energy>0,'silent track')
    report=dict(frames=plan['frames'],seconds=period,samples=len(x),aac_correlation=round(float(np.sum(x*y)/np.sqrt(energy)),6),
                master=loudness(paths['master']),play=loudness(paths['play']),review=[],cut_frames=[])
    if report['aac_correlation']<.98:report['review'].append('check AAC alignment / downmix')
    if max(report[k]['dBTP'] for k in ['master','play'])>=0:report['review'].append('check true peak')
    anchors={c['frame'] for c in plan['cuts']}
    titles={k for c in plan['cards'] for k in range(c['frame'],c['end'])}
    mid={int((c['frame']+c['end'])//2) for c in plan['cards']}
    stills={int((c['frame']+c['end'])//2):i for i,c in enumerate(plan['cuts'],1)}
    last=None
    maxerror=0.
    for k,frames in enumerate(zip_longest(*(decode(p,plan,kind) for kind,p in paths.items()))):
        require(all(f is not None for f in frames),'short track')
        plate,fg,master,play=frames
        visible=bool(fg[:,:,3].max())
        require((not visible or k in titles) and (k not in mid or visible),'unexpected/missing graphics '+str(k))
        if visible:
            a=fg[:,:,3:4].astype('f')/255
            plate=np.rint(plate*(1-a)+fg[:,:,:3]*a).astype('u1')
        error=float(cv.absdiff(master,plate).mean())
        maxerror=max(maxerror,error)
        small=cv.resize(play,(240,135),interpolation=cv.INTER_AREA)
        gray=cv.cvtColor(small,cv.COLOR_BGR2GRAY)
        delta=0 if last is None else cv.absdiff(last,gray).mean()
        if gray.mean()<1 or (k not in anchors and (delta<.03 or delta>50)):report['cut_frames'].append(tc(k,plan['fps']))
        last=gray
        if k in stills:
            w=min(768,play.shape[1])
            im=cv.resize(play,(w,round(w*play.shape[0]/play.shape[1])),interpolation=cv.INTER_AREA)
            cv.imencode('.jpg',im,[cv.IMWRITE_JPEG_QUALITY,95])[1].tofile(out/f'{stills[k]:03d}_{k:06d}.jpg')
    report['max_mean_error_255']=round(maxerror,5)
    if maxerror>.8:report['review'].append('check colors, compositing and straight alpha')
    inventory=base/'01_策划与核验/素材清单.json'
    if inventory.is_file():
        original=read(inventory)['files']
        for r in original:
            with local(base.parent,r['file']).open('rb') as fd:
                require(hashlib.file_digest(fd,'sha256').hexdigest()==r['sha256'],'source changed: '+r['file'])
        report['originals_verified']=len(original)
    (out/'technical.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('base',type=Path)
    ap.add_argument('version')
    a=ap.parse_args()
    require(Path(a.version).name==a.version and a.version not in ('','.','..'),'invalid version')
    output=audit(a.base.resolve(),a.version)
    print(json.dumps(output,ensure_ascii=False,indent=2))
    if output['review']:raise SystemExit(1)
