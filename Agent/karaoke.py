"""Local Demucs adapter. Supply existing stems or run with locally installed weights."""
import argparse, json, tempfile, subprocess, sys
from pathlib import Path
from pack import pack

def guide(raw):
    import numpy as np
    v=np.frombuffer(raw,dtype='<f4')
    result=[]
    for pos in range(0,len(v),800):
        s=v[pos:pos+640]
        if len(s)<640 or np.mean(s*s)<0.0001:
            result.append(0)
            continue
        s=s-s.mean()
        corr=np.correlate(s,s,'full')[639:]
        peaks=[i for i in range(8,110) if corr[i]>corr[i-1] and corr[i]>=corr[i+1]]
        if not peaks or corr[0]<=0:
            result.append(0)
            continue
        best=max(peaks,key=corr.__getitem__)
        result.append(round(8000/best,2) if corr[best]/corr[0]>.48 else 0)
    if not any(result):raise ValueError('未找到可测量的参考人声')
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path,help='local audio or a directory with vocals.wav and no_vocals.wav')
    p.add_argument('--title',required=True)
    p.add_argument('--lrc',type=Path)
    p.add_argument('--weights',type=Path,help='local Demucs model repository including model YAML and weights')
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        folder=a.source
        if not folder.is_dir():
            if not a.weights or not a.weights.is_dir():p.error('需要已安装的 Demucs 和本地模型目录 --weights，或直接传入双轨文件夹')
            subprocess.run([sys.executable,'-m','demucs','--repo',str(a.weights.resolve()),'-n','htdemucs','--two-stems','vocals','-o',td,str(a.source.resolve())],check=True)
            folder=tmp/'htdemucs'/a.source.stem
        raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(folder/'vocals.wav'),'-ar','8000','-ac','1','-f','f32le','-'])
        backing=tmp/'backing.m4a'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(folder/'no_vocals.wav'),'-c:a','aac','-b:a','192k',str(backing)],check=True)
        row=dict(title=a.title+' · 伴奏',file=str(backing),guide=guide(raw),group='跟唱练习')
        if a.lrc:row['lyrics']=str(a.lrc.resolve())
        target=tmp/'input.json'
        target.write_text(json.dumps([row]),'utf8')
        pack(target,Path('Looplet-Karaoke.zip'))
if __name__=='__main__':main()
