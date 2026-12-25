"""Read-only by default. --init creates a fresh production directory."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageOps

DIRS = ['01_策划与核验','02_音乐','03_美术与包装','04_分镜输入','05_MiniMax原片',
        '06_剪辑工程','07_成片','08_验收','09_工作流与日志','工作文件']
FORMATS = {'photo': 'jpg jpeg png webp tif tiff bmp',
           'music': 'wav mp3 flac aac m4a ogg aif aiff',
           'video': 'mp4 mov m4v mkv webm avi mxf'}
TYPES = {'.'+ext:k for k, exts in FORMATS.items() for ext in exts.split()}
PHOTO_DIRS = {'艺人照片','成员照片','艺人原照','成员','艺人','photos','artists','cast'}
SKIP = {'工作文件','mv依赖','outputs','work','node_modules','__pycache__','回收站'}
ROLE = re.compile(r'^(DJ|MC|VJ|SINGER|DANCER)[\s._·\-–—]+(.+)$', re.I)

def actor(stem):
    m = ROLE.match(stem.strip())
    return (m[1].upper(),m[2].strip()) if m else ('',stem.strip())

def media_paths(root):
    for folder, dirs, files in os.walk(root):
        dirs[:]=[d for d in dirs if not d.startswith(('.', 'MV制作','~$'))
                 and d.casefold() not in SKIP and d not in DIRS
                 and not (Path(folder)/d).is_symlink() and not os.path.isjunction(Path(folder)/d)]
        for name in files:
            path=Path(folder)/name
            if path.suffix.lower() in TYPES and not path.is_symlink():
                yield path

def inspect(root):
    files, seen, warnings = [], {}, []
    for path in sorted(media_paths(root), key=lambda p:p.as_posix().casefold()):
        rel = path.relative_to(root)
        kind = TYPES.get(path.suffix.lower())
        with path.open('rb') as src:
            digest = hashlib.file_digest(src, 'sha256').hexdigest()
        row = dict(file=rel.as_posix(), kind=kind, bytes=path.stat().st_size, sha256=digest)
        if digest in seen:
            row['duplicate_of'] = seen[digest]
            warnings.append(f'内容重复 {rel} / {seen[digest]}')
        seen[digest] = row['file']
        try:
            if kind == 'photo':
                with Image.open(path) as im:
                    row['size'] = list(im.size)
                    row['orientation'] = im.getexif().get(274, 1)
                    im.load()
            else:
                with av.open(str(path)) as media:
                    v = media.streams.video[0] if kind == 'video' else media.streams.audio[0]
                    row['duration'] = float(v.duration*v.time_base) if v.duration else (media.duration or 0)/av.time_base
                    if kind == 'video':
                        row.update(size=[v.codec_context.width,v.codec_context.height], fps=str(v.average_rate), audio=bool(media.streams.audio))
        except Exception as err:
            row['error'] = str(err)
            warnings.append(f'文件需检查 {rel}')
        files.append(row)
    photos = [r for r in files if r['kind']=='photo']
    marked = [r for r in photos if any(k.casefold() in PHOTO_DIRS for k in Path(r['file']).parts[:-1])]
    candidates = marked or [r for r in photos if not re.search('参考|logo|标志|海报|姓名条|团标|封面',r['file'],re.I)]
    groups = {}
    for r in candidates:
        if 'error' in r or 'duplicate_of' in r:
            continue
        p = Path(r['file'])
        parts = p.parts[:-1]
        container = next((i for i,x in enumerate(parts) if x.casefold() in PHOTO_DIRS),None)
        label = parts[container+1] if container is not None and container+1<len(parts) else p.stem
        role, name = actor(label)
        g = groups.setdefault(label, dict(id=f'R{len(groups)+1:02d}',label=label,name=name,role=role,photos=[]))
        g['photos'].append(r['file'])
    if not marked or not groups:
        warnings.append('未定位专用照片目录或有效成员，需看图确认名单')
    if sum(r['kind']=='music' for r in files)!=1:
        warnings.append('检查配乐缺失或多首候选')
    return dict(folder=root.name,files=files,cast_candidates=list(groups.values()),warnings=warnings)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root',type=Path)
    ap.add_argument('--init',metavar='NEW_FOLDER')
    a=ap.parse_args()
    root=a.root.resolve(strict=True)
    if not root.is_dir():ap.error('input must be a directory')
    info=inspect(root)
    if a.init:
        if Path(a.init).name!=a.init or a.init in ('.','..') or not a.init.startswith('MV制作'):
            ap.error('use a new folder name such as MV制作_v001')
        base=root/a.init
        base.mkdir(exist_ok=False)
        for d in DIRS:(base/d).mkdir()
        plan=base/DIRS[0]
        (plan/'素材清单.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
        group=info['cast_candidates']
        for i in range(0,len(group),16):
            subset=group[i:i+16]
            board=Image.new('RGB',(4*256,((len(subset)+3)//4)*350),'#151416')
            for j,g in enumerate(subset):
                with Image.open(root/g['photos'][0]) as im:
                    im=ImageOps.exif_transpose(im).convert('RGB')
                    im.thumbnail((248,310))
                    x,y=j%4*256,j//4*350
                    board.paste(im,(x+(256-im.width)//2,y+310-im.height))
                    ImageDraw.Draw(board).text((x+8,y+317),g['id'],fill='white',font_size=20)
            board.save(plan/f'成员候选_{i//16+1:02d}.jpg',quality=94)
    print(json.dumps(info,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
