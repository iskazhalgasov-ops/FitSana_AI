import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from .database import required
from .mail import send_code

ROLES=('Әкімші','Жаттықтырушы','Менеджер')
DUMMY_SALT=secrets.token_bytes(16)


def email_address(data):
    value=required(data,'email','Электронды поштаны енгізіңіз.',200).casefold()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',value):
        raise ValueError('Пошта мекенжайы дұрыс емес.')
    return value


def details(data):
    name=required(data,'name','Аты-жөніңізді енгізіңіз.')
    phone=required(data,'phone','Телефон нөмірін енгізіңіз.',30)
    if not re.fullmatch(r'[+\d ()-]+',phone) or not 7<=len(re.sub(r'\D','',phone))<=15:
        raise ValueError('Телефон нөмірі дұрыс емес.')
    role=data.get('role','')
    if role not in ROLES:raise ValueError('Рөліңізді таңдаңыз.')
    return name,email_address(data),phone,role


def digest(value,salt):
    return hashlib.pbkdf2_hmac('sha256',value.encode(),salt,600000)


def new_password(data):
    password=data.get('password','')
    if not 8<=len(password)<=128:raise ValueError('Құпиясөз ұзындығы 8–128 таңба болуы керек.')
    if password!=data.get('repeat'):raise ValueError('Құпиясөздер сәйкес келмейді.')
    salt=secrets.token_bytes(16)
    return salt,digest(password,salt)


def create_account(db,data):
    values=details(data)
    if not data.get('agree'):raise ValueError('Келісімді белгілеңіз.')
    salt,code=new_password(data)
    try:
        db.execute('INSERT INTO accounts(name,email,phone,role,salt,digest) VALUES(?,?,?,?,?,?)',(*values,salt,code))
    except sqlite3.IntegrityError:
        raise ValueError('Бұл пошта бұрын тіркелген.')


def login(db,data):
    email=data.get('email','').strip().casefold()
    row=db.execute('SELECT * FROM accounts WHERE email=?',(email,)).fetchone()
    candidate=digest(data.get('password',''),row['salt'] if row else DUMMY_SALT)
    if row is None or not hmac.compare_digest(candidate,row['digest']):
        raise ValueError('Пошта немесе құпиясөз қате.')
    return row


def update_profile(db,account,data):
    values=details(data)
    if values[1]!=account['email']:
        if not hmac.compare_digest(digest(data.get('old',''),account['salt']),account['digest']):
            raise ValueError('Поштаны өзгерту үшін қазіргі құпиясөзді енгізіңіз.')
        db.execute('DELETE FROM resets WHERE account=?',(account['id'],))
    try:
        db.execute('UPDATE accounts SET name=?,email=?,phone=?,role=? WHERE id=?',(*values,account['id']))
    except sqlite3.IntegrityError:
        raise ValueError('Бұл пошта бұрын тіркелген.')


def replace_password(db,uid,data):
    salt,code=new_password(data)
    db.execute('UPDATE accounts SET salt=?,digest=?,generation=generation+1 WHERE id=?',(salt,code,uid))
    db.execute('DELETE FROM resets WHERE account=?',(uid,))


def change_password(db,account,data):
    if not hmac.compare_digest(digest(data.get('old',''),account['salt']),account['digest']):
        raise ValueError('Ескі құпиясөз қате.')
    replace_password(db,account['id'],data)


def request_reset(db,data):
    email=email_address(data)
    row=db.execute('SELECT id FROM accounts WHERE email=?',(email,)).fetchone()
    if row is None:return
    old=db.execute('SELECT sent FROM resets WHERE account=?',(row['id'],)).fetchone()
    now=int(time.time())
    if old and now-old['sent']<60:return
    code=f'{secrets.randbelow(1000000):06d}'
    salt=secrets.token_bytes(16)
    db.execute('INSERT OR REPLACE INTO resets VALUES(?,?,?,?,?)',(row['id'],salt,digest(code,salt),now,5))
    send_code(email,code)


def reset_password(db,data):
    """False records a failed attempt. The caller commits it before responding."""
    email=email_address(data)
    entry=db.execute('SELECT r.* FROM resets r JOIN accounts a ON a.id=r.account WHERE a.email=?',(email,)).fetchone()
    if not entry or entry['remaining']<1 or time.time()-entry['sent']>=600:return False
    code=data.get('code','').strip()
    if not re.fullmatch('[0-9]{6}',code) or not hmac.compare_digest(digest(code,entry['salt']),entry['digest']):
        db.execute('UPDATE resets SET remaining=remaining-1 WHERE account=?',(entry['account'],))
        return False
    replace_password(db,entry['account'],data)
    return True
