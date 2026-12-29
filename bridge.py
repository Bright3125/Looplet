import argparse,ipaddress,secrets,shutil,socket,subprocess,webbrowser,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import quote
base=Path(__file__).resolve().parent
def convert(src):
    src=Path(src).resolve(strict=True)
    if src.suffix.lower()=='.zip':
        import zipfile
        with zipfile.ZipFile(src) as z:
            if 'manifest.json' not in z.namelist() or src.stat().st_size>256*1024**2+65536: raise ValueError('请选择Looplet音乐包')
        return src
    folder=base/'Audio'
    folder.mkdir(exist_ok=True)
    target=folder/(src.stem+'-'+secrets.token_hex(3)+'.m4a')
    ff=shutil.which('ffmpeg') or str(base/'ffmpeg.exe')
    subprocess.run([ff,'-nostdin','-n','-loglevel','error','-i',str(src),'-map','0:a:0','-vn','-c:a','aac','-b:a','192k','-movflags','+faststart',str(target)],check=True)
    return target
def handler(file,key):
    class Request(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            if self.path=='/':
                path=base/'index.html'
            elif file and self.path=='/get/'+key:
                path=file
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header('Content-Type',('application/zip' if path.suffix.lower()=='.zip' else 'audio/mp4') if path==file else 'text/html; charset=utf-8')
            self.send_header('Content-Length',str(path.stat().st_size))
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            if path==file:
                self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(path.name))
                self.send_header('X-Filename',quote(path.name))
            self.end_headers()
            with path.open('rb') as stream: shutil.copyfileobj(stream,self.wfile)
    return Request
def show_qr(link):
    import json
    node=shutil.which('node')
    if not node: return
    module=Path(node).parent/'node_modules/npm/node_modules/qrcode-terminal/vendor/QRCode'
    if not module.exists(): return
    code="const QR=require(process.argv[1]);let q=new QR(-1,0);q.addData(process.argv[2]);q.make();console.log(JSON.stringify(q.modules))"
    matrix=json.loads(subprocess.check_output([node,'-e',code,str(module),link]))
    size=len(matrix)+8
    import tkinter as tk
    w=tk.Tk()
    w.title('Looplet · 同一 Wi-Fi 扫码试用')
    c=tk.Canvas(w,width=size*8,height=size*8,bg='white',highlightthickness=0)
    c.pack()
    for y,row in enumerate(matrix,4):
        for x,dark in enumerate(row,4):
            if dark:c.create_rectangle(x*8,y*8,x*8+8,y*8+8,fill='black',outline='')
    tk.Label(w,text='请用手机浏览器扫码，关闭此窗口将停止分享').pack(pady=10)
    w.after(900000,w.destroy)
    w.mainloop()
    return True

def serve(file,host):
    ips=[a for a in socket.gethostbyname_ex(socket.gethostname())[2] if any(ipaddress.ip_address(a) in ipaddress.ip_network(n) for n in ['192.168.0.0/16','10.0.0.0/8','172.16.0.0/12'])]
    if not host and not ips: raise SystemExit('未找到局域网地址，请用 --host 指定本机 Wi-Fi IPv4 地址。')
    host=host or ips[0]
    key=secrets.token_hex(12)
    with ThreadingHTTPServer((host,8765),handler(file,key)) as server:
        print('仅在可信 Wi-Fi 使用。手机浏览器打开以下地址，15 分钟后关闭分享，按 Ctrl+C 可提前结束。')
        link='http://'+host+':8765/'+('#'+key if file else '')
        print(link,flush=True)
        if getattr(args,'qr',False):
            import threading
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                if show_qr(link) is True: return
            except Exception as error: print(error)
            finally: server.shutdown()
        server.timeout=1
        deadline=time.monotonic()+900
        while time.monotonic()<deadline: server.handle_request()
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',nargs='?')
    p.add_argument('--search')
    p.add_argument('--share',action='store_true')
    p.add_argument('--host')
    p.add_argument('--qr',action='store_true')
    args=p.parse_args()
    if args.search: webbrowser.open('https://search.bilibili.com/all?keyword='+quote(args.search))
    file=convert(args.source) if args.source else None
    if file: print(file)
    if args.share: serve(file,args.host)
    elif not file and not args.search: p.print_help()
