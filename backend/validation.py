"""Reproducible AI scenarios; these fixtures never modify the club database."""
from .recommend import recommend_rates

def ai_dataset_checks(actual_rates):
    catalog=[dict(r) for r in actual_rates]
    independent=[r for r in catalog if r['coaching']==0]
    custom=[{'id':101,'name':'Базалық','price':19000,'days':30,'coaching':0},
            {'id':102,'name':'Жеке 2','price':28000,'days':30,'coaching':2},
            {'id':103,'name':'Кеңейтілген','price':50000,'days':60,'coaching':8}]
    # The first case reflects the current database, including edited tariffs.
    possible=[r for r in catalog if r['coaching']>0 and r['price']<=30000]
    expected=(min(possible,key=lambda p:(-p['coaching'],p['price'],-p['days'],p['id']))['name']
              if possible else None)
    first_status=('no_plans' if not catalog else
                  'over_budget' if not any(r['price']<=30000 for r in catalog) else
                  'recommended' if possible else
                  'no_plans' if not any(r['coaching'] for r in catalog) else 'over_budget')
    independent_status=('over_budget' if independent and min(r['price'] for r in independent)>30000 else 'no_plans')
    cases=[('1. Қолданыстағы тарифтер',catalog,first_status,expected),
           ('2. Жеке сабақсыз тарифтер',independent,independent_status,None),
           ('3. Жаңа клубтың үш тарифі',custom,'recommended','Жеке 2')]
    rows=[]
    for title,rates,status,plan in cases:
        result=recommend_rates(rates,'Маған жеке бапкер керек',30000)
        chosen=result['plan']['name'] if result['plan'] else None
        rows.append({'dataset':title,'catalog':rates,'budget':30000,'expected_status':status,
                     'expected_plan':plan,'actual_status':result['status'],'actual_plan':chosen,
                     'passed':result['status']==status and chosen==plan,'explanation':result['message']})
    return rows
