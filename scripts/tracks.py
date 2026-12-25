"""FCP 7 XML. V1 is a conformed plate, V2 is straight-alpha graphics, A1/A2 are the input WAV."""
import xml.etree.ElementTree as E
from urllib.parse import unquote,urlparse
from pathlib import Path

from timeline import require

def write_xml(file,plan,plate,titles,music):
    fps,N=plan['fps'],plan['frames']
    W,H=plan['size']
    def add(p,k,val=None,**attrs):
        n=E.SubElement(p,k,**attrs)
        if val is not None:n.text=str(val)
        return n
    def fields(p,**kv):
        for k,v in kv.items():add(p,k,v)
    def rate(p):fields(add(p,'rate'),timebase=fps,ntsc='FALSE')
    def code(p):
        t=add(p,'timecode')
        rate(t)
        fields(t,string='00:00:00:00',frame=0,displayformat='NDF')
    def fmt(p,video):
        s=add(p,'samplecharacteristics')
        if video:
            rate(s)
            fields(s,width=W,height=H,anamorphic='FALSE',pixelaspectratio='square',fielddominance='none',colordepth=24)
        else:fields(s,depth=24,samplerate=48000)
    doc=E.Element('xmeml',version='5')
    seq=add(doc,'sequence',id='sequence-1')
    fields(seq,name=plan['title'],duration=N)
    rate(seq)
    code(seq)
    m=add(seq,'media')
    v=add(m,'video')
    a=add(m,'audio')
    add(a,'numOutputChannels',2)
    fmt(add(v,'format'),True)
    fmt(add(a,'format'),False)
    sound=[dict(frame=0,end=N,id='L/R')]
    for k,(src,events) in enumerate([(plate,plan['cuts']),(titles,plan['cards']),(music,sound),(music,sound)]):
        vid=k<2
        kind='video' if vid else 'audio'
        tr=add(v if vid else a,'track')
        for j,r in enumerate(events):
            item=add(tr,'clipitem',id=f'clip-{k}-{j}')
            if not vid:item.set('premiereChannelType','stereo')
            fields(item,name=r['label'] if k==0 else r['id'],enabled='TRUE',duration=N)
            rate(item)
            for tag,t in [('start',r['frame']),('end',r['end']),('in',r['frame']),('out',r['end'])]:add(item,tag,t)
            if vid:fields(item,alphatype='none' if k==0 else 'straight',pixelaspectratio='square',anamorphic='FALSE')
            f=add(item,'file',id=f'file-{min(2,k)}')
            if j==0 and k!=3:
                fields(f,name=src.name,pathurl=src.resolve().as_uri().replace('file:///','file://localhost/'),duration=N)
                rate(f)
                code(f)
                fm=add(add(f,'media'),kind)
                fmt(fm,vid)
                if not vid:add(fm,'channelcount',2)
            fields(add(item,'sourcetrack'),mediatype=kind,trackindex=1 if vid else k-1)
            if not vid:
                for chan in [1,2]:
                    fields(add(item,'link'),linkclipref=f'clip-{chan+1}-0',mediatype='audio',trackindex=chan,clipindex=1,groupindex=1)
        fields(tr,enabled='TRUE',locked='FALSE')
        if not vid:add(tr,'outputchannelindex',k-1)
    E.indent(doc)
    with file.open('xb') as stream:
        stream.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n'+E.tostring(doc,encoding='utf8',xml_declaration=False))
    seq=E.parse(file).find('sequence')
    real=seq.findall('./media/*/track')
    require(len(real)==4,'track count')
    for tr,events in zip(real,[plan['cuts'],plan['cards'],sound,sound],strict=True):
        for item,ev in zip(tr.findall('clipitem'),events,strict=True):
            require([int(item.findtext(t)) for t in ('start','end','in','out')]==[ev['frame'],ev['end']]*2,'XML timing')
    links=[unquote(urlparse(q.text).path).lstrip('/') for q in seq.findall('.//pathurl')]
    expected=[p.resolve().as_posix().lstrip('/') for p in [plate,titles,music]]
    require(links==expected and all(p.is_file() for p in [plate,titles,music]),'missing media in XML')
