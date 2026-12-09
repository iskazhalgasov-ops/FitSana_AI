"""Real localhost HTTP checks; no external service or mailbox is contacted."""
import http.client
import re
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlencode
from backend import database
from main import Handler, SESSIONS

class QuietHandler(Handler):
    def log_message(self,*args): pass

class WebTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(); self.patch=patch.object(database,'DB_PATH',Path(self.temp.name)/'web.sqlite3'); self.patch.start()
        database.initialize(); SESSIONS.clear(); self.cookie=''
        self.server=ThreadingHTTPServer(('127.0.0.1',0),QuietHandler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(); self.patch.stop(); self.temp.cleanup()

    def request(self,path,form=None):
        connection=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=10)
        headers={'Cookie':self.cookie}
        if form is not None: headers['Content-Type']='application/x-www-form-urlencoded'
        connection.request('POST' if form is not None else 'GET',path,urlencode(form).encode() if form is not None else None,headers)
        response=connection.getresponse(); data=response.read(); status=response.status; location=response.getheader('Location')
        cookie=response.getheader('Set-Cookie')
        if cookie: self.cookie=cookie.split(';')[0]
        connection.close(); return status,data.decode('utf-8-sig'),location

    def token(self,path):
        status,html,_=self.request(path); self.assertEqual(status,200)
        found=re.search(r'name="csrf" value="([^"]+)"',html)
        self.assertIsNotNone(found); return found.group(1)

    def test_register_login_pages_and_authenticated_ai(self):
        token=self.token('/register')
        form={'csrf':token,'name':'Web Test','email':'web@fitsana.test','phone':'70000000000','role':'Әкімші',
              'password':'Web-Test-2026','repeat':'Web-Test-2026','agree':'1'}
        self.assertEqual(self.request('/action/register',form)[0],303)
        token=self.token('/login'); old_cookie=self.cookie
        self.assertEqual(self.request('/action/login',{'csrf':token,'email':form['email'],'password':form['password']})[0],303)
        self.assertNotEqual(old_cookie,self.cookie)
        for page in ('home','clients','rates','ai','history','reports','profile','statistics','compare'):
            with self.subTest(page=page): self.assertEqual(self.request('/'+page)[0],200)
        token=self.token('/ai')
        self.assertEqual(self.request('/action/ai',{'csrf':token,'goal':'Маған жеке бапкер керек','budget':'30000'})[0],303)
        self.assertIn('Премиум',self.request('/ai')[1])
        self.assertIn('Маған жеке бапкер керек',self.request('/history')[1])
        self.assertEqual(self.request('/export?format=csv')[0],200)

    def test_csrf_and_unauthenticated_exports_are_protected(self):
        self.assertEqual(self.request('/action/login',{'email':'x','password':'x','csrf':'bad'})[0],403)
        self.assertEqual(self.request('/export')[2],'/login')
        self.assertEqual(self.request('/static/../../mail.ini')[0],404)

if __name__=='__main__': unittest.main()
