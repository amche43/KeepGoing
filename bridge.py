import secrets,json,time,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
token=secrets.token_hex(12)
tabs={}
commands={}
runs={}
lock=threading.Lock()
class Endpoint(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        self.connection.settimeout(3)
        if self.path!='/sync' or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}' or not secrets.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode()):
            return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<1024:raise ValueError
            d=json.loads(self.rfile.read(n))
            if d.get('type')=='probe':
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.end_headers()
                self.wfile.write(b'{"ready":true}')
                return
            k=d['key']
            if not isinstance(k,str) or len(k)!=36 or d['mode'] not in ('running','paused','idle'):raise ValueError
            with lock:
                run=int(d.get('run',0))
                if runs.get(k)!=run:commands.pop(k,None)
                runs[k]=run
                tabs[k]=(time.monotonic(),str(d['label'])[:24],str(d['state'])[:44],int(d['count']),d['mode'])
                cmd,expires=commands.pop(k,('',0))
        except Exception:return self.send_error(400)
        body=json.dumps(dict(cmd=cmd if expires>time.monotonic() else '')).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
def serve():
    server=ThreadingHTTPServer(('127.0.0.1',0),Endpoint)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server

