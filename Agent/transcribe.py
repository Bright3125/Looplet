"""Produce draft LRC files from prepared local audio. No network or automatic model download."""
from pathlib import Path
import argparse,json,os,wave
from pack import check_lrc
os.environ['HF_HUB_OFFLINE']='1'

def main():
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--model',default='small',help='cached faster-whisper model or local directory')
    p.add_argument('--language',default=None,help='optional language code, e.g. zh')
    p.add_argument('--out',type=Path,default=Path('drafts'))
    a=p.parse_args()
    from faster_whisper import WhisperModel
    titles=json.loads((a.folder/'titles.json').read_text('utf8'))
    model=WhisperModel(a.model,device='cpu',compute_type='int8',local_files_only=True)
    a.out.mkdir(exist_ok=True,parents=True)
    for i,title in enumerate(titles,1):
        wav=a.folder/f'{i:03d}.wav'
        with wave.open(str(wav)) as w:seconds=w.getnframes()/w.getframerate()
        parts,_=model.transcribe(str(wav),language=a.language,beam_size=3,word_timestamps=True,
                                 condition_on_previous_text=False,vad_filter=True)
        rows=[]
        for s in parts:
            text=' '.join(s.text.split())
            if not text or s.no_speech_prob>.65 or s.avg_logprob < -1:continue
            t=max(0,int(100*(s.words[0].start if s.words else s.start)))
            if t/100>=seconds:continue
            rows.append(f'[{t//6000:02d}:{t//100%60:02d}.{t%100:02d}]{text}')
        if not rows:
            print(i,'no reliable segments')
            continue
        data='\n'.join(rows)
        check_lrc(data,seconds)
        with (a.out/f'{i:03d}.lrc').open('x',encoding='utf8') as out:out.write(data+'\n')
        print(i,'draft segments',len(rows))
if __name__=='__main__':main()
