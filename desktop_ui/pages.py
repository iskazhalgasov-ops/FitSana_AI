"""Native Qt pages backed by the same services as the website."""
from datetime import date, timedelta
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QMessageBox, QPlainTextEdit, QProgressBar, QTextBrowser, QVBoxLayout
from backend import accounts, analysis, database, mail, reporting
from backend.recommend import recommend_rates
from backend.validation import ai_dataset_checks
from .widgets import FormDialog, button, calendar, card, choice, entry, fill_table, integer, label, selected_record, table

def money(value):
    return f'{value:,}'.replace(',', ' ') + ' ₸'

class Pages:
    def rates(self):
        return [dict(row) for row in self.db.execute('SELECT * FROM rates ORDER BY id')]

    def record(self, kind, detail, result=''):
        reporting.record(self.db, self.user['id'], kind, detail, result)

    def metrics(self, body):
        stats = analysis.statistics(self.db); strip = QHBoxLayout()
        values = [('Клиенттер', sum(r['total'] for r in stats)), ('Белсенді', sum(r['active'] for r in stats)),
                  ('Шарттардың сомасы', money(sum(r['amount'] for r in stats)))]
        for title, value in values:
            panel, inner = card(); inner.addWidget(label(title, 'muted')); inner.addWidget(label(str(value), 'metric')); strip.addWidget(panel)
        body.addLayout(strip); return stats

    def page_clients(self, body):
        self.metrics(body); filters = QHBoxLayout()
        self.client_search = entry('client_search'); self.client_search.setPlaceholderText('Аты-жөні бойынша іздеу')
        self.client_rate = choice('client_rate', [('Барлық тарифтер', '')] + [(r['name'], r['id']) for r in self.rates()])
        self.client_status = choice('client_status', [('Барлық күйлер', '')]+[(s,s) for s in (database.ACTIVE,database.EXPIRED)])
        for widget in (self.client_search,self.client_rate,self.client_status): filters.addWidget(widget)
        body.addLayout(filters)
        self.clients_table = table('clients', ['№','Аты-жөні','Тариф','Басталуы','Аяқталуы','Күйі']); body.addWidget(self.clients_table,1)
        self.client_count = label('', 'muted'); body.addWidget(self.client_count)
        actions = QHBoxLayout()
        actions.addWidget(button('Клиент қосу',lambda:self.attempt(lambda:self.client_dialog().exec()),True))
        actions.addWidget(button('Өңдеу',lambda:self.attempt(lambda:self.client_dialog(self.require_client()).exec())))
        actions.addWidget(button('Ұзарту',lambda:self.attempt(self.renew_selected)))
        actions.addWidget(button('Жою',lambda:self.attempt(self.delete_selected))); body.addLayout(actions)
        body.addWidget(label('Баған атауын басып сұрыптаңыз. Бастапқы 10 клиент — оқу үшін жасалған үлгі деректер.','muted'))
        self.client_search.textChanged.connect(lambda:self.attempt(self.refresh_clients))
        self.client_rate.currentIndexChanged.connect(lambda:self.attempt(self.refresh_clients))
        self.client_status.currentIndexChanged.connect(lambda:self.attempt(self.refresh_clients)); self.refresh_clients()

    def refresh_clients(self):
        rows = analysis.filter_clients(self.db,self.client_search.text(),self.client_rate.currentData(),self.client_status.currentData())
        fill_table(self.clients_table,rows,['id','name','rate','start','end','status'],rows)
        self.client_count.setText(f'Табылған жазбалар: {len(rows)}')

    def require_client(self):
        record = selected_record(self.clients_table)
        if not record: raise ValueError('Кестеден клиентті таңдаңыз.')
        return dict(database.must_row(self.db,'clients',record['id']))

    def client_dialog(self,record=None):
        rates = self.rates()
        if not rates: raise ValueError('Алдымен тариф қосыңыз.')
        old = record or {}
        def save(data):
            self.ensure_session()
            if record: data['id'] = record['id']
            with self.db:
                key = database.save_client(self.db,data)
                self.record('client',('Өңдеу: ' if record else 'Қосу: ')+data['name'],f'ID {key}')
            self.navigate('clients'); self.inform('Клиент сақталды.')
        dialog = FormDialog(self,'Клиентті өңдеу' if record else 'Жаңа клиент',save)
        dialog.add('name','Аты-жөні',entry('name',old.get('name','')))
        rate = dialog.add('rate','Тариф',choice('rate',[(r['name']+' / '+money(r['price']),r['id']) for r in rates],old.get('rate_id')))
        start = dialog.add('start','Басталу күні',calendar('start',old.get('start',date.today())))
        end = dialog.add('end','Аяқталу күні',calendar('end',old.get('end',date.today()+timedelta(days=rates[0]['days']-1))))
        dialog.add('status','Күйі',choice('status',[(s,s) for s in (database.ACTIVE,database.EXPIRED)],old.get('status')))
        if not record:
            def update_end():
                days = next(r['days'] for r in rates if r['id']==rate.currentData()); end.setDate(start.date().addDays(days-1))
            rate.currentIndexChanged.connect(update_end); start.dateChanged.connect(update_end)
        return dialog

    def renew_selected(self):
        row = self.require_client()
        with self.db:
            database.renew_client(self.db,row['id']); self.record('client','Ұзарту: '+row['name'])
        self.navigate('clients'); self.inform('Абонемент тариф мерзіміне ұзартылды.')

    def delete_selected(self):
        row = self.require_client()
        if QMessageBox.question(self,'Клиентті жою',row['name']+' жазбасын жою керек пе?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        self.ensure_session()
        with self.db:
            self.db.execute('DELETE FROM clients WHERE id=?',(row['id'],)); self.record('client','Жою: '+row['name'])
        self.navigate('clients'); self.inform('Жазба жойылды.')

    def page_rates(self,body):
        body.addWidget(label('Баға толық абонементке беріледі. Өзгерістер келесі сатып алу мен ұзартуға қолданылады.','muted'))
        self.rates_table = table('rates',['№','Тариф','Баға, ₸','Күн','Жеке сабақ','Сипаттама'])
        rows = self.rates(); fill_table(self.rates_table,rows,['id','name','price','days','coaching','description'],rows); body.addWidget(self.rates_table)
        actions = QHBoxLayout(); actions.addWidget(button('Тариф қосу',lambda:self.attempt(lambda:self.rate_dialog().exec()),True))
        def edit():
            record = selected_record(self.rates_table)
            if not record: raise ValueError('Кестеден тарифті таңдаңыз.')
            self.rate_dialog(record).exec()
        actions.addWidget(button('Тарифті өңдеу',lambda:self.attempt(edit))); body.addLayout(actions); body.addStretch()

    def rate_dialog(self,record=None):
        old = record or {}
        def save(data):
            self.ensure_session()
            if record: data['id'] = record['id']
            with self.db:
                database.save_rate(self.db,data); self.record('rate','Тарифті сақтау: '+data['name'])
            self.navigate('rates'); self.inform('Тариф сақталды.')
        dialog = FormDialog(self,'Тарифті өңдеу' if record else 'Жаңа тариф',save)
        dialog.add('name','Тариф атауы',entry('name',old.get('name','')))
        dialog.add('description','Сипаттама',entry('description',old.get('description','')))
        dialog.add('price','Баға, ₸',integer('price',old.get('price',18000),100000000))
        dialog.add('days','Мерзім, күн',integer('days',old.get('days',30),3650,1))
        dialog.add('coaching','Жеке сабақ саны',integer('coaching',old.get('coaching',0),365)); return dialog

    def page_ai(self,body):
        panel,inner = card(); inner.addWidget(label('Мақсат және жаттығу форматы','title'))
        self.ai_goal = QPlainTextEdit(); self.ai_goal.setObjectName('ai_goal'); self.ai_goal.setMaximumHeight(105)
        self.ai_goal.setPlaceholderText('Мысалы: Маған жеке бапкер керек'); inner.addWidget(self.ai_goal)
        budget = QHBoxLayout(); budget.addWidget(label('Толық абонемент бюджеті, ₸'))
        self.ai_budget = entry('ai_budget','30000'); budget.addWidget(self.ai_budget)
        self.ai_button = button('Ұсыныс алу',lambda:self.attempt(self.run_ai),True); budget.addWidget(self.ai_button)
        inner.addLayout(budget); body.addWidget(panel)
        self.ai_result = QPlainTextEdit(); self.ai_result.setObjectName('ai_result'); self.ai_result.setReadOnly(True)
        self.ai_result.setMinimumHeight(175); self.ai_result.setPlainText('Ұсыныс осы терезеде көрсетіледі.'); body.addWidget(self.ai_result)
        body.addWidget(label('TF-IDF + мәтін ұқсастығы: 62 белгіленген мысал, екі жаттығу форматы. '
            'Модель жергілікті жұмыс істейді, сыртқы API қажет емес. Баға мен жеке сабақ саны базадан алынады. '
            'Бұл медициналық кеңес емес; түсініксіз сұранысқа жүйе нақтылау сұрайды.','muted'))
        body.addWidget(button('ЖИ-ді 3 деректер жиынында тексеру',lambda:self.attempt(lambda:self.dataset_dialog().exec())))

    def run_ai(self):
        result = recommend_rates(self.rates(),self.ai_goal.toPlainText(),self.ai_budget.text())
        with self.db: self.record('ai',self.ai_goal.toPlainText()+f' / {self.ai_budget.text()} ₸',result['message'])
        self.ai_result.setPlainText(result['message']); self.last_ai_result = result

    def dataset_dialog(self):
        rows = ai_dataset_checks(self.rates()); self.last_dataset_results = rows
        dialog = QDialog(self); dialog.setWindowTitle('ЖИ: үш деректер жиыны'); dialog.resize(1040,580)
        body = QVBoxLayout(dialog); body.addWidget(label('3 бөлек тариф каталогындағы нәтиже','title'))
        body.addWidget(label('Сұраныс: «Маған жеке бапкер керек». Бюджет: 30 000 ₸. Тест клуб базасын өзгертпейді.','muted'))
        grid = table('dataset_results',['Деректер жиыны','Күтілген','Нақты нәтиже','Тексеру'])
        statuses={'no_plans':'Сәйкес тариф жоқ','over_budget':'Бюджет жеткіліксіз','clarify':'Нақтылау қажет','recommended':'Ұсынылды'}
        values = [[r['dataset'],r['expected_plan'] or statuses[r['expected_status']],r['actual_plan'] or statuses[r['actual_status']],'ӨТТІ' if r['passed'] else 'ҚАТЕ'] for r in rows]
        fill_table(grid,values,range(4)); body.addWidget(grid)
        for row in rows: body.addWidget(label(row['dataset']+': '+row['explanation'],'muted'))
        body.addWidget(button('Жабу',dialog.accept)); return dialog

    def page_analysis(self,body):
        stats = self.metrics(body); chart,inner = card(); inner.addWidget(label('Тарифтер бойынша клиенттер','muted'))
        total = sum(r['total'] for r in stats)
        for row in stats:
            strip = QHBoxLayout(); strip.addWidget(label(row['name']),1)
            bar = QProgressBar(); bar.setRange(0,max(total,1)); bar.setValue(row['total'])
            bar.setFormat(f"{row['total']} клиент / {round(100*row['total']/total) if total else 0}%")
            strip.addWidget(bar,3); inner.addLayout(strip)
        body.addWidget(chart)
        panel,inner = card(); inner.addWidget(label('Салмақталған қосынды әдісі','title'))
        plans = self.rates(); options = [(r['name'],r['id']) for r in plans]
        selectors = QHBoxLayout(); self.plan_a = choice('plan_a',options); self.plan_b = choice('plan_b',options)
        if len(plans)>1: self.plan_b.setCurrentIndex(1)
        selectors.addWidget(self.plan_a); selectors.addWidget(self.plan_b); inner.addLayout(selectors)
        weights = QHBoxLayout(); self.weights = []
        for key,title,value in [('price','Баға ↓',50),('days','Күн ↑',20),('coaching','Жеке сабақ ↑',30)]:
            weights.addWidget(label(title)); spin = integer('weight_'+key,value); self.weights.append(spin); weights.addWidget(spin)
        weights.addWidget(button('Есептеу',lambda:self.attempt(self.run_comparison),True)); inner.addLayout(weights)
        self.rank_table = table('ranking',['Тариф','Баға, ₸','Күн','Жеке сабақ','Ұпай / 100'])
        self.rank_table.horizontalHeader().setSortIndicator(4,Qt.SortOrder.DescendingOrder)
        self.rank_table.setMinimumHeight(135); self.rank_table.setMaximumHeight(155); inner.addWidget(self.rank_table)
        self.comparison_result = label('','muted'); inner.addWidget(self.comparison_result)
        inner.addWidget(label('Баға: (max − x)/(max − min). Күн және сабақ: (x − min)/(max − min). '
            'Бірдей мәндерге 1 беріледі. Ұпай = 100 × Σ(w × norm)/Σw. Нәтиже тарифтер мен салмақтарға тәуелді.','muted'))
        body.addWidget(panel)
        if len(plans)>1: self.run_comparison()
        else: self.comparison_result.setText('Салыстыру үшін кемінде екі тариф қажет.')

    def run_comparison(self):
        ids = [self.plan_a.currentData(),self.plan_b.currentData()]
        if ids[0]==ids[1]: raise ValueError('Екі түрлі тариф таңдаңыз.')
        ranks = analysis.compare([r for r in self.rates() if r['id'] in ids],[w.value() for w in self.weights])
        values = [[p['name'],p['price'],p['days'],p['coaching'],round(score,2)] for p,score in ranks]
        fill_table(self.rank_table,values,range(5))
        tied = abs(ranks[0][1]-ranks[1][1])<1e-9
        self.comparison_result.setText('Ұпайлар тең: қосымша критерий қажет.' if tied else
            f"Таңдалған салмақтар бойынша: {ranks[0][0]['name']} — {ranks[0][1]:.1f} ұпай.")

    def page_history(self,body):
        strip = QHBoxLayout(); self.history_search = entry('history_search'); self.history_search.setPlaceholderText('Мәтін бойынша іздеу')
        self.history_kind = choice('history_kind',[('Барлық әрекеттер','')]+[(title,key) for key,title in reporting.KINDS.items()])
        strip.addWidget(self.history_search); strip.addWidget(self.history_kind); body.addLayout(strip)
        self.history_table = table('history',['Уақыт (UTC+5)','Түрі','Әрекет','Нәтиже']); body.addWidget(self.history_table,1)
        self.history_table.horizontalHeader().setSortIndicator(0,Qt.SortOrder.DescendingOrder)
        self.history_detail = QPlainTextEdit(); self.history_detail.setReadOnly(True); self.history_detail.setMaximumHeight(150); body.addWidget(self.history_detail)
        def refresh():
            rows = reporting.history(self.db,self.user['id'],self.history_search.text(),self.history_kind.currentData())
            values = [[r['created_at'][:19],reporting.KINDS.get(r['kind'],r['kind']),r['detail'],r['result']] for r in rows]
            fill_table(self.history_table,values,range(4),rows)
        def details():
            row = selected_record(self.history_table); self.history_detail.setPlainText(row['detail']+'\n\n'+row['result'] if row else '')
        self.history_search.textChanged.connect(lambda:self.attempt(refresh)); self.history_kind.currentIndexChanged.connect(lambda:self.attempt(refresh))
        self.history_table.itemSelectionChanged.connect(details); refresh()
        body.addWidget(label('Тек осы аккаунттың әрекеттері көрсетіледі. Клуб статистикасы қызметкерлерге ортақ.','muted'))

    def page_reports(self,body):
        self.report_preview = QTextBrowser(); self.report_preview.setObjectName('report_preview'); self.report_preview.setOpenExternalLinks(False)
        self.report_preview.setStyleSheet('QTextBrowser {background:white;color:#17372d;}')
        _,content,_ = reporting.export_report(self.db,self.user['id']); self.report_preview.setHtml(content.decode('utf-8')); body.addWidget(self.report_preview,1)
        actions = QHBoxLayout()
        for fmt in ('html','csv'): actions.addWidget(button(fmt.upper()+' сақтау',lambda checked=False,f=fmt:self.attempt(lambda:self.save_report(f))))
        actions.addWidget(button('Есепті поштаға жіберу',lambda:self.attempt(self.email_dialog))); body.addLayout(actions)
        body.addWidget(label('Демо режимі: хаттар тек demo_mail/ бумасына сақталады.' if mail.is_demo() else
            'SMTP қосылған. Жіберу батырмасы есепті көрсетілген мекенжайға жібереді.','muted'))
        body.addWidget(label('Сома — сақталған абонемент шарттарының жиынтығы; бухгалтерлік төлемдер есебі емес.','muted'))

    def save_report(self,fmt):
        name,content,_ = reporting.export_report(self.db,self.user['id'],fmt)
        path,_ = QFileDialog.getSaveFileName(self,'Есепті сақтау',name,f'{fmt.upper()} (*.{fmt})')
        if not path: return
        Path(path).write_bytes(content)
        with self.db: self.record('report','Экспорт: '+Path(path).name)
        self.inform('Есеп сақталды: '+path)

    def email_dialog(self):
        def send(data):
            self.ensure_session()
            with self.db: notice = reporting.email_report(self.db,self.user['id'],data['recipient'],data['format'])
            self.inform(notice)
        dialog = FormDialog(self,'Есепті жіберу',send); dialog.add('recipient','Алушының поштасы',entry('recipient',self.user['email']))
        dialog.add('format','Пішімі',choice('format',[('HTML','html'),('CSV','csv')]))
        dialog.save_button.setText('Демо-хатты сақтау' if mail.is_demo() else 'Жіберу'); dialog.exec()

    def page_profile(self,body):
        panel,inner = card(); inner.addWidget(label(self.user['name'],'title'))
        for key,title in [('email','Пошта'),('phone','Телефон'),('role','Рөл')]: inner.addWidget(label(title+': '+self.user[key]))
        inner.addWidget(button('Профильді өңдеу',lambda:self.attempt(lambda:self.profile_dialog().exec()),True))
        inner.addWidget(button('Құпиясөзді ауыстыру',lambda:self.attempt(self.password_dialog))); body.addWidget(panel)
        body.addWidget(label('Оқу нұсқасында рөл — профиль белгісі. Рөлдер бойынша бөлек қолжетімділік шектеуі енгізілмеген.','muted')); body.addStretch()

    def profile_dialog(self):
        def save(data):
            self.ensure_session()
            with self.db:
                accounts.update_profile(self.db,self.user,data); self.record('account','Профиль жаңартылды')
            self.navigate('profile'); self.inform('Өзгерістер сақталды.')
        dialog = FormDialog(self,'Профильді өңдеу',save)
        for key,title in [('name','Аты-жөні'),('email','Пошта'),('phone','Телефон')]: dialog.add(key,title,entry(key,self.user[key]))
        dialog.add('role','Рөл',choice('role',[(r,r) for r in accounts.ROLES],self.user['role']))
        dialog.add('old','Поштаны ауыстырсаңыз: қазіргі құпиясөз',entry('old',password=True)); return dialog

    def password_dialog(self):
        def save(data):
            self.ensure_session()
            with self.db:
                accounts.change_password(self.db,self.user,data); self.record('account','Құпиясөз өзгерді')
            self.logout(); self.auth_notice.setText('Құпиясөз өзгерді. Жаңа құпиясөзбен кіріңіз.')
        dialog = FormDialog(self,'Құпиясөзді ауыстыру',save)
        for key,title in [('old','Қазіргі құпиясөз'),('password','Жаңа құпиясөз'),('repeat','Қайта енгізіңіз')]: dialog.add(key,title,entry(key,password=True))
        dialog.exec()
