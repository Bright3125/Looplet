import base64,argparse,json,math,shutil,subprocess,tempfile,zipfile,re
from pathlib import Path
LIMIT=256*1024**2
EXT={'.mp3','.m4a','.ogg','.flac','.aac','.wav'}
STAMP=re.compile(r'\[([0-9]{1,4}):([0-5][0-9])(?:[.:]([0-9]{1,3}))?\]')
def read_lrc(p):
    if p.suffix.lower()!='.lrc' or not p.is_file() or p.stat().st_size>65536:raise ValueError('需使用 64 KiB 以内的 LRC 文件')
    return p.read_text('utf-8-sig').strip()
def check_lrc(s,duration=None):
    if not isinstance(s,str) or not s.strip() or len(s.encode('utf8'))>65536:raise ValueError('字幕为空或过长')
    times=[]
    for line in s.splitlines():
        line=line.strip()
        if not line or re.fullmatch(r'\[[a-zA-Z]+:.*\]',line):continue
        stamps=[]
        while m:=STAMP.match(line):
            a,b,c=m.groups()
            stamps.append(int(a)*60+int(b)+int((c or '').ljust(3,'0'))/1000)
            line=line[m.end():].strip()
        if not stamps:raise ValueError('字幕缺少有效时间戳，应使用 [00:01.20]文字')
        if line:times+=stamps
    if not times or len(times)>2000 or (duration is not None and max(times)>=duration):raise ValueError('字幕须有 1 至 2000 个有效时间点且在全曲时长内')
def artwork(data):
    if len(data)>98304:raise ValueError('请将封面缩小到 96 KiB 以内')
    if data.startswith(b'\xff\xd8\xff'):kind='jpeg'
    elif data.startswith(b'\x89PNG\r\n\x1a\n'):kind='png'
    else:raise ValueError('封面需为 JPEG 或 PNG')
    return 'data:image/'+kind+';base64,'+base64.b64encode(data).decode()
def validate(t):
    for k in ('artist','album'):
        if k in t and (not isinstance(t[k],str) or len(t[k].encode('utf-16-le'))>320):raise ValueError('歌手或专辑字段过长')
    if 'cover' in t:
        c=t['cover']
        if not isinstance(c,str) or artwork(base64.b64decode(c.split(',',1)[-1],validate=True))!=c:raise ValueError('封面无效')
    if 'guide' in t:
        g=t['guide']
        if not isinstance(g,list) or not 1<=len(g)<=18000 or any(type(x) not in (float,int) or not 0<=x<=1500 for x in g):raise ValueError('参考音高无效')
    if 'lrc' in t:check_lrc(t['lrc'])
    if not isinstance(t.get('group',''),str) or len(t.get('group','').encode('utf-16-le'))>96:raise ValueError('合集名过长')

    a,b=t.get('start',0),t.get('end')
    if not isinstance(t['title'],str) or not t['title'].strip() or len(t['title'].encode('utf-16-le'))>320: raise ValueError('标题无效')
    if type(a) not in (int,float) or not math.isfinite(a) or a<0 or (b is not None and (type(b) not in (int,float) or not math.isfinite(b) or b-a<.1)): raise ValueError('时间无效')
def check(out):
    with zipfile.ZipFile(out) as z:
        files=z.infolist()
        if not 2<=len(files)<=101 or any(i.compress_type or i.flag_bits&1 or not i.file_size for i in files) or sum(i.file_size for i in files)>LIMIT: raise ValueError('仅支持未压缩的标准Looplet 包，最多 100 首、256 MiB')
        if z.getinfo('manifest.json').file_size>4194304: raise ValueError('清单过大')
        m=json.loads(z.read('manifest.json'))
        if m['format']!='shiduan/1' or z.namelist()!=[t['file'] for t in m['tracks']]+['manifest.json']: raise ValueError('清单不匹配')
        for i,t in enumerate(m['tracks'],1):
            validate(t)
            if t['file']!='audio/%03d'%i+Path(t['file']).suffix or Path(t['file']).suffix not in EXT: raise ValueError('文件名错误')
        if z.testzip(): raise ValueError('文件损坏')
        print('OK',len(files)-1,'tracks,',sum('lrc' in t for t in m['tracks']),'with LRC',out)
def pack(source,out):
    rows=json.loads(source.read_text(encoding='utf-8-sig'))
    if not isinstance(rows,list) or not 1<=len(rows)<=100: raise ValueError('需提供 1 到 100 首')
    with tempfile.TemporaryDirectory() as tmp:
        items=[]
        temp=Path(tmp)/'music.zip'
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_STORED) as z:
            for i,r in enumerate(rows,1):
                p=(source.parent/r['file']).resolve(strict=True)
                if not p.is_file(): raise ValueError('需要本地媒体文件')
                t=dict(title=r.get('title',p.stem),start=r.get('start',0),end=r.get('end'))
                for k in ('artist','album','guide'):
                    if k in r:t[k]=r[k]
                if r.get('cover'):
                    pic=source.parent/r['cover']
                    if pic.suffix.lower() not in ('.jpg','.jpeg','.png') or pic.stat().st_size>98304:raise ValueError('封面需为 96 KiB 内的 JPG 或 PNG')
                    t['cover']=artwork(pic.read_bytes())
                if r.get('group'):t['group']=r['group'].strip()
                side=p.with_suffix('.lrc')
                if 'lrc' in r:t['lrc']=r['lrc']
                elif r.get('lyrics'):t['lrc']=read_lrc(source.parent/r['lyrics'])
                elif side.is_file():t['lrc']=read_lrc(side)
                validate(t)
                if p.suffix.lower() not in EXT:
                    if p.suffix.lower() not in ('.mp4','.mkv','.webm','.mov','.avi','.flv','.m4v','.ts','.opus','.wma'): raise ValueError('不支持的格式')
                    dst=Path(tmp)/('%03d.m4a'%i)
                    subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe','-i',str(p),'-map','0:a:0','-vn','-c:a','aac','-b:a','192k',str(dst)],check=True)
                    p=dst
                if shutil.which('ffprobe'):
                    duration=float(subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file,pipe','-select_streams','a:0','-show_entries','stream=codec_type:format=duration','-of','csv=p=0',str(p)]).decode().strip().splitlines()[-1])
                    if 'lrc' in t:check_lrc(t['lrc'],duration)
                    if t['start']>=duration or (t['end'] is not None and t['end']>duration): raise ValueError('超出时长 '+t['title'])
                t['file']='audio/%03d'%i+p.suffix.lower()
                if z.fp.tell()+p.stat().st_size>LIMIT: raise ValueError('超出容量')
                z.write(p,t['file']);items.append(t)
            z.writestr('manifest.json',json.dumps(dict(format='shiduan/1',tracks=items),ensure_ascii=False,allow_nan=False).encode())
        check(temp)
        with temp.open('rb') as src,out.open('xb') as dst: shutil.copyfileobj(src,dst)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true')
    parser.add_argument('source',type=Path)
    parser.add_argument('out',type=Path,nargs='?',default=Path('Looplet-Music.zip'))
    a=parser.parse_args()
    if a.check: check(a.source)
    else: pack(a.source,a.out)
