"""Account, statistics, and tariff comparison screens."""
from backend.accounts import ROLES
from backend.analysis import compare, statistics
from backend.mail import is_demo
from .layout import e, field, hidden, link, site_header
from . import dashboard, webextras

PUBLIC={'login','register','forgot','reset','ai'}
TITLES={'home':'Басқару панелі','register':'Тіркелу','login':'Кіру','forgot':'Құпиясөзді қалпына келтіру','reset':'Растау кодын енгізу',
        'profile':'Жеке профиль','profile-edit':'Профильді өзгерту','password':'Құпиясөзді өзгерту',
        'statistics':'Статистика','compare':'Тарифтерді салыстыру', **webextras.TITLES}


def form(action,token,body,button):
    return f'<form method="post" action="/action/{action}" class="stack">{hidden("csrf",token)}{body}<button class="primary">{e(button)}</button></form>'


def passwords():
    attrs='autocomplete="new-password" minlength="8" maxlength="128"'
    return field('Жаңа құпиясөз','password',kind='password',extra=attrs)+field('Құпиясөзді қайталаңыз','repeat',kind='password',extra=attrs)


def money(value):
    return f'{value:,}'.replace(',',' ')+' ₸'


def account_page(page,user,token,values):
    email=field('Электронды пошта','email',values.get('email',''),kind='email',extra='autocomplete="email"')
    if page=='login':
        inputs=email+field('Құпиясөз','password',kind='password',extra='autocomplete="current-password"')
        return form('login',token,inputs,'Кіру')+'<div class="account-links">'+link('Құпиясөзді ұмыттыңыз ба?','/forgot')+link('Тіркелу','/register')+'</div>'
    if page=='register':
        name=field('Аты-жөні','name',values.get('name',''),extra='autocomplete="name" maxlength="150"')
        phone=field('Телефон','phone',values.get('phone',''),'tel',extra='autocomplete="tel"')
        role=field('Рөлі','role',values.get('role',''),choices=[('','Рөлді таңдаңыз')]+[(r,r) for r in ROLES])
        agreed=' checked' if values.get('agree') else ''
        consent=f'<label class="consent"><input type="checkbox" name="agree" value="1" required{agreed}>Деректерімді өңдеуге келісемін</label>'
        body='<div class="register-grid">'+ name+email+phone+role+passwords()+'</div>'+consent
        return form('register',token,body,'Тіркелу')+'<div class="account-links">'+link('Аккаунтыңыз бар ма? Кіру','/login')+'</div>'
    if page=='forgot':
        info='Демо хат main.py жанындағы demo_mail/SONGY_HAT.txt файлына түседі.' if is_demo() else 'Код тіркелген электронды поштаға жіберіледі.'
        return '<p>'+info+'</p>'+form('forgot',token,email,'Код жіберу')+link('Кіруге оралу','/login','back-link')
    if page=='reset':
        code=field('Алты таңбалы код','code',extra='inputmode="numeric" pattern="[0-9]{6}" autocomplete="one-time-code"')
        return form('reset',token,email+code+passwords(),'Құпиясөзді сақтау')+link('Кодты қайта сұрау','/forgot','back-link')
    if page=='profile':
        info=''.join(f'<dt>{label}</dt><dd>{e(user[key])}</dd>' for label,key in [('Аты-жөні','name'),('Электронды пошта','email'),('Телефон','phone'),('Рөлі','role')])
        return f'<dl>{info}</dl><div class="account-links">'+link('Профильді өзгерту','/profile-edit','primary')+link('Құпиясөзді өзгерту','/password','secondary')+'</div>'+form('logout',token,'','Аккаунттан шығу')
    if page=='profile-edit':
        v={**dict(user),**values}
        body=field('Аты-жөні','name',v['name'])+field('Электронды пошта','email',v['email'],'email')+field('Телефон','phone',v['phone'],'tel')
        body+=field('Рөлі','role',v['role'],choices=[(r,r) for r in ROLES])
        body+=field('Поштаны өзгертсеңіз, қазіргі құпиясөзді енгізіңіз','old',kind='password',required=False)
        return form('profile',token,body,'Сақтау')+link('Бас тарту','/profile','back-link')
    if page=='password':
        return form('password',token,field('Ескі құпиясөз','old',kind='password')+passwords(),'Құпиясөзді өзгерту')+link('Бас тарту','/profile','back-link')


def stats_page(db):
    rows=statistics(db)
    total=sum(r['total'] for r in rows)
    active=sum(r['active'] for r in rows)
    booked=sum(r['amount'] for r in rows)
    cards=''.join(f'<article><span>{k}</span><strong>{e(v)}</strong></article>' for k,v in [('Барлық клиент',total),('Белсенді',active),('Мерзімі біткен',total-active),('Шарттардың жалпы сомасы',money(booked))])
    bars='';table=''
    for r in rows:
        percent=100*r['total']/total if total else 0
        bars+=f'<div class="bar-row"><span>{e(r["name"])}</span><div class="track"><i style="width:{percent:.4f}%"></i></div><b>{r["total"]} · {percent:.0f}%</b></div>'
        table+=f'<tr><th>{e(r["name"])}</th><td>{r["total"]}</td><td>{r["active"]}</td><td>{r["total"]-r["active"]}</td><td>{money(r["amount"])}</td></tr>'
    return f'<div class="summary">{cards}</div><section><h2>Клиенттердің тарифтер бойынша үлесі</h2>{bars}</section><section><h2>Абонементтер кестесі</h2><div class="table-wrap"><table><thead><tr><th>Тариф</th><th>Клиент</th><th>Белсенді</th><th>Мерзімі біткен</th><th>Шарт сомасы</th></tr></thead><tbody>{table}</tbody></table></div></section>'


def comparison_page(db,q):
    plans=[dict(p) for p in db.execute('SELECT * FROM rates ORDER BY id')]
    choices=[(p['id'],p['name']) for p in plans]
    if len(plans)<2:return '<p>Салыстыру үшін кемінде екі тариф қосыңыз.</p>'
    a=q.get('a',str(plans[0]['id']));b=q.get('b',str(plans[1]['id']))
    labels=[('price','Баға',50),('days','Мерзім',20),('coaching','Жеке сабақ',30)]
    body='<div class="pick">'+field('Бірінші тариф','a',a,choices=choices)+field('Екінші тариф','b',b,choices=choices)+'</div>'
    body+='<h2>Критерий салмағы</h2><div class="weights">'
    for key,label,default in labels:
        body+=field(label,key,q.get(key,default),'number',extra='min="0" max="100"')
    body+='</div><button class="primary">Салыстыру</button>'
    body='<section><form method="get" class="stack" action="/compare">'+body+'</form></section>'
    try:
        weights=[int(q.get(key,default)) for key,_,default in labels]
    except (ValueError,TypeError):
        return body+'<p class="alert">Салмақтарды бүтін санмен енгізіңіз.</p>'
    chosen=[p for p in plans if str(p['id']) in (a,b)]
    try:
        result=compare(chosen,weights)
    except ValueError as err:
        return body+f'<p class="alert">{e(err)}</p>'
    rows=''.join(f'<tr><th>{e(p["name"])}</th><td>{money(p["price"])}</td><td>{p["days"]} күн</td><td>{p["coaching"]}</td><td><b>{score:.1f}</b></td></tr>' for p,score in result)
    winners=[p['name'] for p,score in result if abs(score-result[0][1])<1e-9]
    message='Тең нәтиже: '+', '.join(winners) if len(winners)>1 else 'Ең тиімді тариф — '+winners[0]
    return body+f'<section><h2>{e(message)}</h2><div class="table-wrap"><table><tr><th>Тариф</th><th>Баға ↓</th><th>Мерзім ↑</th><th>Жеке сабақ ↑</th><th>Балл / 100</th></tr>{rows}</table></div><p>Салмақталған қосынды әдісі қолданылады. Екі тарифтің әр критерийі 0–1 аралығына келтіріледі. Екі мән тең болса, екеуі де 1 балл алады. Қорытынды балл салмаққа қарай есептеледі.</p></section>'


def report_preview(contents):
    # Keep a printed or downloaded report independent of the club interface.
    nav = ('<nav class="report-nav" aria-label="Есепті басқару"><a href="/home"><b>FitSana AI</b></a> '
           '<a href="/ai">ЖИ-көмекші</a> <a href="/reports">Есептерге оралу</a></nav>')
    style = ('<style>.report-nav{display:flex;flex-wrap:wrap;border-bottom:1px solid #c8d5ce;'
             'padding-bottom:12px}.report-nav a{color:#295242;font-weight:600;'
             'text-decoration:none;margin:0 22px 4px 0}.report-nav a:hover{text-decoration:underline}'
             '@media print{.report-nav{display:none}}</style>')
    return contents.replace(b'<main>', (style+nav+'<main>').encode('utf-8'), 1)


def render(page,db,session,user,q=None,values=None,error=''):
    q=q or {};values=values or {};token=session['token']
    if page=='ai':
        content=webextras.ai_page(session,values,bool(user))
    elif page=='history':
        content=webextras.history_page(db,user['id'],q)
    elif page=='reports':
        content=webextras.reports_page(session,values)
    elif page=='statistics': content=stats_page(db)
    elif page=='compare': content=comparison_page(db,q)
    else:content=account_page(page,user,token,{**q,**values})
    notice=session.pop('notice','')
    msg=f'<p class="notification" role="status">{e(notice)}</p>' if notice else ''
    if error:msg+=f'<p role="alert" class="alert">{e(error)}</p>'
    wide=page in ('statistics','compare') or page in webextras.TITLES
    title=TITLES[page]
    if page=='home':
        body=dashboard.home(db,session,msg)
    elif page in ('login','register'):
        body=dashboard.access(page,content,msg)
    else:
        wrapping = 'analysis' if wide else 'account-card'
        body=f'<main class="{"wide" if wide else "narrow"}"><h1>{e(title)}</h1>{msg}<div class="{wrapping}">{content}</div></main>'
    return f'''<!DOCTYPE html><html lang="kk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#101611"><title>{e(title)} · FitSana AI</title><link rel="stylesheet" href="/static/style.css"><link rel="stylesheet" href="/static/webextras.css"><script src="/static/assistant.js" defer></script></head><body class="standard page-{e(page)}">{site_header(page,bool(user))}{body}</body></html>'''
