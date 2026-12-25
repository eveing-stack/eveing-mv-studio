"""Estimate beat alternatives before committing a frame grid. Times are relative to the selected excerpt."""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

RATE, HOP, N = 16000, 80, 1024
HZ = RATE//HOP

def decode(path,start,seconds):
    args=[get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(path),'-ss',str(start)]
    if seconds is not None:args+=['-t',str(seconds)]
    data=subprocess.check_output(args+['-map','0:a:0','-ac','1','-ar',str(RATE),'-f','f32le','pipe:1'])
    x=np.frombuffer(data,dtype='<f4')
    if seconds is not None and abs(len(x)-round(seconds*RATE))>2:
        raise ValueError(f'配乐长度不足或解码不符，实际 {len(x)/RATE:.5f} 秒')
    if len(x)<RATE: raise ValueError('分析至少需要一秒音频')
    return x

def flux(x):
    buf=np.lib.stride_tricks.sliding_window_view(np.pad(x,N//2),N)[::HOP]
    win=np.hanning(N).astype('f')
    rows=[]
    for j in range(0,len(buf),1024):
        spec=np.abs(np.fft.rfft(buf[max(0,j-1):j+1024]*win))
        diff=np.maximum(np.diff(np.log1p(spec),axis=0),0)
        rows.extend(np.stack((diff[:,2:11].mean(1),diff[:,2:470].mean(1)),axis=1))
    bands=np.vstack(([0.,0.],np.asarray(rows)))
    bands/=np.maximum(1e-6,np.quantile(bands,.98,axis=0))
    y=np.clip(bands,0,4)@np.array([.56,.44])
    return np.convolve(y,np.hanning(9)/4,mode='same')

def candidates(y):
    if len(y)<3*HZ or y.std()<1e-5:return []
    v=y-np.convolve(y,np.hanning(101)/50,mode='same')
    v/=np.maximum(.02,np.sqrt(np.convolve(v**2,np.hanning(401)/200,mode='same')))
    if not np.any(v):return []
    n=2*len(v)
    ac=np.fft.irfft(np.abs(np.fft.rfft(v,n))**2,n)[:min(len(v),1601)]
    ac/=ac[0]
    bpm=np.arange(59,222,.05)
    score=sum(np.interp(HZ*60*k/bpm,np.arange(len(ac)),ac,right=0)/np.sqrt(k) for k in range(1,9))
    top=[]
    for j in np.argsort(score)[::-1]:
        b=round(float(bpm[j]),2)
        if score[j]<.075 or len(top)==4:break
        if not 60<=b<=220 or score[j]<max(score[j-1],score[j+1]):continue
        if all(abs(b-p['bpm'])>=4 for p in top):
            top.append(dict(bpm=b,score=round(float(score[j]),3)))
    return top

def phase(y,bpm):
    period=60*HZ/bpm
    bins=round(period)
    p=np.rint((np.arange(len(y))%period)*bins/period).astype(int)%bins
    return np.argmax(np.bincount(p,weights=y))/bins*period/HZ

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('music',type=Path)
    ap.add_argument('--start',type=float,default=0)
    ap.add_argument('--seconds',type=float)
    ap.add_argument('--fps',type=float,default=24)
    ap.add_argument('--bpm',type=float)
    ap.add_argument('--first',type=float)
    ap.add_argument('--out',type=Path,help='new analysis directory')
    a=ap.parse_args()
    if a.start<0 or a.fps<=0 or (a.bpm is not None and a.bpm<=0):ap.error('invalid time base')
    x=decode(a.music,a.start,a.seconds)
    y=flux(x)
    duration=len(x)/RATE
    report=dict(start=a.start,seconds=duration,fps=a.fps,frames=round(duration*a.fps),
                candidates=candidates(y),windows={str(i//HZ):candidates(y[i:i+15*HZ]) for i in range(0,len(y)-1,15*HZ)})
    if a.bpm:
        offset=a.first if a.first is not None else phase(y,a.bpm)
        if not 0<=offset<duration:ap.error('--first is relative to the cut')
        report.update(bpm=a.bpm,first=round(float(offset),5),estimated_phase=a.first is None)
    elif a.first is not None:ap.error('--first needs --bpm')
    text=json.dumps(report,ensure_ascii=False,indent=2)
    print(text)
    if not a.out:return
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'tempo.json').write_text(text,encoding='utf8')
    hits=[i for i in range(1,len(y)-1) if y[i]>.12 and y[i]==max(y[max(i-12,0):i+13])]
    with (a.out/'onsets.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['截取后秒','原曲秒','帧','起音强度'])
        for i in hits:
            k=round(i/HZ*a.fps)
            if k<report['frames']:w.writerow([i/HZ,round(a.start+i/HZ,6),k,round(float(y[i]),4)])
    if a.bpm:
        with (a.out/'beats.csv').open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(['拍序','截取后秒','原曲秒','帧','量化误差毫秒'])
            for j,t in enumerate(np.arange(offset,duration,60/a.bpm)):
                k=round(t*a.fps)
                if k<report['frames']:w.writerow([j+1,round(t,6),round(t+a.start,6),k,round((k/a.fps-t)*1000,3)])

if __name__=='__main__':main()
