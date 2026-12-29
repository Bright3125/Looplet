from pathlib import Path
import subprocess,argparse,json,re,unicodedata,tempfile,zlib,os,shutil,sys
from urllib.parse import quote
from pack import pack,EXT,validate
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())
def seconds(s):
    if not s:return None
    n=0
    for part in s.split(':'):n=n*60+float(part)
    return n
def main():
    p=argparse.ArgumentParser()
    p.add_argument('list',type=Path)
    p.add_argument('--media',type=Path,action='append',default=[])
    p.add_argument('--local-only',action='store_true',help='only use specified folders and media/')
    p.add_argument('--group',default='')
    p.add_argument('--require-lrc',action='store_true')
    p.add_argument('--prepare',type=Path,help='export matched local audio to a new folder for offline transcription only')
    a=p.parse_args()
    if a.prepare:a.prepare.mkdir(parents=True,exist_ok=False)
    tools=Path.home()/'.dsh/tools/ffmpeg/bin'
    if not shutil.which('ffmpeg') and (tools/'ffmpeg.exe').is_file():os.environ['PATH']+=os.pathsep+str(tools)
    roots=[Path('media'),*a.media]
    lib=Path.home()/'Music/Shiduan'
    if not a.local_only:roots.append(lib)
    entries={}
    for root in roots:
        if not root.is_dir():continue
        for f in root.rglob('*'):
            if f.suffix.lower() in EXT|set('.mp4 .mkv .webm .mov .avi .flv .m4v .ts .opus .wma'.split()) and f.is_file() and f.resolve().is_relative_to(root.resolve()):
                entries[f.resolve()]=(f.stem,f.resolve())
    old=lib/'library.path'
    if not a.local_only and old.is_file():
        d=Path(old.read_text(encoding='utf-8-sig').strip())
        if (d/'transfer.bin').is_file() and (d/'transfer.json').is_file():
            for i,r in enumerate(json.loads((d/'transfer.json').read_bytes())):
                entries[i]=(r['title'],(d,r))
    meta=Path('metadata.json')
    info=json.loads(meta.read_text('utf-8-sig')) if meta.is_file() else {}
    rows=[];missing=[];seen=set()
    with tempfile.TemporaryDirectory() as td:
        for line in a.list.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip() or line.startswith('#'):continue
            fields=[x.strip() for x in line.split('|')]
            if len(fields)>5:raise ValueError('每行最多五列')
            title,start,end,alias,group=fields+['']*(5-len(fields))
            t=dict(title=title,start=seconds(start) or 0,end=seconds(end))
            t["group"]=group or a.group
            details=info.get(title,{})
            for k in ('artist','album'):
                if details.get(k):t[k]=details[k]
            validate(t)
            if details.get('cover'):
                pic=Path(details['cover']).resolve(strict=True)
                if not pic.is_relative_to(Path('covers').resolve()):raise ValueError('请将封面放在 covers/ 目录')
                t['cover']=str(pic)
            q=norm(alias or title)
            if not q:raise ValueError('请提供有效标题')
            if (q,t['start'],t['end']) in seen:continue
            seen.add((q,t['start'],t['end']))
            hits=[v for name,v in entries.values() if norm(name)==q]
            if len(hits)!=1:
                missing.append([title,'同名多个版本' if hits else '未匹配','https://search.bilibili.com/all?keyword='+quote(title,safe='')])
                continue
            f=hits[0]
            if isinstance(f,tuple):
                d,r=f
                assert 0<r['size']<=256*1024**2 and r['offset']>=0
                with (d/'transfer.bin').open('rb') as stream:
                    stream.seek(r['offset']);data=stream.read(r['size'])
                if len(data)!=r['size'] or zlib.crc32(data)!=r['crc']:raise ValueError('曲库校验失败')
                f=Path(td)/f'{len(rows)}.mp3';f.write_bytes(data)
            if a.prepare:
                target=a.prepare/('%03d.wav'%(len(rows)+1))
                subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe','-i',str(f),'-map','0:a:0','-ac','1','-ar','16000',str(target)],check=True)
            else:
                side=Path('lyrics')/(title+'.lrc')
                if side.parent==Path('lyrics') and side.is_file() and side.resolve().parent==Path('lyrics').resolve():t['lyrics']=str(side.resolve())
                elif a.require_lrc and not f.with_suffix('.lrc').is_file():raise ValueError('缺少字幕 '+title)
            rows.append(dict(t,file=str(f)))
        if missing:
            Path('missing.json').write_text(json.dumps(missing,ensure_ascii=False,indent=2),encoding='utf8')
            print('Missing or ambiguous:',len(missing),'see missing.json')
        if a.prepare:
            (a.prepare/'titles.json').write_text(json.dumps([r['title'] for r in rows],ensure_ascii=False),encoding='utf8')
            print('Prepared',len(rows),'files, no ZIP created')
            return
        if rows:
            src=Path(td)/'input.json'
            src.write_text(json.dumps(rows),encoding='utf8')
            pack(src,Path('Looplet-Music.zip'))
        else:sys.exit('No matches, no ZIP created')
if __name__=='__main__':main()
