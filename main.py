"""Run with python main.py. Only the local computer can reach the app."""
import argparse
import mimetypes
import secrets
import sqlite3
import threading
import webbrowser
from contextlib import closing
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from backend.database import connect, initialize, must_row, renew_client, save_client, save_rate
from backend import accounts, reporting
from backend.recommend import recommend_rates
from frontend import pages
from frontend.layout import url
from frontend.views import TITLES, View

ROOT = Path(__file__).resolve().parent
SESSIONS = {}
COOKIE='fitsana_session'
PUBLIC_ACTIONS={'register','login','forgot','reset','ai'}


def params(text):
    return {k:v[-1] for k,v in parse_qs(text,keep_blank_values=True,max_num_fields=32).items()}


class Handler(BaseHTTPRequestHandler):
    def session(self):
        cookies=SimpleCookie()
        try:cookies.load(self.headers.get('Cookie',''))
        except CookieError:pass
        sid=cookies[COOKIE].value if COOKIE in cookies else None
        if sid not in SESSIONS:
            sid=secrets.token_urlsafe(28)
            SESSIONS[sid]={'token':secrets.token_urlsafe(28)}
        self.sid=sid
        return SESSIONS[sid]

    def reply(self, data, mime='text/html; charset=utf-8', status=200, location=None, attachment=None):
        self.send_response(status)
        if location:self.send_header('Location',location)
        if attachment:
            self.send_header('Content-Disposition', f'attachment; filename="{attachment}"')
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        if hasattr(self,'sid'):self.send_header('Set-Cookie',f'{COOKIE}={self.sid}; Path=/; HttpOnly; SameSite=Strict')
        self.end_headers()
        self.wfile.write(data)

    def rotate_session(self, prior):
        SESSIONS.pop(self.sid,None)
        self.sid=secrets.token_urlsafe(28)
        prior['token']=secrets.token_urlsafe(28)
        SESSIONS[self.sid]=prior

    def user(self,db,session):
        if 'uid' not in session:return None
        row=db.execute('SELECT * FROM accounts WHERE id=?',(session['uid'],)).fetchone()
        if row is not None and row['generation']==session.get('generation'):
            return row
        session.pop('uid',None)
        session.pop('generation',None)
        return None

    def screen(self,key,db,session,user,q,form=None,error=''):
        if key in pages.TITLES:
            return pages.render(key,db,session,user,q,form,error)
        return View(db,key,q,session,form,error).render()

    def do_GET(self):
        address=urlsplit(self.path)
        key=address.path.strip('/') or 'home'
        if key.startswith('static/'):
            if key not in ('static/Inter.woff2','static/ui.js','static/assistant.js','static/style.css','static/mobile.css','static/webextras.css','static/gym-hero.jpg'):
                return self.send_error(404)
            p=ROOT/'frontend'/key
            return self.reply(p.read_bytes(),mimetypes.guess_type(str(p))[0] or 'application/octet-stream')
        if key=='favicon.ico':return self.reply(b'',status=204)
        if key not in TITLES and key not in pages.TITLES and key not in {'export','report-preview'}:
            return self.send_error(404)
        session=self.session()
        with closing(connect()) as db:
            user=self.user(db,session)
            if key not in pages.PUBLIC and not user:
                if key in TITLES or key in pages.TITLES:
                    try:
                        query = urlencode(params(address.query))
                        session['after_login'] = '/'+key+('?' + query if query else '')
                    except ValueError:
                        return self.send_error(400)
                return self.reply(b'',status=303,location='/login')
            try:q=params(address.query)
            except ValueError:return self.send_error(400)
            if key in {'export','report-preview'}:
                fmt = q.get('format','html') if key=='export' else 'html'
                try:
                    filename, contents, mime = reporting.export_report(db, user['id'], fmt)
                except ValueError:
                    return self.send_error(400, 'Unsupported report format.')
                if key=='export':
                    with db:
                        reporting.record(db,user['id'],'report','Есеп жүктелді',fmt.upper())
                else:
                    contents = pages.report_preview(contents)
                return self.reply(contents, mime, attachment=filename if key=='export' else None)
            page=self.screen(key,db,session,user,q)
        self.reply(page.encode())

    def do_POST(self):
        session=self.session()
        try:size=int(self.headers.get('Content-Length',0))
        except ValueError:return self.send_error(400)
        if not 0<size<=16000:return self.send_error(413)
        try:data=params(self.rfile.read(size).decode())
        except (UnicodeError,ValueError):return self.send_error(400)
        if not secrets.compare_digest(data.get('csrf','').encode(),session['token'].encode()):
            return self.send_error(403,'Reopen the form and retry.')
        if not self.path.startswith('/action/'):return self.send_error(404)
        op=self.path.removeprefix('/action/')
        target='/home'
        with closing(connect()) as db:
            try:
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    user=self.user(db,session)
                    if op not in PUBLIC_ACTIONS and not user:
                        return self.reply(b'',status=303,location='/login')
                    if op=='ai':
                        goal = data.get('goal','').strip()
                        if len(goal)>500:
                            raise ValueError('Мақсатты 500 таңбадан асырмай жазыңыз.')
                        budget = data.get('budget','')
                        rates = db.execute('SELECT * FROM rates ORDER BY id').fetchall()
                        answer = recommend_rates(rates, goal, budget)
                        detail = f'{goal} · {budget} ₸'
                        if user:
                            reporting.record(db,user['id'],'ai',detail,answer['message'])
                        session['last_recommendation']={'goal':goal,'budget':budget,'result':answer}
                        target='/ai'
                        notice=''
                    elif op=='send-report':
                        notice = reporting.email_report(db,user['id'],data.get('recipient',''),
                                                        data.get('format','html'))
                        target='/reports'
                    elif op=='client':
                        key=save_client(db,data)
                        target=url('clients',id=key,q=data['name'].strip())
                        notice='Өзгерістер сақталды.' if data.get('id') else 'Клиент сақталды.'
                        reporting.record(db,user['id'],'client',data['name'],notice)
                    elif op in ('renew','delete'):
                        row=must_row(db,'clients',data.get('id'))
                        if op=='renew':
                            renew_client(db,row['id'])
                            target=url('clients',id=row['id'],q=row['name'])
                            notice='Абонемент ұзартылды.'
                        else:
                            db.execute('DELETE FROM clients WHERE id=?',(row['id'],))
                            target='/clients?mode=all';notice='Клиент жойылды.'
                        reporting.record(db,user['id'],'client',row['name'],notice)
                    elif op=='rate':
                        save_rate(db,data)
                        if data.get('id'):
                            pos=db.execute('SELECT count(*) FROM rates WHERE id<=?',(data['id'],)).fetchone()[0]
                        else:pos=db.execute('SELECT count(*) FROM rates').fetchone()[0]
                        target=url('rates',page=(pos+1)//2);notice='Тариф сақталды.'
                        reporting.record(db,user['id'],'rate',data['name'],notice)
                    elif op=='register':
                        accounts.create_account(db,data)
                        target='/login';notice='Тіркелу сәтті аяқталды. Енді кіріңіз.'
                    elif op=='login':
                        user=accounts.login(db,data)
                        session.pop('last_recommendation',None)
                        session.update(uid=user['id'],generation=user['generation'])
                        self.rotate_session(session)
                        target=session.pop('after_login','/home')
                        notice='Жеке кабинетке кірдіңіз.'
                    elif op=='profile':
                        accounts.update_profile(db,user,data)
                        target='/profile';notice='Профиль сақталды.'
                        reporting.record(db,user['id'],'account','Профильді өңдеу',notice)
                    elif op=='password':
                        accounts.change_password(db,user,data)
                        session['generation']=user['generation']+1
                        self.rotate_session(session)
                        target='/profile';notice='Құпиясөз өзгертілді.'
                        reporting.record(db,user['id'],'account','Құпиясөзді жаңарту',notice)
                    elif op=='forgot':
                        accounts.request_reset(db,data)
                        target=url('reset',email=data.get('email','').strip())
                        notice='Мекенжай тіркелген болса, код жіберілді. Код 10 минут жарамды.'
                    elif op=='reset':
                        if not accounts.reset_password(db,data):
                            db.commit()  # Persist the attempt counter on a rejected code.
                            raise ValueError('Код қате немесе оның мерзімі аяқталған.')
                        session.pop('uid',None)
                        session.pop('last_recommendation',None)
                        self.rotate_session(session)
                        target='/login';notice='Жаңа құпиясөз сақталды. Қайта кіріңіз.'
                    elif op=='logout':
                        session.clear()
                        self.rotate_session(session)
                        target='/login';notice='Кабинеттен шықтыңыз.'
                    else:
                        return self.send_error(404)
            except (ValueError,sqlite3.IntegrityError) as exc:
                screens={'client':'edit' if data.get('id') else 'add','rate':'rates','login':'login','register':'register',
                         'forgot':'forgot','reset':'reset','profile':'profile-edit','password':'password',
                         'ai':'ai','send-report':'reports'}
                screen=screens.get(op,'clients')
                q={'id':data.get('id','')}
                if op=='rate':q['edit']=data.get('id') or 'new'
                page=self.screen(screen,db,session,self.user(db,session),q,data,str(exc))
                return self.reply(page.encode(),status=422)
        session['notice']=notice
        self.reply(b'',status=303,location=target)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    initialize()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        address=f'http://127.0.0.1:{server.server_port}/'
        print('FitSana AI:',address,flush=True)
        if not args.no_browser:threading.Timer(.45,webbrowser.open,args=(address,)).start()
        try:server.serve_forever()
        except KeyboardInterrupt:pass
