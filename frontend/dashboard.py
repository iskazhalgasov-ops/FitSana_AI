"""Responsive public entry and the club's working dashboard."""
from datetime import date, timedelta

from backend.database import ACTIVE, all_clients
from .layout import e, field, link, url
from .webextras import ai_form


def brand_hero(signed_in):
    label = 'Фитнес залын басқару' if signed_in else 'Фитнес залының ЖИ-көмекшісі'
    text = ('Клиенттерді, абонементтерді және залдың күнделікті жұмысын бір жерден басқарыңыз.'
            if signed_in else 'Мақсатыңыз бен бюджетіңізге сай абонемент табыңыз. ЖИ-көмекші залдағы тарифтерді салыстырып, таңдауын түсіндіреді.')
    cta = (link('Клиент қосу', '/add', 'hero-button') if signed_in
           else link('ЖИ-көмекшіні сынап көру ↗', '/ai', 'hero-button'))
    return (f'<section class="brand-hero"><div class="hero-copy"><p class="hero-label">{label}</p>'
            f'<h1>FitSana <em>AI</em></h1><p class="hero-info">{text}</p>{cta}</div></section>')


def access(page, content, msg):
    title = 'Клуб кабинетіне кіру' if page=='login' else 'Аккаунт ашу'
    return (f'<main class="access-layout">{brand_hero(False)}<section class="access-card">'
            f'<h2>{title}</h2>{msg}{content}</section></main>')


def home(db, session, msg):
    clients = all_clients(db)
    active = [c for c in clients if c['status']==ACTIVE]
    today = date.today()
    count = len(clients)
    since = str(today - timedelta(days=6))
    new_count = sum(c['created'] >= since for c in clients)
    percent = round(100*len(active)/count) if count else 0
    metrics = [('Барлық клиент',count,f'Соңғы 7 күнде +{new_count}','/clients?mode=all'),
               ('Белсенді абонемент',len(active),f'Жалпы санның {percent}%',url('clients',status=ACTIVE,mode='members')),
               ('Мерзімі біткен',count-len(active),'Абонементтерді қарау →',url('clients',status='Мерзімі біткен',mode='members'))]
    cards = ''.join(f'<a class="metric" href="{e(path)}"><span>{e(label)}</span><strong>{value}</strong><small>{e(foot)}</small></a>'
                    for label,value,foot,path in metrics)
    paths = [('Клиенттер','/clients'),('Абонементтер','/clients?mode=members'),('Күнтізбе','/calendar'),
             ('Тарифтер','/rates'),('Статистика','/statistics'),('Салыстыру','/compare'),
             ('Тарих','/history'),('Есептер','/reports'),('Профиль','/profile')]
    shortcuts = ''.join(link(name,path,'dash-link') for name,path in paths)
    due = sorted(active,key=lambda c:(c['end'],c['id']))[:3]
    rows = ''.join(f'<a class="due-row" href="{e(url("clients",id=c["id"],q=c["name"]))}"><b>{e(c["name"])}</b><span>{e(c["rate"])}</span><time>{date.fromisoformat(c["end"]):%d.%m.%Y}</time></a>' for c in due)
    rows = rows or '<p>Жақын арада аяқталатын абонемент жоқ.</p>'
    search = field('Клиенттің аты-жөні','q',required=False,placeholder='Аты-жөнін енгізіңіз')
    return (f'<main class="dashboard">{msg}<div class="dash-intro">{brand_hero(True)}'
            '<section class="dash-assist"><div class="assist-heading"><span class="spark" aria-hidden="true">✦</span><h2>'
            +link('ЖИ-көмекші','/ai')+'</h2></div><p>Клиенттің мақсаты мен бюджетіне сай тариф таңдаңыз.</p>'
            +ai_form(session['token'],{},compact=True)+'</section></div>'
            +f'<div class="section-heading"><h2>Зал көрсеткіштері</h2><time>{today:%d.%m.%Y}</time></div><div class="metrics">{cards}</div>'
            +f'<div class="dashboard-lower"><section><h2>Мерзімі жақында аяқталатындар</h2>{rows}</section>'
            +f'<section><h2>Клиентті іздеу</h2><form method="get" action="/clients" class="inline-search">{search}<button class="secondary">Іздеу</button></form></section></div>'
            +f'<section class="club-menu"><h2>Клуб бөлімдері</h2><div class="fit-actions">{shortcuts}</div></section></main>')
