"""Read-only public website. Club management lives in the PySide6 app."""
import argparse
import json
import mimetypes
import sqlite3
import threading
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from backend import database
from backend.recommend import recommend_rates
from frontend import storefront

ROOT=Path(__file__).resolve().parent
PRIVATE_PAGES={'login','register','forgot','reset','clients','add','edit','calendar','history',
    'reports','report-preview','export','profile','profile-edit','password','statistics','compare','admin'}

def public_rates():
    with closing(sqlite3.connect(database.DB_PATH.resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as db:
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        return [dict(r) for r in db.execute('SELECT id,name,description,price,days,coaching FROM rates ORDER BY id')]

class Handler(BaseHTTPRequestHandler):
    def reply(self,data,mime='text/html; charset=utf-8',status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers()
        try:self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError):pass

    def do_GET(self):
        key=urlsplit(self.path).path.strip('/')
        if key.startswith('static/'):
            if key not in {'static/Inter.woff2','static/gym-hero.jpg','static/storefront.css','static/storefront.js'}:
                return self.send_error(404)
            p=ROOT/'frontend'/key
            return self.reply(p.read_bytes(),mimetypes.guess_type(str(p))[0] or 'application/octet-stream')
        if key=='favicon.ico':return self.reply(b'',status=204)
        if key in PRIVATE_PAGES:return self.send_error(403,'Management is available only in the desktop application.')
        if key not in {'','home','rates','ai','api/rates'}:return self.send_error(404)
        try:rates=public_rates()
        except sqlite3.Error:return self.send_error(503,'Please refresh the page.')
        if key=='api/rates':return self.reply(json.dumps(rates,ensure_ascii=False).encode(),'application/json; charset=utf-8')
        self.reply(storefront.render(rates,page=key).encode())

    def do_POST(self):
        # Reject every management action, even with a previously authenticated cookie.
        if urlsplit(self.path).path!='/action/ai':
            return self.send_error(403,'Management is available only in the desktop application.')
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=16000:return self.send_error(413)
            values={k:v[-1] for k,v in parse_qs(self.rfile.read(size).decode(),keep_blank_values=True,max_num_fields=8).items()}
        except (ValueError,UnicodeError):return self.send_error(400)
        try:rates=public_rates()
        except sqlite3.Error:return self.send_error(503,'Please retry.')
        try:answer=recommend_rates(rates,values.get('goal',''),values.get('budget',''))
        except ValueError as exc:
            return self.reply(storefront.render(rates,values=values,error=str(exc),page='ai').encode(),status=422)
        # Recommendation is a calculation only: no database writes, account or history.
        self.reply(storefront.render(rates,values=values,answer=answer,page='ai').encode())

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args();database.initialize()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        address=f'http://127.0.0.1:{server.server_port}/'
        print('FitSana AI:',address,flush=True)
        if not args.no_browser:threading.Timer(.45,webbrowser.open,args=(address,)).start()
        try:server.serve_forever()
        except KeyboardInterrupt:pass
