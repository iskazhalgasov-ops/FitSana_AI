"""Authentication, navigation and lifetime of the native Qt application."""
import sqlite3
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox,QFormLayout,QHBoxLayout,QMainWindow,
    QScrollArea,QStackedWidget,QVBoxLayout,QWidget)
from backend import accounts,database,mail,reporting
from .widgets import STYLE,FormDialog,button,card,choice,entry,label
from .pages import Pages

class FitSanaWindow(QMainWindow,Pages):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('FitSana AI — PySide6')
        self.resize(1280,820);self.setMinimumSize(1000,700);self.setStyleSheet(STYLE)
        database.initialize();self.db=database.connect();self.user=None
        self.root=QStackedWidget();self.setCentralWidget(self.root)
        self.auth=self.make_auth();self.root.addWidget(self.auth)
        self.shell=self.make_shell();self.root.addWidget(self.shell)
        self.root.setCurrentWidget(self.auth)

    def closeEvent(self,event):
        self.db.close();event.accept()

    def make_auth(self):
        page=QWidget();outer=QHBoxLayout(page);outer.setContentsMargins(70,50,70,50);outer.setSpacing(55)
        intro=QVBoxLayout();intro.setSpacing(20)
        intro.addWidget(label('FitSana AI','brand'))
        intro.addWidget(label('Клиенттер. Тарифтер.\nНегізделген шешім.','title'))
        intro.addWidget(label('Фитнес орталығының жұмысын бір жерден басқарыңыз. '
                              'ЖИ-көмекші жаттығу форматы мен бюджетке сәйкес тарифті түсіндіріп ұсынады.','muted'))
        intro.addStretch()
        intro.addWidget(label('Python және PySide6\nSQLite деректер базасы\nОфлайн TF-IDF моделі','muted'))
        outer.addLayout(intro,1)
        panel,body=card();panel.setMaximumWidth(480)
        body.addWidget(label('Қызметкердің кіруі','title'))
        form=QFormLayout();form.setSpacing(15)
        self.login_email=entry('login_email');self.login_email.setPlaceholderText('name@example.com')
        self.login_password=entry('login_password',password=True)
        form.addRow('Электрондық пошта',self.login_email);form.addRow('Құпиясөз',self.login_password)
        body.addLayout(form)
        self.auth_notice=label('','notice');body.addWidget(self.auth_notice)
        self.login_button=button('Кіру',self.submit_login,True);body.addWidget(self.login_button)
        body.addWidget(button('Тіркелу',self.show_register))
        body.addWidget(button('Құпиясөзді қалпына келтіру',self.show_recovery))
        body.addWidget(label('Қызметкерлер осы бағдарламаға кіреді. Сайт клиенттерге тарифтерді көрсетеді.','muted'))
        body.addStretch();outer.addWidget(panel,1)
        self.login_password.returnPressed.connect(self.submit_login)
        return page

    def make_shell(self):
        from PySide6.QtWidgets import QFrame,QButtonGroup
        shell=QWidget();layout=QHBoxLayout(shell);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        sidebar=QFrame();sidebar.setObjectName('sidebar');sidebar.setFixedWidth(218)
        nav=QVBoxLayout(sidebar);nav.setContentsMargins(18,26,18,20);nav.setSpacing(10)
        nav.addWidget(label('FitSana AI','brand'));nav.addWidget(label('Клубты басқару','muted'));nav.addSpacing(20)
        self.nav_group=QButtonGroup(self);self.nav_group.setExclusive(True);self.nav_buttons={}
        for key,title in [('clients','Клиенттер'),('rates','Тарифтер'),('ai','ЖИ-көмекші'),
                          ('analysis','Талдау'),('history','Тарих'),('reports','Есептер'),('profile','Профиль')]:
            item=button(title,lambda checked=False,k=key:self.navigate(k))
            item.setObjectName('nav');item.setCheckable(True);self.nav_group.addButton(item)
            self.nav_buttons[key]=item;nav.addWidget(item)
        nav.addStretch();nav.addWidget(button('Сайтты ашу',self.open_web))
        nav.addWidget(button('Аккаунттан шығу',self.logout))
        self.who=label('','muted');nav.addWidget(self.who);layout.addWidget(sidebar)
        right=QVBoxLayout();right.setContentsMargins(26,24,26,18);right.setSpacing(15)
        self.page_title=label('','title');right.addWidget(self.page_title)
        self.notice=label('','notice');self.notice.hide();right.addWidget(self.notice)
        self.scroll=QScrollArea();self.scroll.setWidgetResizable(True);right.addWidget(self.scroll,1)
        right.addWidget(label('FitSana AI / ИС-24А / Жергілікті оқу прототипі','muted'))
        layout.addLayout(right,1)
        return shell

    def inform(self,text):
        self.notice.setText(text);self.notice.setVisible(bool(text))

    def ensure_session(self):
        row=self.db.execute('SELECT * FROM accounts WHERE id=?',(self.user['id'],)).fetchone() if self.user else None
        if row is None or row['generation']!=self.user['generation']:
            self.logout();raise ValueError('Сессия аяқталды. Қайта кіріңіз.')
        self.user=dict(row)

    def attempt(self,callback):
        try:
            self.ensure_session();return callback()
        except (ValueError,sqlite3.Error,OSError) as exc:
            self.inform(str(exc));self.auth_notice.setText(str(exc))
            return None

    def navigate(self,key):
        def show():
            self.inform('');self.who.setText(self.user['name']+'\n'+self.user['role'])
            self.nav_buttons[key].setChecked(True)
            previous=self.scroll.takeWidget()
            if previous:previous.deleteLater()
            self.page_title.setText({'clients':'Клиенттер мен абонементтер','rates':'Клуб тарифтері',
                'ai':'ЖИ-көмекші','analysis':'Статистика және тарифтерді салыстыру','history':'Әрекеттер тарихы',
                'reports':'Есепті қарау және сақтау','profile':'Жеке профиль'}[key])
            page=QWidget();body=QVBoxLayout(page);body.setContentsMargins(0,0,10,0);body.setSpacing(16)
            getattr(self,'page_'+key)(body);self.scroll.setWidget(page);self.current_page=key
        return self.attempt(show)

    def submit_login(self):
        try:
            user=accounts.login(self.db,{'email':self.login_email.text(),'password':self.login_password.text()})
            with self.db:reporting.record(self.db,user['id'],'account','PySide6 нұсқасына кіру')
        except (ValueError,sqlite3.Error) as exc:self.auth_notice.setText(str(exc));return
        self.user=dict(user);self.login_password.clear();self.auth_notice.clear()
        self.root.setCurrentWidget(self.shell);self.navigate('clients')

    def logout(self):
        self.user=None;self.login_password.clear();self.root.setCurrentWidget(self.auth)

    def register_dialog(self):
        def save(data):
            with self.db:accounts.create_account(self.db,data)
            self.login_email.setText(data['email']);self.auth_notice.setText('Аккаунт ашылды. Енді кіріңіз.')
        dialog=FormDialog(self,'Қызметкерді тіркеу',save)
        for key,title in [('name','Аты-жөні'),('email','Электрондық пошта'),('phone','Телефон')]:
            dialog.add(key,title,entry(key))
        dialog.add('role','Рөлі',choice('role',[(r,r) for r in accounts.ROLES]))
        dialog.add('password','Құпиясөз',entry('password',password=True))
        dialog.add('repeat','Құпиясөзді қайталау',entry('repeat',password=True))
        dialog.add('agree','',QCheckBox('Деректерімді өңдеуге келісемін'))
        return dialog

    def show_register(self):self.register_dialog().exec()

    def show_recovery(self):
        def reset(data):
            with self.db:accepted=accounts.reset_password(self.db,data)
            if not accepted:raise ValueError('Код қате немесе оның мерзімі аяқталған.')
            self.login_email.setText(data['email']);self.auth_notice.setText('Құпиясөз өзгерді. Қайта кіріңіз.')
        dialog=FormDialog(self,'Құпиясөзді қалпына келтіру',reset)
        email=dialog.add('email','Электрондық пошта',entry('email',self.login_email.text()))
        def request():
            try:
                with self.db:accounts.request_reset(self.db,{'email':email.text()})
                text='Мекенжай тіркелген болса, код жіберілді. Код 10 минутқа жарамды.'
                if mail.is_demo():text+=' Демо-хат: demo_mail/SONGY_HAT.txt.'
                dialog.error.setText(text)
            except (ValueError,sqlite3.Error,OSError) as exc:dialog.error.setText(str(exc))
        dialog.form.addRow(button('Кодты сұрау',request))
        dialog.add('code','Растау коды',entry('code'))
        dialog.add('password','Жаңа құпиясөз',entry('password',password=True))
        dialog.add('repeat','Құпиясөзді қайталау',entry('repeat',password=True))
        dialog.exec()

    def open_web(self):
        def launch():
            from site_launcher import open_website
            open_website();self.inform('Клиенттерге арналған сайт ашылды. Тарифтер ортақ базадан көрсетіледі.')
        self.attempt(launch)
