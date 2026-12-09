"""Forms for AI tariff selection, account history, and report delivery."""
from backend import reporting
from backend.mail import is_demo
from .layout import e, field, hidden, link

TITLES = {
    'ai': 'ЖИ-көмекші',
    'history': 'Әрекеттер тарихы',
    'reports': 'Клуб есебі',
}
KIND_NAMES = {
    'ai': 'ЖИ ұсынысы',
    'client': 'Клиенттер',
    'rate': 'Тарифтер',
    'account': 'Аккаунт',
    'report': 'Есеп',
}


def ai_form(token, values, compact=False):
    label = 'Жаттығу мақсаты'
    goal = field(label,'goal',values.get('goal',''),placeholder='Мысалы, жеке жаттықтырушымен дайындалғым келеді',
                 extra='maxlength="500"')
    budget = field('Абонементке бөлінген бюджет, ₸','budget',values.get('budget',''),'number',
                   placeholder='30 000',extra='min="0" step="1" inputmode="numeric"')
    classes = 'stack ai-form' + (' compact-form' if compact else '')
    return (f'<form method="post" action="/action/ai" class="{classes}">{hidden("csrf",token)}'
            f'{goal}{budget}<button type="submit" class="primary">Ұсыныс алу <span aria-hidden="true">↗</span></button></form>')


def ai_page(session, form, signed_in):
    previous = session.get('last_recommendation', {})
    values = form or previous
    editor = ('<section class="ai-editor"><h2>Тариф таңдау</h2>'
              '<p>Жаттығу мақсатыңызды сипаттап, бүкіл абонементке бөлген сомаңызды енгізіңіз.</p>'
              + ai_form(session['token'], values) + '</section>')
    if previous and not form:
        result = previous['result']
        plan = result.get('plan')
        title = plan['name'] if plan else 'Көмекшінің жауабы'
        footer = (link('Сұраныстар тарихы', '/history?kind=ai', 'back-link')
                  if signed_in else link('Клуб кабинетіне кіру', '/login', 'back-link'))
        panel = (f'<section class="ai-result" aria-live="polite"><span class="spark" aria-hidden="true">✦</span>'
                 f'<p class="result-label">ЖИ ұсынысы</p><h2>{e(title)}</h2><p>{e(result["message"])}</p>{footer}</section>')
    else:
        panel = ('<section class="ai-guide"><span class="spark" aria-hidden="true">✦</span><h2>Мақсат мысалдары</h2>'
                 '<p>Мысалды таңдасаңыз, ол мақсат өрісіне қойылады.</p><div class="example-list">'
                 + ''.join(f'<button type="button" data-goal="{e(goal)}">{e(goal)} <span aria-hidden="true">↗</span></button>'
                           for goal in ['Жеке жаттықтырушымен дайындалғым келеді','Өз бетімше жаттыққым келеді','Жалпы дене дайындығымды жақсартқым келеді'])
                 + '</div></section>')
    return '<div class="assistant-grid">' + editor + panel + '</div>'


def history_page(db, account_id, query):
    text = query.get('q', '').strip()[:500]
    kind = query.get('kind', '')
    if kind not in KIND_NAMES:
        kind = ''
    entries = reporting.history(db, account_id, query=text, kind=kind)
    fields = field('Іздеу', 'q', text, required=False, placeholder='Мақсат, әрекет немесе нәтиже')
    fields += field('Әрекет түрі', 'kind', kind, choices=[('', 'Барлығы'), *KIND_NAMES.items()],
                    required=False)
    body = (f'<section><form class="stack" action="/history" method="get"><div class="pick">'
            f'{fields}</div><div class="fit-actions"><button class="primary">Іздеу</button>'
            f'{link("Тазалау", "/history", "secondary")}</div></form></section>')
    if not entries:
        return body + '<section><p>Осы шарттарға сәйкес келетін әрекет табылмады.</p></section>'
    rows = ''.join(
        f'<tr><td>{e(item["created_at"])}</td><td>{e(KIND_NAMES.get(item["kind"], item["kind"]))}</td>'
        f'<td>{e(item["detail"])}</td><td>{e(item["result"] or "—")}</td></tr>'
        for item in entries
    )
    return (body + '<section><div class="table-wrap"><table class="activity"><thead>'
            '<tr><th>Уақыт</th><th>Түрі</th><th>Әрекет</th><th>Нәтиже</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div></section>')


def reports_page(session, values):
    body = ('<section><h2>Есепті қарау және жүктеу</h2>'
            '<p>Клубтың ағымдағы көрсеткіштері мен аккаунттың әрекеттер тарихын сақтаңыз.</p>'
            '<div class="fit-actions">'
            + link('Есепті қарау', '/report-preview', 'primary')
            + link('HTML жүктеу', '/export?format=html', 'secondary')
            + link('CSV жүктеу', '/export?format=csv', 'secondary') + '</div></section>')
    recipient = field('Алушының электрондық поштасы', 'recipient', values.get('recipient', ''),
                      'email', placeholder='name@example.kz')
    fmt = field('Тіркеме пішімі', 'format', values.get('format', 'html'),
                choices=[('html', 'HTML'), ('csv', 'CSV')])
    delivery = ('Демо режимінде хат жергілікті demo_mail бумасына жазылады.'
                if is_demo() else 'SMTP режимі қосылған. Хат көрсетілген алушыға жіберіледі.')
    return (body + '<section><h2>Электрондық поштаға жіберу</h2>'
            f'<p>{delivery}</p><form action="/action/send-report" method="post" class="stack">'
            f'{hidden("csrf",session["token"])}<div class="pick">{recipient}{fmt}</div>'
            '<button class="primary">Есепті жіберу</button></form></section>')
