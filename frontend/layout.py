"""Render Figma's editable layers as text, shapes, links and form controls."""
import json
from collections import defaultdict
from html import escape
from pathlib import Path
from urllib.parse import urlencode

SCREENS = json.loads((Path(__file__).parent/'design'/'screens.json').read_text(encoding='utf-8'))


def e(value):
    return escape(str(value), quote=True)


def url(screen, **params):
    query = urlencode({k:v for k,v in params.items() if v is not None and v!=''})
    return '/'+screen+('?' + query if query else '')


def at(x,y,w,h):
    return f'left:{x}px;top:{y}px;width:{w}px;height:{h}px;'


def link(label, target, classes=''):
    return f'<a class="{classes}" href="{e(target)}">{e(label)}</a>'


def site_header(page, signed_in):
    brand_target = '/home' if signed_in else '/login'
    brand = f'<a class="wordmark" href="{brand_target}"><span class="monogram" aria-hidden="true">F</span><span>FitSana AI</span></a>'
    def item(key, name, cls=''):
        current = ' aria-current="page"' if key == page else ''
        return f'<a class="{cls}" href="/{key}"{current}>{name}</a>'
    assistant = item('ai', '<span aria-hidden="true">✦</span> ЖИ-көмекші', 'assistant-link')
    if signed_in:
        direct = ''.join(item(k, n) for k, n in [('home','Басты бет'),('clients','Клиенттер'),('rates','Тарифтер')])
        more = ''.join(item(k, n) for k, n in [('home','Басты бет'),('clients','Клиенттер'),('rates','Тарифтер'),
            ('calendar','Күнтізбе'),('statistics','Статистика'),('compare','Салыстыру'),
            ('history','Тарих'),('reports','Есептер'),('profile','Профиль')])
        links = f'<div class="direct-nav">{direct}</div>{assistant}<details class="more-nav"><summary>Мәзір</summary><div>{more}</div></details>'
    else:
        links = assistant + item('login', 'Кіру', 'public-login') + item('register', 'Тіркелу', 'public-register')
    return f'<header class="site-header"><div class="head-inner">{brand}<nav aria-label="Негізгі мәзір">{links}</nav></div></header>'


def hidden(key,value):
    return f'<input type="hidden" name="{key}" value="{e(value)}">'


def field(label, name, value='', kind='text', choices=None, placeholder='', required=True, extra=''):
    attrs=f'name="{e(name)}" aria-label="{e(label)}" '+('required ' if required else '')+extra
    if choices is None:
        control=f'<input type="{kind}" {attrs} value="{e(value)}" placeholder="{e(placeholder)}">'
    else:
        options=''
        for key,title in choices:
            selected=' selected' if str(key)==str(value) else ''
            options+=f'<option value="{e(key)}"{selected}>{e(title)}</option>'
        control=f'<select {attrs}>{options}</select>'
    return f'<label class="field"><span>{e(label)}</span>{control}</label>'


class Screen:
    def __init__(self, key):
        self.key=key
        rows=SCREENS[key]
        self.nodes={n['id']:dict(n) for n in rows}
        self.root=rows[0]['id']
        self.children=defaultdict(list)
        for n in rows[1:]:
            self.children[n['p']].append(n['id'])
        self.contents={}
        self.hidden=set()
        self.links={}
        self.extra=defaultdict(str)

    def text(self,key,value,width=None):
        self.nodes[key]['v']=str(value)
        if width: self.nodes[key]['w']=width

    def node(self,key):
        if key in self.hidden:
            return ''
        n=self.nodes[key]
        typ=n['t']
        pos=at(0 if key==self.root else n['x'],0 if key==self.root else n['y'],n['w'],n['h'])
        style=[pos]
        bg=n.get('b','')
        if typ=='TEXT':
            style.extend([f'color:{bg or "#f5f7f5"}',f'font-size:{n.get("z",36)}px',
                          f'font-weight:{n.get("weight",600)}',f'line-height:{n.get("leading",1.20)}',
                          'text-align:'+n.get('a','left').lower()])
        elif bg.startswith('#'):
            style.append('background:'+bg)
        if typ=='ELLIPSE' or n.get('r'):
            style.append('border-radius:'+('50%' if typ=='ELLIPSE' else str(n['r'])+'px'))
        if n.get('s','').startswith('#'):
            style.append('box-shadow:inset 0 0 0 1px '+n['s'])
        content=self.contents.get(key)
        if content is None:
            if typ=='TEXT':
                content=e(n.get('v',''))
            elif typ=='INSTANCE':
                content=e(n.get('labels',[''])[0])
            else:
                content=''.join(self.node(i) for i in self.children[key])
        cls='layer '+('txt' if typ=='TEXT' else 'box')
        if typ=='INSTANCE' and len(n.get('labels',[]))==1:
            cls+=' instance'
            if bg in ('#e3e3e3','#ffffff'):
                style.append('color:#202529')
        if key==285 and self.root==251:
            style.append('overflow:hidden')
        dest=self.links.get(key)
        attrs=f'class="{cls}" style="{";".join(style)}" data-node="{key}"'
        content+=self.extra[key]
        if dest=='SUBMIT':
            return f'<button type="submit" {attrs}>{content}</button>'
        if dest:
            return f'<a href="{e(dest)}" {attrs}>{content}</a>'
        return f'<div {attrs}>{content}</div>'

    def render(self):
        return self.node(self.root)


def shell(title, scene, token, post=None, inputs=None, modal='', notice='', dirty=False):
    inputs=inputs or {}
    method='post' if post else 'get'
    action=post or '/clients'
    values=(hidden('csrf',token) if post else '')+''.join(hidden(k,v) for k,v in inputs.items())
    banner=f'<div role="status" class="toast">{e(notice)}</div>' if notice else ''
    close=''
    if scene.root!=251:
        close=link('Бөлімді жабу ×','/login' if scene.root==807 else '/home','close-section')
    return f'''<!doctype html><html lang="kk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · FitSana AI</title><link rel="stylesheet" href="/static/style.css"><link rel="stylesheet" href="/static/webextras.css"><link rel="stylesheet" href="/static/mobile.css"><script src="/static/ui.js" defer></script></head><body class="legacy">
{site_header(scene.key,True)}<div class="scene-scroll"><main id="viewport"><form id="stage" method="{method}" action="{e(action)}" data-dirty="{int(dirty)}">{values}{scene.render()}{close}</form></main></div>{banner}{modal}</body></html>'''


def dialog(title, body, close, token='', post='', values=None, submit='Сақтау'):
    footer=link('Артқа',close,'secondary')
    if post:
        inner=f'<form method="post" action="{e(post)}">{hidden("csrf",token)}'
        inner+=''.join(hidden(k,v) for k,v in (values or {}).items())
        inner+=body+f'<footer>{footer}<button class="primary" type="submit">{e(submit)}</button></footer></form>'
    else:
        inner=body+f'<footer>{footer}</footer>'
    return f'<dialog data-close="{e(close)}"><h2>{e(title)}</h2>{inner}</dialog>'
