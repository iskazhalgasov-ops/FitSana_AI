"""Search, group statistics and weighted comparison for the fitness centre."""
from datetime import date
from .database import ACTIVE, EXPIRED


def filter_clients(db, text='', rate='', status='', sort='id', reverse=False):
    columns={'id':'id','name':'fold(name)','rate':'fold(rate)','status':'status','end':'end'}
    order=columns.get(sort,'id')
    direction='DESC' if reverse else 'ASC'
    query=f"""
      WITH members AS (
          SELECT c.id,c.name,c.rate_id,r.name AS rate,c.start,c.end,
                 CASE WHEN c.end < ? THEN ? ELSE c.status END AS status
          FROM clients c JOIN rates r ON c.rate_id=r.id
      )
      SELECT * FROM members
      WHERE instr(fold(name),fold(?))>0 AND (?='' OR rate_id=?)
        AND (?='' OR status=?)
      ORDER BY {order} {direction},id
    """
    args=(str(date.today()),EXPIRED,text,rate,rate,status,status)
    return [dict(row) for row in db.execute(query,args)]


def statistics(db):
    query="""
      SELECT r.name,COUNT(c.id) AS total,
             SUM(CASE WHEN c.status=? AND c.end>=? THEN 1 ELSE 0 END) AS active,
             COALESCE(SUM(c.price),0) AS amount
      FROM rates r LEFT JOIN clients c ON c.rate_id=r.id
      GROUP BY r.id,r.name ORDER BY r.id
    """
    return [dict(row) for row in db.execute(query,(ACTIVE,str(date.today())))]


def compare(plans, weights):
    """Min–max normalization. Lower price and higher duration/coaching are better."""
    if len(plans)<2:
        raise ValueError('Салыстыру үшін кемінде екі тариф таңдаңыз.')
    if len(weights)!=3 or any(not 0<=w<=100 for w in weights) or not sum(weights):
        raise ValueError('Салмақтар 0–100 арасында болсын. Кемінде бір салмақ нөлден үлкен болуы керек.')
    scores={p['id']:0.0 for p in plans}
    for key, weight in zip(('price','days','coaching'),weights):
        low=min(p[key] for p in plans)
        high=max(p[key] for p in plans)
        for p in plans:
            norm=1.0
            if low!=high:
                norm=((high-p[key]) if key=='price' else (p[key]-low))/(high-low)
            scores[p['id']]+=weight*norm
    return sorted([(p,100*scores[p['id']]/sum(weights)) for p in plans],
                  key=lambda item:(-item[1],item[0]['id']))
