"""Account-scoped history, club statistics, file export and delivery."""

import csv
import re
from datetime import datetime, timezone, timedelta
from email.errors import HeaderParseError
from email.headerregistry import Address
from email.message import EmailMessage
from html import escape
from io import StringIO

from . import analysis, mail

KINDS = {'ai': 'AI ұсынысы', 'client': 'Клиент', 'rate': 'Тариф',
         'account': 'Аккаунт', 'report': 'Есеп'}
LOCAL_TIME = timezone(timedelta(hours=5))
STAT_FIELDS = ('Тариф', 'Клиент', 'Белсенді', 'Мерзімі біткен', 'Шарттардың сомасы (₸)')
HISTORY_FIELDS = ('Күні мен уақыты (UTC+5)', 'Түрі', 'Әрекет немесе сұраныс', 'Нәтиже')


def _ensure_history(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS activity_history (
            id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL
                REFERENCES accounts(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL, kind TEXT NOT NULL,
            detail TEXT NOT NULL, result TEXT NOT NULL
        )
    """)
    db.execute("""CREATE INDEX IF NOT EXISTS history_by_account
                  ON activity_history(account_id, id DESC)""")


def record(db, account_id, kind, detail, result=''):
    """Write alongside the triggering action in the caller's transaction."""
    _ensure_history(db)
    return db.execute("""INSERT INTO activity_history
        (account_id, created_at, kind, detail, result)
        VALUES (?, ?, ?, ?, ?)""",
        (account_id, datetime.now(LOCAL_TIME).isoformat(sep=' ', timespec='seconds'),
         kind, str(detail), str(result))).lastrowid


def history(db, account_id, query='', kind=''):
    _ensure_history(db)
    rows = db.execute("""
        SELECT id, created_at, kind, detail, result FROM activity_history
        WHERE account_id = ? AND (? = '' OR kind = ?)
          AND instr(fold(created_at || ' ' || detail || ' ' || result), fold(?)) > 0
        ORDER BY id DESC
    """, (account_id, kind, kind, query.strip()))
    return [dict(row) for row in rows]


def _report_rows(db, account_id):
    stats = [(r['name'], r['total'], r['active'], r['total'] - r['active'], r['amount'])
             for r in analysis.statistics(db)]
    sums = tuple(sum(row[i] for row in stats) for i in range(1, 5))
    stats.append(('Барлығы',) + sums)
    events = [(row['created_at'][:19], KINDS.get(row['kind'], row['kind']),
               row['detail'], row['result']) for row in history(db, account_id)]
    return stats, events


def _csv_cell(value):
    if isinstance(value, str) and (value.lstrip().startswith(('=', '+', '-', '@'))
                                   or value.startswith(('\t', '\r', '\n'))):
        return "'" + value
    return value


def _csv_bytes(stats, events):
    out = StringIO(newline='')
    writer = csv.writer(out)
    for row in [('Тарифтер бойынша статистика',), STAT_FIELDS, *stats, (),
                ('Қызметкердің әрекеттері',), HISTORY_FIELDS, *events]:
        writer.writerow([_csv_cell(value) for value in row])
    return out.getvalue().encode('utf-8-sig')


def _html_table(fields, rows):
    headings = ''.join('<th scope="col">' + escape(c) + '</th>' for c in fields)
    body = []
    for row in rows:
        values = ''.join('<td>' + escape(str(v)) + '</td>' for v in row)
        body.append('<tr>' + values + '</tr>')
    if not body:
        body.append(f'<tr><td colspan="{len(fields)}">Сақталған әрекет жоқ.</td></tr>')
    return '<table><thead><tr>' + headings + '</tr></thead><tbody>' + ''.join(body) + '</tbody></table>'


def _html_bytes(stats, events, when, author):
    style = """
      body{font:16px/1.5 system-ui,sans-serif;color:#17372d;margin:32px auto;padding:0 16px;max-width:1000px}
      h1{font-size:28px}h2{font-size:20px;margin-top:28px}p{color:#42574d}table{width:100%;border-collapse:collapse}
      th,td{text-align:left;border:1px solid #c8d5ce;padding:7px;vertical-align:top;overflow-wrap:anywhere;white-space:pre-line}
      th{background:#eaf4ed} @media print {body{max-width:none;margin:0}tr{break-inside:avoid}}
    """
    meta = f'{when:%d.%m.%Y %H:%M} (UTC+5) · {escape(author)}'
    html = ('<!doctype html><html lang="kk"><meta charset="UTF-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>FitSana AI есебі</title><style>' + style + '</style>'
            '<main><h1>FitSana AI есебі</h1><p>' + meta + '</p>'
            '<h2>Тарифтер бойынша статистика</h2>' + _html_table(STAT_FIELDS, stats)
            + '<h2>Қызметкердің әрекеттері және AI нәтижелері</h2>'
            + _html_table(HISTORY_FIELDS, events) + '</main></html>')
    return html.encode('utf-8')


def export_report(db, account_id, fmt='html'):
    """Return a safe filename, encoded bytes and MIME type for one report."""
    if fmt not in ('html', 'csv'):
        raise ValueError('HTML немесе CSV пішімін таңдаңыз.')
    account = db.execute('SELECT name FROM accounts WHERE id=?', (account_id,)).fetchone()
    if account is None:
        raise ValueError('Қызметкердің аккаунты табылмады.')
    stats, events = _report_rows(db, account_id)
    when = datetime.now(LOCAL_TIME)
    name = f'FitSana_report_{when:%Y%m%d_%H%M%S}.{fmt}'
    if fmt == 'csv':
        return name, _csv_bytes(stats, events), 'text/csv'
    return name, _html_bytes(stats, events, when, account['name']), 'text/html'


def _recipient(address):
    value = str(address or '')
    if any(c in value for c in '\r\n') or len(value) > 254:
        raise ValueError('Алушының электрондық пошта мекенжайын дұрыс енгізіңіз.')
    try:
        cleaned = value.strip()
        if not cleaned or any(c.isspace() for c in cleaned):
            raise ValueError
        parsed = Address(addr_spec=cleaned)
        labels = parsed.domain.split('.')
        domain_part = r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?'
        if (not 1 <= len(parsed.username) <= 64 or len(labels) < 2
                or not all(re.fullmatch(domain_part, part) for part in labels)):
            raise ValueError
    except (ValueError, HeaderParseError) as exc:
        raise ValueError('Алушының электрондық пошта мекенжайын дұрыс енгізіңіз.') from exc
    return parsed


def email_report(db, account_id, recipient, fmt='html'):
    """Deliver on explicit user request; demo mode writes an .eml with an attachment."""
    address = _recipient(recipient)
    filename, content, mime = export_report(db, account_id, fmt)
    msg = EmailMessage()
    msg['Subject'] = 'FitSana AI — фитнес орталығының есебі'
    msg['To'] = address
    msg.set_content('Сәлеметсіз бе! Клуб статистикасы мен қызметкер әрекеттерінің есебі қоса берілген.')
    main_type, sub_type = mime.split('/', 1)
    msg.add_attachment(content, maintype=main_type, subtype=sub_type, filename=filename,
                       params={'charset': 'utf-8'})
    path = mail.deliver(msg)
    if path is None:
        notice = 'Пошта сервері есепті қабылдады.'
    else:
        notice = 'Есеп тіркелген демо-хат сақталды: ' + path.name
    record(db, account_id, 'report', str(address), notice)
    return notice
