"""Customer catalogue read from the administrator's tariff records."""
from html import escape
def e(value):return escape(str(value),quote=True)
def money(value):return f'{value:,}'.replace(',',' ')

def cards(rates):
    if not rates:return '<p class="empty">Тарифтер жақында жарияланады.</p>'
    result=[]
    for r in rates:
        coaching=f"Жаттықтырушымен {r['coaching']} сабақ" if r['coaching'] else 'Өз бетінше жаттығу'
        result.append(f'''<article class="plan" data-rate-id="{r['id']}"><span class="plan-label">{e(coaching)}</span>
        <h3>{e(r['name'])}</h3><p class="description">{e(r['description'])}</p>
        <p class="price">{money(r['price'])} <span>₸</span></p><p class="duration">{r['days']} күндік абонемент</p>
        <div class="plan-foot">Рәсімдеу үшін клуб әкімшісіне жүгініңіз <span aria-hidden="true">↗</span></div></article>''')
    return ''.join(result)

def render(rates,values=None,answer=None,error='',page=''):
    values=values or {}
    result='''<div class="result"><span class="eyebrow">ӨЗІҢІЗГЕ САЙ ТАҢДАУ</span><h3>Қай тариф қолайлы?</h3>
    <p>Өз бетіңізше жаттығасыз ба, әлде жеке бапкер қажет пе? Қалауыңыз бен бюджетіңізді жазыңыз.</p>
    <p class="example">Мысалы: «Маған жеке бапкер керек»<br>Бюджет: 30 000 ₸</p></div>'''
    if answer:
        title=answer['plan']['name'] if answer.get('plan') else 'Көмекшінің жауабы'
        result=f'<div class="result" role="status"><span class="eyebrow">ЖИ ҰСЫНЫСЫ</span><h3>{e(title)}</h3><p class="answer">{e(answer["message"])}</p><a href="#rates">Тарифтерді қарау ↑</a></div>'
    error_html=f'<p class="error" role="alert">{e(error)}</p>' if error else ''
    return f'''<!doctype html><html lang="kk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <meta name="theme-color" content="#101812"><title>FitSana AI — тарифтер мен жаттығу</title>
    <link rel="stylesheet" href="/static/storefront.css"><script src="/static/storefront.js" defer></script></head>
    <body data-page="{e(page)}"><header><a class="brand" href="/"><span class="logo">F</span> FitSana <b>AI</b></a>
    <nav aria-label="Негізгі мәзір"><a href="#rates">Тарифтер</a><a href="#how">Қалай бастауға болады?</a><a class="nav-ai" href="#assistant">✦ ЖИ-көмекші</a></nav></header>
    <main><section class="hero"><div class="hero-copy"><span class="eyebrow">ҚОЗҒАЛЫС. ТЕПЕ-ТЕҢДІК. НӘТИЖЕ.</span>
    <h1>Сіздің мақсатыңыз.<br><em>Сіздің қарқыныңыз.</em></h1><p>Жаттығуға алғашқы қадамды бүгін жасаңыз. Өзіңізге сай абонементті таңдап, мақсатыңызға жақындаңыз.</p>
    <div class="hero-links"><a class="primary" href="#rates">Тарифтерді көру ↗</a><a href="#assistant">ЖИ көмегімен таңдау →</a></div></div>
    <div class="hero-side"><span>FITSANA / FITNESS CLUB</span><strong>Өзіңізге<br>уақыт бөліңіз.</strong><p>Өз бетінше немесе бапкермен.<br>Таңдау — өзіңізде.</p></div></section>
    <section id="rates"><div class="section-head"><div><span class="eyebrow">АБОНЕМЕНТТЕР</span><h2>Мақсатыңызға сай тариф</h2></div><button class="refresh" id="refresh" type="button">Жаңарту ↻</button></div>
    <p class="section-note">Баға бүкіл абонемент мерзіміне көрсетілген. Тарифтің құрамы мен ұзақтығын салыстырыңыз.</p>
    <div class="plans" id="plans">{cards(rates)}</div><p class="update-status" id="update-status" role="status">Қолданыстағы тарифтер · жаңартулар автоматты көрсетіледі</p></section>
    <section id="how" class="how"><div><span class="eyebrow">ҮШ ҚАДАМ</span><h2>Бастау оңай.</h2></div><div><b>01 / Таңдаңыз</b><p>Тарифтерді салыстырыңыз немесе ЖИ ұсынысын алыңыз.</p></div><div><b>02 / Рәсімдеңіз</b><p>Клуб әкімшісіне хабарласып, абонемент аштырыңыз.</p></div><div><b>03 / Жаттығыңыз</b><p>Таңдаған форматыңызбен жаттығуды бастаңыз.</p></div></section>
    <section id="assistant"><div class="section-head"><div><span class="eyebrow">FITSANA AI</span><h2>Таңдауға көмектесеміз.</h2></div></div><div class="assistant-grid"><form method="post" action="/action/ai#assistant">
    <h3>Мақсат пен бюджет</h3>{error_html}<label>Жаттығу мақсаты<input name="goal" required maxlength="500" value="{e(values.get('goal',''))}" placeholder="Мысалы, өз бетімше жаттығамын"></label>
    <label>Абонементке бөлінген бюджет, ₸<input name="budget" type="number" required min="0" step="1" value="{e(values.get('budget',''))}" placeholder="30000"></label>
    <button class="primary" type="submit">Ұсыныс алу ↗</button><small>Ұсыныс қолданыстағы тарифтерге сүйенеді.</small></form>{result}</div></section></main>
    <footer><a class="brand" href="/">FitSana <b>AI</b></a><p>Фитнеске саналы қадам.</p><span>ИС-24А · Оқу жобасы</span></footer></body></html>'''
