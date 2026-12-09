"""Decision boundaries, record integrity and isolated account reporting."""
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from backend import accounts, analysis, database, mail, reporting
from backend.recommend import recommend_rates
from backend.validation import ai_dataset_checks

class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(); self.patch=patch.object(database,'DB_PATH',Path(self.temp.name)/'test.sqlite3'); self.patch.start()
        database.initialize(); self.db=database.connect()
        self.rates=[dict(r) for r in self.db.execute('SELECT * FROM rates ORDER BY id')]
        self.account={'name':'Тест','email':'one@fitsana.test','phone':'70000000000','role':accounts.ROLES[0],
                      'password':'Test-Password-2026','repeat':'Test-Password-2026','agree':True}
        with self.db: accounts.create_account(self.db,self.account)

    def tearDown(self):
        self.db.close(); self.patch.stop(); self.temp.cleanup()

    def test_three_datasets_have_independent_expected_results(self):
        rows=ai_dataset_checks(self.rates)
        self.assertEqual([(r['actual_status'],r['actual_plan']) for r in rows],
                         [('recommended','Премиум'),('no_plans',None),('recommended','Жеке 2')])
        self.assertTrue(all(r['passed'] for r in rows))
        expensive=[dict(r,price=50000) for r in self.rates]
        self.assertTrue(all(r['passed'] for r in ai_dataset_checks(expensive)))

    def test_ai_budget_ambiguity_negation_and_input_boundaries(self):
        cases=[('Маған жеке бапкер керек',29999,'over_budget',None),
               ('Маған жеке бапкер керек',30000,'recommended','Премиум'),
               ('Өз бетімше жаттығамын',20000,'recommended','Стандарт'),
               ('Маған тренер керек емес',30000,'recommended','Стандарт'),
               ('Салмақ тастағым келеді',30000,'clarify',None),
               ('Өз бетімше жаттығамын',0,'over_budget',None)]
        for goal,budget,status,name in cases:
            with self.subTest(goal=goal,budget=budget):
                result=recommend_rates(self.rates,goal,budget)
                self.assertEqual(result['status'],status)
                self.assertEqual(result['plan']['name'] if result['plan'] else None,name)
        for budget in ('-1','2.5','abc',10**12):
            with self.assertRaises(ValueError): recommend_rates(self.rates,'Тренер қажет',budget)
        for goal in ('','x'*501):
            with self.assertRaises(ValueError): recommend_rates(self.rates,goal,30000)

    def test_weighted_scores_and_equal_values(self):
        scores=analysis.compare(self.rates,[50,20,30]); self.assertEqual([s for _,s in scores],[70,50])
        self.assertEqual(analysis.compare(self.rates,[0,0,100])[0][0]['name'],'Премиум')
        self.assertEqual([s for _,s in analysis.compare(self.rates,[0,100,0])],[100,100])
        for weights in ([0,0,0],[-1,1,1],[1,1]):
            with self.assertRaises(ValueError): analysis.compare(self.rates,weights)

    def test_client_dates_and_historical_price(self):
        old=dict(database.must_row(self.db,'clients',1))
        with self.db: database.save_rate(self.db,dict(self.rates[0],price=19000))
        with self.db: database.save_client(self.db,dict(old,rate=old['rate_id']))
        self.assertEqual(database.must_row(self.db,'clients',1)['price'],18000)
        with self.assertRaises(ValueError): database.save_client(self.db,dict(old,rate=1,start='2026-12-20',end='2026-12-01'))
        with self.db: database.renew_client(self.db,1)
        self.assertEqual(database.must_row(self.db,'clients',1)['price'],19000)

    def test_history_account_scope_and_export_escaping(self):
        with self.db:
            accounts.create_account(self.db,dict(self.account,email='two@fitsana.test'))
            reporting.record(self.db,1,'ai','=HYPERLINK("test")','<script>alert(1)</script>')
            reporting.record(self.db,2,'ai','PRIVATE_OTHER_ACCOUNT')
        self.assertEqual(len(reporting.history(self.db,1)),1)
        for fmt in ('html','csv'):
            _,content,_=reporting.export_report(self.db,1,fmt); text=content.decode('utf-8-sig')
            self.assertNotIn('PRIVATE_OTHER_ACCOUNT',text)
            if fmt=='html': self.assertNotIn('<script>',text); self.assertIn('&lt;script&gt;',text)
            else: self.assertIn("'=HYPERLINK",text)

    def test_reset_attempts_persist_and_success_invalidates_old_password(self):
        with patch('backend.accounts.send_code') as send:
            with self.db: accounts.request_reset(self.db,{'email':self.account['email']})
            code=send.call_args.args[1]
        data=dict(self.account,code='not-a-code',password='New-Password-2026',repeat='New-Password-2026')
        with self.db: accepted=accounts.reset_password(self.db,data)
        self.assertFalse(accepted); self.assertEqual(self.db.execute('SELECT remaining FROM resets').fetchone()[0],4)
        with self.db: self.assertTrue(accounts.reset_password(self.db,dict(data,code=code)))
        self.assertEqual(accounts.login(self.db,data)['generation'],1)
        with self.assertRaises(ValueError): accounts.login(self.db,self.account)

    def test_demo_mail_attachment_is_local_and_header_injection_rejected(self):
        with patch.object(mail,'config',return_value={'mode':'demo'}), patch.dict('os.environ',{'FITCENTER_OUTBOX':self.temp.name}):
            with self.db: reporting.email_report(self.db,1,'review@fitsana.test','html')
        files=list(Path(self.temp.name).glob('*.eml')); self.assertEqual(len(files),1)
        self.assertIn(b'Content-Disposition: attachment',files[0].read_bytes())
        with self.assertRaises(ValueError): reporting.email_report(self.db,1,'x@example.com\r\nBcc: other@example.com')

if __name__=='__main__': unittest.main()
