"""Compare local, user-provided LRC candidates. No network calls."""
import argparse, re, statistics, unicodedata
from pathlib import Path
from difflib import SequenceMatcher
from pack import STAMP, read_lrc, check_lrc

def timeline(path):
    text=read_lrc(path)
    check_lrc(text)
    offset=re.search(r'^\[offset:([+-]?\d+)\]$',text,re.M|re.I)
    offset=int(offset[1])/1000 if offset else 0
    result=[]
    for line in text.splitlines():
        line=line.strip()
        times=[]
        while m:=STAMP.match(line):
            a,b,c=m.groups()
            times.append(int(a)*60+int(b)+int((c or '').ljust(3,'0'))/1000-offset)
            line=line[m.end():].strip()
        key=''.join(c for c in unicodedata.normalize('NFKC',line).casefold() if c.isalnum())
        if key:result.extend((t,key) for t in times)
    return sorted(result)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path)
    p.add_argument('other',type=Path,nargs='+')
    args=p.parse_args()
    a=timeline(args.base)
    for path in args.other:
        b=timeline(path)
        cmp=SequenceMatcher(None,[x[1] for x in a],[x[1] for x in b],autojunk=False)
        shifts=[b[j+k][0]-a[i+k][0] for i,j,n in cmp.get_matching_blocks() for k in range(n)]
        print(path.name,'similarity',round(cmp.ratio(),3),'matched',len(shifts))
        if shifts:
            mid=statistics.median(shifts)
            print('candidate minus base (s)',round(mid,3),'max deviation (s)',round(max(abs(s-mid) for s in shifts),3))
        for op,i,e,j,f in cmp.get_opcodes():
            if op!='equal': print(op,'base',i,e,'candidate',j,f,'(zero-based, end excluded)')
if __name__=='__main__':main()
