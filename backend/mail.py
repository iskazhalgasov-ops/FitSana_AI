"""Recovery and report mail, sent via a local demonstration mailbox or SMTP."""

import configparser
import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def config():
    parser = configparser.ConfigParser(interpolation=None)
    path = Path(os.environ.get('FITCENTER_MAIL_CONFIG', ROOT / 'mail.ini'))
    parser.read(path, encoding='utf-8-sig')
    return parser['mail'] if parser.has_section('mail') else {}


def is_demo():
    return config().get('mode', 'demo').strip().lower() == 'demo'


def deliver(msg, *, recovery_text=None):
    """Return the local .eml path in demo mode, or None after SMTP accepts mail."""
    cfg = config()
    mode = cfg.get('mode', 'demo').strip().lower()
    msg['From'] = cfg.get('sender') or 'fitsana@localhost'
    if mode == 'demo':
        folder = Path(os.environ.get('FITCENTER_OUTBOX', ROOT / 'demo_mail'))
        try:
            folder.mkdir(parents=True, exist_ok=True)
            token = secrets.token_hex(10)
            path = folder / (token + '.eml')
            temporary = folder / (token + '.part')
            temporary.write_bytes(msg.as_bytes(policy=SMTP))
            temporary.replace(path)
            if recovery_text is not None:
                last = folder / (token + '.txt')
                last.write_text(recovery_text, encoding='utf-8-sig')
                last.replace(folder / 'SONGY_HAT.txt')
            return path
        except OSError as exc:
            raise ValueError('Демо-хатты сақтау мүмкін болмады. Бумаға жазу рұқсатын тексеріңіз.') from exc

    if mode != 'smtp' or not cfg.get('host') or not cfg.get('sender'):
        raise ValueError('mail.ini ішіндегі SMTP параметрлерін тексеріңіз.')
    tls = cfg.get('tls', 'starttls').lower()
    if tls not in ('starttls', 'ssl'):
        raise ValueError('SMTP үшін STARTTLS немесе SSL таңдаңыз.')
    try:
        port = int(cfg.get('port', '465' if tls == 'ssl' else '587'))
        context = ssl.create_default_context()
        if tls == 'ssl':
            server = smtplib.SMTP_SSL(cfg['host'], port, timeout=8, context=context)
        else:
            server = smtplib.SMTP(cfg['host'], port, timeout=8)
        with server:
            if tls == 'starttls':
                server.starttls(context=context)
            if cfg.get('username'):
                password = os.environ.get('FITCENTER_SMTP_PASSWORD')
                if not password:
                    raise ValueError('FITCENTER_SMTP_PASSWORD мәнін орнатыңыз.')
                server.login(cfg['username'], password)
            server.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        raise ValueError('Пошта серверіне қосылу немесе хат жіберу сәтсіз. SMTP параметрлерін тексеріңіз.') from exc
    return None


def send_code(recipient, code):
    msg = EmailMessage()
    msg['Subject'] = 'FitSana AI — құпиясөзді қалпына келтіру'
    msg['To'] = recipient
    msg.set_content(f'FitSana AI растау коды: {code}\nКод 10 минутқа жарамды.')
    deliver(msg, recovery_text=f'Кімге: {recipient}\n' + msg.get_content())
