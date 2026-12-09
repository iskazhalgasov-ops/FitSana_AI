"""FitSana AI screen controllers. The layout constants are Figma layer identifiers."""
import calendar
from datetime import date, timedelta
from backend.database import ACTIVE, EXPIRED, all_clients
from backend.analysis import filter_clients
from .layout import Screen, at, dialog, e, field, link, shell, url

MONTHS='қаңтар ақпан наурыз сәуір мамыр маусым шілде тамыз қыркүйек қазан қараша желтоқсан'.split()
WEEKDAYS='дүйсенбі сейсенбі сәрсенбі бейсенбі жұма сенбі жексенбі'.split()
TITLES={'clients':'Клиенттер','edit':'Абонементті өңдеу','add':'Клиент қосу',
        'calendar':'Күнтізбе','rates':'Тарифтер'}
NAV={'Басты бет':'home','Клиенттер':'clients','Күнтізбе':'calendar','Тарифтер':'rates','Тіркелу':'register'}
STATES=[(s,s) for s in (ACTIVE,EXPIRED)]


def fmt(s):
    return date.fromisoformat(s).strftime('%d.%m.%Y')


class View:
    def __init__(self,db,key,params,session,form=None,error=''):
        self.db=db
        self.key=key
        self.scene=Screen(key)
        self.q=params
        self.session=session
        self.form=form or {}
        self.error=error
        self.token=session['token']
        self.clients=all_clients(db)
        self.rates=[dict(row) for row in db.execute('SELECT * FROM rates ORDER BY id')]
        self.account=db.execute('SELECT name,email,role FROM accounts WHERE id=?',(session.get('uid'),)).fetchone()
        self.post=None
        self.values={}
        self.popup=''
        self.heading=TITLES[key]

    def get_client(self,key):
        return next((c for c in self.clients if str(c['id'])==str(key)),None)

    def render(self):
        for i,n in self.scene.nodes.items():
            if n.get('v') == 'FitSana AI':
                self.scene.links[i]='/home'
            elif n.get('v') == 'ЖИ-көмекші':
                self.scene.links[i]='/ai'
            if n['t']=='INSTANCE' and len(n['labels'])==1 and n['labels'][0] in NAV:
                self.scene.links[i]=url(NAV[n['labels'][0]])
            elif n.get('labels')==['+ Клиент']:
                self.scene.links[i]='/add'
        getattr(self,{'add':'client_form','edit':'client_form','rates':'tariffs','clients':'client_list'}.get(self.key,self.key))()
        if self.error:
            self.popup=self.popup.replace('<h2>',f'<p role="alert">{e(self.error)}</p><h2>',1) if self.popup else f'<dialog data-stay><h2>Мәліметтерді тексеріңіз</h2><p role="alert">{e(self.error)}</p><form method="dialog"><button class="primary">Түзету</button></form></dialog>'
        return shell(self.heading,self.scene,self.token,self.post,self.values,self.popup,
                     self.session.pop('notice',''),self.key in ('add','edit','register'))

    def client_form(self):
        s=self.scene
        edit=self.key=='edit'
        row=self.get_client(self.q.get('id')) if edit else {}
        if edit and not row:
            self.popup=dialog('Жазба табылмады','<p>Клиенттер тізімінен жазбаны таңдаңыз.</p>','/clients')
            return
        d=192 if edit else 0
        r={**row,**self.form}
        today=date.today()
        s.contents[386+d]=field('Клиенттің аты жөні *','name',r.get('name',''),placeholder='Клиенттің аты жөнін енгізіңіз',extra='maxlength="150"')
        choices=[('','Тарифті таңдаңыз')]+[(t['id'],t['name']) for t in self.rates]
        durations=','.join(f"{t['id']}:{t['days']}" for t in self.rates)
        s.contents[388+d]=field('Тариф *','rate',r.get('rate',r.get('rate_id','')) if self.form else r.get('rate_id',''),choices=choices,extra='' if edit else f'data-days="{durations}"')
        s.contents[389+d]=field('Басталу күні *','start',r.get('start',str(today)),'date')
        s.contents[391+d]=field('Аяқталу күні *','end',r.get('end',str(today+timedelta(days=29))),'date')
        s.contents[392+d]=field('Күйі *','status',r.get('status',ACTIVE),choices=STATES)
        self.post='/action/client'
        self.values={'id':r.get('id','')}
        s.links[396+d]='SUBMIT'
        s.links[397+d]=url('clients',id=row.get('id'),q=row.get('name'))
        if edit:
            s.text(573,f"ID {row['id']} • {row['name']} • Өзгерістерді сақтаңыз",850)
            s.text(585,f"ID {row['id']} өзгермейді. Бастапқы жазба сақталғанша өзгеріссіз қалады.",690)

    def client_list(self):
        s=self.scene;q=self.q
        search=q.get('q','')
        status=q.get('status','');rate=q.get('rate','')
        sort=q.get('sort','id')
        if sort not in ('id','name','rate','end','status'):sort='id'
        mode=q.get('mode','')
        members=mode=='members'
        if members:s.text(472,'Абонементтер',600)
        filtered=filter_clients(self.db,search,rate,status,sort,q.get('rev')=='1')
        active=next((c for c in filtered if str(c['id'])==q.get('id')),filtered[0] if filtered else None)
        opts={'q':search,'rate':rate,'status':status,'sort':sort,'rev':q.get('rev',''),'mode':mode}
        self.values={'mode':mode,'sort':sort,'rev':q.get('rev','')}
        s.contents[476]=field('Іздеу','q',search,required=False,placeholder='Аты жөні бойынша',extra='data-search')
        s.contents[477]=field('Тариф','rate',rate,choices=[('','Барлығы')]+[(r['id'],r['name']) for r in self.rates],required=False,extra='data-filter')
        s.contents[478]=field('Күй','status',status,choices=[('','Барлығы')]+STATES,required=False,extra='data-filter')
        s.links[479]=url('clients',mode=mode or 'all')
        s.text(482,f'{len(filtered)} нәтиже табылды',550)
        for i,key in enumerate(('name','rate','end','status')):
            s.links[484+i]=url('clients',**{**opts,'sort':key,'rev':'1' if sort==key and q.get('rev')!='1' else '0'})
        s.hidden.add(488)
        rows=[]
        for c in filtered:
            dest=url('clients',**opts,id=c['id'])
            cells=''.join('<span>'+e(v)+'</span>' for v in (c['name'],c['rate'],fmt(c['end']),c['status']))
            rows.append(f'<a class="data-row {"sel" if c==active else ""}" href="{e(dest)}">{cells}</a>')
        s.extra[481]='<div class="rows">'+(''.join(rows) or '<p class="empty">Клиент табылмады.</p>')+'</div>'
        s.nodes[493]['y']=min(406,149+48*len(rows)) if rows else 220
        if not active:
            s.contents[494]='<p class="empty">Клиентті таңдаңыз.</p>'
            return
        c=active
        for i,v,w in [(495,c['name'],320),(496,f"ID {c['id']}  •  {c['rate']}",320),(499,fmt(c['end']),200),
                      (502,fmt(c['start']),200),(504,c['status'],150)]:
            s.text(i,v,w)
        s.nodes[504]['x']=10
        details=url('clients',**opts,id=c['id'])
        s.links[506]=url('edit',id=c['id'])
        for i,action in [(507,'delete'),(508,'renew')]:
            s.links[i]=url('clients',**opts,id=c['id'],confirm=action)
        confirm=q.get('confirm')
        if confirm in ('delete','renew'):
            days=next(t['days'] for t in self.rates if t['id']==c['rate_id'])
            label='Жою' if confirm=='delete' else 'Ұзарту'
            message=(f"{c['name']} клиентінің жазбасын жоясыз ба?" if confirm=='delete' else f"{c['name']} абонементін {days} күнге ұзартасыз ба?")
            self.popup=dialog(label,'<p>'+e(message)+'</p>',details,self.token,'/action/'+confirm,{'id':c['id']},label)

    def calendar(self):
        s=self.scene; q=self.q
        try:
            picked=date.fromisoformat(q.get('date',str(date.today())))
        except ValueError:picked=date.today()
        if not 2<=picked.year<=9998:picked=date.today()
        first=picked.replace(day=1)
        prev=first-timedelta(days=1)
        nex=(first+timedelta(days=32)).replace(day=1)
        s.links.update({670:url('calendar',date=prev.replace(day=1)),672:url('calendar',date=nex),673:'/calendar'})
        s.text(671,f'{MONTHS[picked.month-1].capitalize()} {picked.year}')
        events={}
        for c in self.clients:events.setdefault(c['end'],[]).append(c)
        weeks=calendar.Calendar().monthdatescalendar(picked.year,picked.month)
        cells=''
        for week in weeks:
            for day in week:
                flag=' chosen' if picked==day else (' out' if day.month!=picked.month else '')
                cells+=f'<a class="day{flag}" href="{e(url("calendar",date=day))}" aria-label="{day}">{day.day}'+('<b>•</b>' if str(day) in events else '')+'</a>'
        for i in [689,704,719,734,749]:s.hidden.add(i)
        s.extra[668]=f'<div style="position:absolute;{at(25,139,696,408)}"><div class="calgrid" style="--weeks:{len(weeks)}">{cells}</div></div>'
        daily=events.get(str(picked),[])
        s.text(771,f'{picked.day} {MONTHS[picked.month-1]}, {WEEKDAYS[picked.weekday()]}',320)
        s.text(772,f'{len(daily)} абонемент' if daily else 'Абонемент жоқ',320)
        if daily:
            c=daily[0];s.text(773,c['name'],320);s.text(774,c['rate'],320);s.text(776,c['status'],150);s.text(779,fmt(c['end']),210)
            s.links[780]=url('clients',id=c['id'],q=c['name'])
            if len(daily)>1:
                s.extra[770]+='<div class="days-list" style="position:absolute;top:460px;left:25px">'+''.join(link(m['name'],url('clients',id=m['id'],q=m['name'])) for m in daily[1:])+'</div>'
        else:s.hidden.update([773,774,775,777,780])

    def rates_view_page(self):
        try:return min(max(int(self.q.get('page',1)),1),max((len(self.rates)+1)//2,1))
        except ValueError:return 1

    def tariffs(self):
        s=self.scene
        page=self.rates_view_page()
        selected=self.rates[2*(page-1):2*page]
        for j,offset in enumerate((0,11)):
            if j>=len(selected):
                s.hidden.add(951+offset)
                continue
            t=selected[j]
            total=sum(c['rate_id']==t['id'] and c['status']==ACTIVE for c in self.clients)
            amount=f"{t['price']:,}".replace(',',' ')
            for i,v,width in [(953,t['name'],408),(956,t['description'],508),(957,f"{amount} ₸ / {t['days']} күн",508),
                (958,f"Қолданылу мерзімі: белсендірілген күннен бастап {t['days']} күн",508),(960,f'{total} белсенді абонемент',330)]:
                s.text(i+offset,v,width)
            s.links[961+offset]=url('rates',page=page,edit=t['id'])
        s.text(978,self.rates[0]['name']);s.text(979,self.rates[1]['name'])
        s.links[949]=url('rates',page=page,edit='new')
        if len(self.rates)>2:
            s.extra[944]='<nav class="pager">'+''.join(link(str(i),url('rates',page=i)) for i in range(1,(len(self.rates)+1)//2+1))+'</nav>'
        s.extra[944]+='<nav style="position:absolute;top:821px;left:36px">'+link('Тарифтерді салыстыру →','/compare')+'</nav>'
        for node,rate in [(994,self.rates[0]),(995,self.rates[1])]:
            s.text(node, f"Айына {rate['coaching']} сабақ" if rate['coaching'] else 'Бөлек төленеді')
        key=self.q.get('edit')
        if key:
            t=next((r for r in self.rates if str(r['id'])==key),{})
            values={**t,**self.form}
            inputs=field('Атауы','name',values.get('name',''))+field('Сипаттама','description',values.get('description',''))
            inputs+=field('Бағасы, ₸','price',values.get('price',''),'number',extra='min="0" max="100000000"')
            inputs+=field('Мерзімі, күн','days',values.get('days',30),'number',extra='min="1" max="3650"')
            inputs+=field('Жаттықтырушымен сабақ саны','coaching',values.get('coaching',0),'number',extra='min="0" max="365"')
            self.popup=dialog('Тарифті өңдеу' if t else 'Тариф қосу',inputs,url('rates',page=page),self.token,'/action/rate',{'id':t.get('id','')})
