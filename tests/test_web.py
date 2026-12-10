"""Public catalogue, shared tariff updates and blocked management endpoints."""
import http.client
import json
import sqlite3
import threading
import unittest
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlencode
from backend import database
from main import Handler

class QuietHandler(Handler):
    def log_message(self,*args):pass

class WebTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.patch=patch.object(database,'DB_PATH',Path(self.temp.name)/'web.sqlite3');self.patch.start()
        database.initialize()
        self.server=ThreadingHTTPServer(('127.0.0.1',0),QuietHandler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.patch.stop();self.temp.cleanup()
    def request(self,path,form=None):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=10)
        c.request('POST' if form is not None else 'GET',path,urlencode(form).encode() if form is not None else None,
                  {'Cookie':'fitsana_session=old-admin-session','Content-Type':'application/x-www-form-urlencoded'})
        r=c.getresponse();data=r.read();status=r.status;c.close()
        return status,data.decode('utf-8-sig')
    def test_catalogue_tracks_desktop_additions_and_edits(self):
        with closing(database.connect()) as db,db:
            database.save_rate(db,{'name':'Эконом','description':'Таңғы жаттығу','price':10000,'days':20,'coaching':0})
        status,html=self.request('/rates');self.assertEqual(status,200)
        for text in ('Стандарт','Премиум','Эконом','10 000'):self.assertIn(text,html)
        self.assertNotIn('/action/rate',html);self.assertNotIn('/login',html)
        with closing(database.connect()) as db,db:
            rate=db.execute("SELECT id FROM rates WHERE name='Эконом'").fetchone()[0]
            database.save_rate(db,{'id':rate,'name':'Эконом','description':'Жаңа шарт','price':12000,'days':25,'coaching':1})
        status,body=self.request('/api/rates');self.assertEqual(status,200)
        item=next(r for r in json.loads(body) if r['id']==rate)
        self.assertEqual((item['price'],item['days'],item['coaching']),(12000,25,1))
        self.assertEqual(set(item),{'id','name','description','price','days','coaching'})
    def test_management_and_private_data_are_not_available(self):
        before=database.DB_PATH.read_bytes()
        for route in ('clients','add','edit','calendar','profile','history','reports','export','report-preview','login','register','statistics','admin'):
            with self.subTest(route=route):self.assertEqual(self.request('/'+route)[0],403)
        for op in ('rate','client','delete','renew','register','login','profile','password','forgot','reset','send-report','logout'):
            with self.subTest(op=op):self.assertEqual(self.request('/action/'+op,{'id':'1','name':'Changed'})[0],403)
        self.assertEqual(self.request('/static/../../mail.ini')[0],404)
        self.assertEqual(self.request('/api/clients')[0],404)
        self.assertEqual(database.DB_PATH.read_bytes(),before)
    def test_ai_is_public_and_does_not_write_database(self):
        before=database.DB_PATH.read_bytes()
        status,html=self.request('/action/ai',{'goal':'Маған жеке бапкер керек','budget':'30000'})
        self.assertEqual(status,200);self.assertIn('ЖИ ҰСЫНЫСЫ',html);self.assertIn('Премиум',html)
        self.assertEqual(self.request('/action/ai',{'goal':'','budget':'wrong'})[0],422)
        self.assertEqual(database.DB_PATH.read_bytes(),before)
    def test_empty_catalogue_and_escaped_tariff_text(self):
        with closing(database.connect()) as db,db:
            db.execute('DELETE FROM clients');db.execute('DELETE FROM rates')
        self.assertIn('Тарифтер жақында жарияланады',self.request('/')[1])
        with closing(database.connect()) as db,db:
            database.save_rate(db,{'name':'<script>alert(1)</script>','description':'<img onerror=x>','price':100,'days':1,'coaching':0})
        html=self.request('/')[1]
        self.assertIn('&lt;script&gt;',html);self.assertNotIn('<img onerror=x>',html)

if __name__=='__main__':unittest.main()
