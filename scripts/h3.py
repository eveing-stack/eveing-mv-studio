"""Prepare local H3 FL2VA graphs, advance one known take, or audit archived takes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from http.client import HTTPConnection

import av
from PIL import Image

MODEL = Path(__file__).resolve().parents[1]/'assets'/'h3-fl2va.json'

def read(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))

def save(path,obj):
    with path.open('x',encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def check_id(s):
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,45}',s):
        raise ValueError(f'Use a simple unique take ID, got {s!r}')
    return s

def graph(base,job):
    label=check_id(job['id'])
    frames=job.get('frames',124)
    if not isinstance(frames,int) or frames<22 or (frames-5)%17 or frames<job.get('need',1):
        raise ValueError(f'{label}: require 5+17n frames and enough source frames')
    prompt=job['prompt'].strip()
    if not prompt:raise ValueError(label+' missing prompt')
    g=read(MODEL)
    g['5']['inputs'].update(prompt=prompt,length=frames)
    g['7']['inputs']['noise_seed']=job['seed']
    if not isinstance(job['seed'],int) or not 0<=job['seed']<2**64:raise ValueError('seed')
    g['14']['inputs']['filename_prefix']=label+'/MV_'+label
    inp=job.get('image')
    if not inp:
        if job.get('mode')!='text' or job.get('crop'):raise ValueError(label+' missing first frame')
        del g['20'],g['40'],g['5']['inputs']['first_frame']
        return g
    inputs=(base/'04_分镜输入').resolve()
    src=(inputs/inp).resolve(strict=True)
    if src.parent!=inputs or inp!=src.name or src.suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):
        raise ValueError(label+' use a local image filename')
    with Image.open(src) as im:
        w,h=im.size
        if im.getexif().get(274,1)!=1:raise ValueError(label+' normalize EXIF orientation in the working copy')
        im.load()
    g['20']['inputs']['image']=inp
    if 'crop' in job:
        x,y,cw,ch=job['crop']
        if not (all(type(v)==int for v in job['crop']) and 0<=x<x+cw<=w and 0<=y<y+ch<=h):
            raise ValueError(label+' invalid crop')
        g['39']=dict(class_type='ImageCrop',inputs=dict(image=['20',0],x=x,y=y,width=cw,height=ch))
        g['40']['inputs']['image']=['39',0]
    return g

def prepare(base,jobs):
    logs=base/'09_工作流与日志'
    if not jobs:raise ValueError('no jobs')
    items={}
    for job in jobs:
        key=check_id(job['id'])
        if key in items:raise ValueError('duplicate '+key)
        g=graph(base,job)
        dest=logs/(key+'.json')
        record=dict(job=job,image_sha256=digest(base/'04_分镜输入'/job['image']) if job.get('image') else None)
        spec=logs/(key+'.spec')
        if dest.exists() and spec.exists() and read(dest)==g and read(spec)==record:
            items[key]=None
        elif any(logs.glob(key+'.*')) or (base/'05_MiniMax原片'/key).exists():
            raise FileExistsError(key+' already used. Give a retake a new ID.')
        else:items[key]=(dest,g,spec,record)
    for item in items.values():
        if item:
            dest,g,spec,record=item
            save(spec,record)
            save(dest,g)
    return {'prepared':list(items),'submitted':0}

def local(port):
    def api(endpoint,body=None):
        c=HTTPConnection('127.0.0.1',port,timeout=40)
        try:
            c.request('GET' if body is None else 'POST','/'+endpoint,
                      None if body is None else json.dumps(body).encode(),{'Content-Type':'application/json'})
            resp=c.getresponse()
            data=resp.read()
            if resp.status!=200:raise RuntimeError(f'{resp.status} {data[:400]!r}')
            return json.loads(data)
        finally:c.close()
    return api

def verify(base,label,g,pid,h,decode=False):
    if h['prompt'][1]!=pid or h['prompt'][2]!=g:raise ValueError(label+' history does not match ID/graph')
    if h['status']['status_str']!='success' or not h['status'].get('completed',True):
        raise ValueError(label+' not successful')
    item,=h['outputs']['14']['images']
    if item['type']!='output' or item['subfolder']!=label or Path(item['filename']).name!=item['filename']:
        raise ValueError(label+' wrong output')
    raw=(base/'05_MiniMax原片').resolve()
    p=(raw/label/item['filename']).resolve(strict=True)
    if not p.is_relative_to(raw) or p.parent.name!=label:raise ValueError('output path')
    with av.open(str(p)) as media:
        v=media.streams.video[0]
        c=v.codec_context
        params=g['5']['inputs']
        if (c.width,c.height,v.average_rate,v.frames)!=(params['width'],params['height'],24,params['length']):
            raise ValueError(label+' wrong size, fps or frame count')
        if c.name!='prores' or '4444' not in str(c.profile) or not media.streams.audio:
            raise ValueError(label+' unexpected video or missing audio')
        if decode and sum(1 for f in media.decode(video=0))!=v.frames:raise ValueError(label+' decode failed')
    return dict(file=p.name,bytes=p.stat().st_size,frames=params['length'])

def advance(base,label,api,submit):
    check_id(label)
    logs=base/'09_工作流与日志'
    def fn(s):return logs/(label+s)
    g=read(fn('.json'))
    if not fn('.id').exists():
        if any(fn(x).exists() for x in ['.posting','.history.json','.done']) or (base/'05_MiniMax原片'/label).exists():
            raise RuntimeError('Reconcile existing files or uncertain POST before any further submission')
        if not submit:return 'prepared'
        spec=read(fn('.spec'))
        job=spec['job']
        if job['id']!=label or g!=graph(base,job):raise ValueError('graph changed')
        if job.get('image') and spec['image_sha256']!=digest(base/'04_分镜输入'/job['image']):
            raise ValueError('first frame changed')
        q=api('queue')
        if q['queue_pending'] or q['queue_running']:return 'busy'
        save(fn('.posting'),{'sha256':digest(fn('.json'))})
        response=api('prompt',{'prompt':g,'client_id':'mv-'+label})
        with fn('.id').open('x',encoding='utf8') as f:f.write(response['prompt_id'])
        return 'submitted'
    pid=fn('.id').read_text().strip()
    if not re.fullmatch('[a-zA-Z0-9_-]+',pid):raise ValueError('invalid task ID')
    if not fn('.history.json').exists():
        h=api('history/'+pid).get(pid)
        if not h:return 'pending_or_unknown'
        save(fn('.history.json'),h)
    r=verify(base,label,g,pid,read(fn('.history.json')),not fn('.done').exists())
    if not fn('.done').exists():save(fn('.done'),r)
    if read(fn('.done'))['file']!=r['file']:raise ValueError('done/file mismatch')
    return 'verified'

def audit(base,decode):
    logs=base/'09_工作流与日志'
    labels={p.stem for p in logs.iterdir() if p.suffix in {'.id','.spec','.done','.posting'}}
    labels.update(p.name.split('.')[0] for p in logs.glob('*.history.json'))
    for p in logs.glob('*.json'):
        if re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,45}',p.stem) and not p.stem.endswith('_ImageGen'):
            g=read(p)
            if isinstance(g,dict) and g.get('5',{}).get('class_type','').startswith('MiniMaxH3'):labels.add(p.stem)
    ok,issues,pending=[],{},{}
    for k in sorted(labels):
        try:
            check_id(k)
            g=read(logs/(k+'.json'))
            if not (logs/(k+'.history.json')).exists() and not (logs/(k+'.done')).exists():
                pending[k]='id_without_history' if (logs/(k+'.id')).exists() else ('uncertain_post' if (logs/(k+'.posting')).exists() else 'prepared')
                continue
            pid=(logs/(k+'.id')).read_text().strip()
            r=verify(base,k,g,pid,read(logs/(k+'.history.json')),decode)
            if read(logs/(k+'.done'))['file']!=r['file']:raise ValueError('done/file mismatch')
            ok.append(k)
        except Exception as e:issues[k]=str(e)
    return dict(count=len(labels),verified=len(ok),full_decode=decode,pending=pending,issues=issues)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='op',required=True)
    p=sub.add_parser('prepare')
    p.add_argument('base',type=Path)
    p.add_argument('batch',type=Path)
    p=sub.add_parser('step')
    p.add_argument('base',type=Path)
    p.add_argument('label')
    p.add_argument('--port',type=int,required=True)
    p.add_argument('--submit',action='store_true')
    p=sub.add_parser('audit')
    p.add_argument('base',type=Path)
    p.add_argument('--decode',action='store_true')
    args=ap.parse_args()
    if args.op=='prepare':out=prepare(args.base,read(args.batch))
    if args.op=='step':out=advance(args.base,args.label,local(args.port),args.submit)
    if args.op=='audit':out=audit(args.base,args.decode)
    print(json.dumps(out,ensure_ascii=False,indent=2))
    if args.op=='audit' and (not out['count'] or out['issues'] or out['pending']):raise SystemExit(1)
