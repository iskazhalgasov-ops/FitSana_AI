"""Local FitCenter records and account operations."""
import os
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

ACTIVE = 'Белсенді'
EXPIRED = 'Мерзімі біткен'
DB_PATH = Path(os.environ.get('FITCENTER_DB') or Path(__file__).resolve().parents[1]/'fitcenter_part1.sqlite3')


def connect():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.create_function('fold', 1, lambda value: str(value).casefold())
    db.execute('PRAGMA foreign_keys = ON')
    return db


def initialize():
    # sqlite3.Connection's context manager commits but does not close the file.
    with closing(connect()) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS rates (
          id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, description TEXT NOT NULL,
          price INTEGER NOT NULL CHECK(price >= 0), days INTEGER NOT NULL CHECK(days > 0), coaching INTEGER NOT NULL DEFAULT 0 CHECK(coaching>=0));
        CREATE TABLE IF NOT EXISTS clients (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, rate_id INTEGER NOT NULL REFERENCES rates,
          start TEXT NOT NULL, end TEXT NOT NULL, status TEXT NOT NULL, price INTEGER NOT NULL,
          days INTEGER NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS accounts (
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, phone TEXT NOT NULL,
          role TEXT NOT NULL, salt BLOB NOT NULL, digest BLOB NOT NULL, generation INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS resets (account INTEGER PRIMARY KEY REFERENCES accounts ON DELETE CASCADE,
          salt BLOB NOT NULL, digest BLOB NOT NULL, sent INTEGER NOT NULL, remaining INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone():
            return
        db.executemany('INSERT INTO rates VALUES (?,?,?,?,?,?)', [
            (1, 'Стандарт', 'Өз бетінше тұрақты жаттығуға арналған', 18000, 30, 0),
            (2, 'Премиум', 'Барлық қызметтер және жаттықтырушы қолдауы', 30000, 30, 4)])
        today = date.today()
        members = [('Айдана Серік',1,1),('Дана Омар',1,0),('Алия Бек',2,2),
                   ('Нұрбек Әли',1,9),('Әсел Мұрат',2,16),('Санжар Еркін',1,20),
                   ('Мадина Асқар',1,25),('Арман Болат',1,-1),('Меруерт Асан',2,-3),('Ерлан Омар',1,-5)]
        for index,(name,rate,delta) in enumerate(members):
            end = today + timedelta(days=delta)
            start = end - timedelta(days=29)
            created = today if index < 2 else min(start,today-timedelta(days=8))
            db.execute('INSERT INTO clients VALUES(NULL,?,?,?,?,?,?,?,?)',
                       (name,rate,str(start),str(end),ACTIVE if delta>=0 else EXPIRED,
                        18000 if rate==1 else 30000,30,str(created)))
        db.execute("INSERT INTO settings VALUES('initialized','1')")


def all_clients(db):
    sql = """SELECT c.*, r.name AS rate FROM clients c JOIN rates r ON c.rate_id=r.id ORDER BY c.id"""
    rows = [dict(r) for r in db.execute(sql)]
    for row in rows:
        if row['end'] < date.today().isoformat():
            row['status'] = EXPIRED
    return rows


def must_row(db, table, key):
    if table not in ('clients', 'rates'):
        raise ValueError('Кесте табылмады.')
    row = db.execute(f'SELECT * FROM {table} WHERE id=?',(key,)).fetchone()
    if row is None:
        raise ValueError('Жазба табылмады.')
    return row


def required(data, key, msg, limit=150):
    value = data.get(key,'').strip()
    if not value or len(value)>limit:
        raise ValueError(msg)
    return value


def save_client(db, data):
    name = required(data,'name','Клиенттің аты жөнін енгізіңіз.')
    rate = must_row(db,'rates',data.get('rate'))
    try:
        start, end = (date.fromisoformat(data[k]) for k in ('start','end'))
    except (KeyError, ValueError):
        raise ValueError('Басталу және аяқталу күндерін таңдаңыз.')
    if end < start:
        raise ValueError('Аяқталу күні басталу күнінен бұрын болмауы керек.')
    status = data.get('status')
    if status not in (ACTIVE,EXPIRED):
        raise ValueError('Абонемент күйін таңдаңыз.')
    values = (name,rate['id'],str(start),str(end),status)
    if data.get('id'):
        old = must_row(db,'clients',data['id'])
        terms = (old['price'],old['days']) if old['rate_id']==rate['id'] else (rate['price'],rate['days'])
        db.execute('UPDATE clients SET name=?,rate_id=?,start=?,end=?,status=?,price=?,days=? WHERE id=?',
                   (*values,*terms,old['id']))
        return old['id']
    return db.execute('INSERT INTO clients VALUES(NULL,?,?,?,?,?,?,?,?)',
                      (*values,rate['price'],rate['days'],str(date.today()))).lastrowid


def renew_client(db, key):
    row = must_row(db,'clients',key)
    rate = must_row(db,'rates',row['rate_id'])
    old_end = date.fromisoformat(row['end'])
    first_day = max(date.today(), old_end + timedelta(days=1))
    end = first_day + timedelta(days=rate['days']-1)
    db.execute('UPDATE clients SET end=?,status=?,price=?,days=? WHERE id=?',
               (str(end),ACTIVE,rate['price'],rate['days'],key))


def save_rate(db, data):
    name = required(data,'name','Тариф атауын енгізіңіз.',65)
    desc = required(data,'description','Сипаттаманы енгізіңіз.',180)
    try:
        price, days = int(data['price']), int(data['days'])
        if not 0<=price<=100000000 or not 1<=days<=3650:
            raise ValueError
    except (ValueError,KeyError):
        raise ValueError('Баға мен мерзімді дұрыс енгізіңіз (1–3650 күн).')
    try:
        coaching = int(data.get('coaching', 0))
        if not 0 <= coaching <= 365: raise ValueError
    except ValueError:
        raise ValueError('Жаттықтырушымен сабақ санын дұрыс енгізіңіз.')
    values=(name,desc,price,days,coaching)
    try:
        if data.get('id'):
            must_row(db,'rates',data['id'])
            db.execute('UPDATE rates SET name=?,description=?,price=?,days=?,coaching=? WHERE id=?',(*values,data['id']))
        else:
            db.execute('INSERT INTO rates VALUES(NULL,?,?,?,?,?)',values)
    except sqlite3.IntegrityError:
        raise ValueError('Мұндай тариф бар.')
