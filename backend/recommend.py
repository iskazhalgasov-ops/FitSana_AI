"""Offline FitSana AI: labelled example classification plus budget-aware plan selection.

This small nearest-neighbour model recognises two training preferences. It does
not infer a coaching preference from fitness or medical goals alone.
"""
import math
import re
from collections import Counter
from functools import lru_cache

# Short labelled examples in Kazakh, Russian and English. Text supplied by a
# user is classified in memory; it is never appended to this training set.
EXAMPLES = {
    'independent': (
        'Өз бетімше жаттығамын', 'Өзім жаттыққым келеді', 'Самостоятельно',
        'Жаттықтырушысыз жаттығу', 'Жеке сабақ керек емес',
        'Маған жаттықтырушы қажет емес', 'Маған тренер керек емес',
        'Тренерсіз залға барамын', 'Өзіме өзім бағдарлама жасаймын',
        'Жаттығуды жалғыз жасаймын', 'Тек залға кіру керек',
        'Өз бағдарламаммен жаттығамын', 'Жеке тренерсіз айналысамын',
        'Жаттықтырушымен айналысқым келмейді',
        'Хочу заниматься самостоятельно', 'Буду тренироваться сам',
        'Занимаюсь сама', 'Без тренера', 'Мне не нужен тренер',
        'Мне не нужны персональные занятия', 'Только доступ в зал',
        'Тренируюсь один по своей программе', 'Не хочу заниматься с тренером',
        'I train on my own', 'I want to work out alone', 'No personal trainer',
        'I do not want a coach', 'Gym access only', 'Self guided training',
        'I prefer independent workouts', 'Without a trainer',
    ),
    'coached': (
        'Жеке жаттықтырушымен айналысқым келеді', 'Маған жеке жаттықтырушы керек',
        'Тренер қажет', 'Жаттықтырушының көмегімен жаттығамын',
        'Тренермен жаттығу', 'Жеке сабақ алғым келеді', 'Жеке сабақтарға жазылғым келеді', 'Жеке сабақтар мен жаттықтырушы керек',
        'Маған жаттықтырушы қажет', 'Жаттықтырушы техника көрсетсін',
        'Жаттықтырушы керек', 'Маған жеке бапкер керек',
        'Жаттығуды бапкермен үйренгім келеді', 'Бапкердің бақылауы қажет',
        'Хочу заниматься с персональным тренером', 'Мне нужен тренер',
        'Нужны индивидуальные занятия', 'Хочу персональные тренировки',
        'Нужна помощь тренера', 'Хочу тренироваться под присмотром инструктора', 'С тренером',
        'Тренер должен показать технику', 'Персональный инструктор',
        'I want a personal trainer', 'I am looking for a coach',
        'I want guided sessions', 'I need coaching', 'Personal training',
        'I prefer instructor led workouts', 'A trainer should teach me technique',
        'I need individual lessons with a trainer',
    ),
}

# Shared gym vocabulary and function words provide little evidence about the
# preference. Keep negations, and keep full phrases for contexts such as
# "керек емес", "без тренера" and "no coach".
STOP = frozenset('''
мен менің маған келеді керек қажет зал залға фитнес жаттығу жаттығамын
барамын бүгін жаттыққым айналысамын айналысқым алғым істегім хочу мне нужен нужна нужны надо
заниматься тренироваться тренируюсь только фитнесзал в по
i am would like want to a the for my workouts work out need gym training fitness с на и емес жоқ келмейді без не without not no
'''.split())

# A negative modifier is informative only when its scope is coaching.
NO_COACH = re.compile(
    r'(?:жаттықтырушы|тренер|бапкер|сабақ)\w* (?:маған )?(?:керек емес|қажет емес|қажеті жоқ|айналысқым келмейді)'
    r'|(?:без|не (?:нужен|нужны)|не хочу заниматься с) (?:персональн\w+ )?(?:тренер|инструктор|заняти)\w*'
    r'|(?:without|no|not want) (?:a |an )?(?:personal )?(?:trainer|coach|instructor)'
)


def _features(text):
    tokens = re.findall(r'[^\W\d_]+', text.casefold(), flags=re.UNICODE)
    features = {}
    for first, second in zip(tokens, tokens[1:]):
        if first not in STOP or second not in STOP:
            features['pair:' + first + ' ' + second] = 1.4
    for word in tokens:
        if word in STOP:
            continue
        features['word:' + word] = 2.5
        # Subword matches help connect inflections of Kazakh and Russian words.
        padded = '^' + word + '$'
        for i in range(len(padded) - 3):
            features['gram:' + padded[i:i + 4]] = 0.42
    # Preserve coaching-specific negation without treating ‘not expensive’
    # as a preference against a trainer. The same feature is used in all languages.
    if NO_COACH.search(' '.join(tokens)):
        features['negated-coaching'] = 6.0
    return features


def _vector(features, idf):
    values = {k: weight * idf[k] for k, weight in features.items() if k in idf}
    norm = math.sqrt(sum(v * v for v in values.values()))
    return {k: v / norm for k, v in values.items()} if norm else {}


@lru_cache(maxsize=1)
def _model():
    documents = [(label, _features(sample))
                 for label, samples in EXAMPLES.items() for sample in samples]
    counts = Counter(k for _, features in documents for k in features)
    idf = {k: math.log((len(documents) + 1) / (freq + 1)) + 1
           for k, freq in counts.items()}
    return idf, [(label, _vector(features, idf)) for label, features in documents]


def _classify(text):
    idf, examples = _model()
    features = _features(text)
    query = _vector(features, idf)
    evidence = sum(key.startswith('gram:') for key in query)
    if not any(key.startswith('word:') for key in query) and evidence < 4:
        return None
    scores = {}
    for label in EXAMPLES:
        similarities = sorted(
            (sum(weight * vector.get(key, 0.0) for key, weight in query.items())
             for example_label, vector in examples if example_label == label),
            reverse=True)
        scores[label] = (similarities[0] + 0.35 * similarities[1]) / 1.35
    first, second = sorted(scores, key=scores.get, reverse=True)
    # Similarities are used as decision thresholds, not calibrated probabilities.
    if scores[first] < 0.25 or scores[first] - scores[second] < 0.09:
        return None
    return first


def _money(value):
    return f'{value:,}'.replace(',', ' ') + ' ₸'


def recommend_rates(plans, goal, budget):
    """Return {status, intent, plan, message}. Prices are for the entire plan."""
    if not isinstance(goal, str) or not goal.strip():
        raise ValueError('Жаттығу мақсатыңызды жазыңыз.')
    if len(goal)>500:
        raise ValueError('Мақсатты 500 таңбадан асырмай жазыңыз.')
    digits = re.sub(r'[\s\u00a0]', '', str(budget))
    if not re.fullmatch(r'[0-9]{1,12}', digits):
        raise ValueError('Абонементке бөлетін бюджетті теңгемен бүтін сан түрінде енгізіңіз.')
    budget = int(digits)
    rates = [dict(p) for p in plans]

    def result(status, message, intent=None, plan=None):
        return {'status': status, 'intent': intent, 'plan': plan, 'message': message}

    if not rates:
        return result('no_plans', 'Қазір тарифтер тізімі бос.')
    affordable = [rate for rate in rates if rate['price'] <= budget]
    if not affordable:
        minimum = min(rate['price'] for rate in rates)
        return result('over_budget',
                      'Осы бюджетке сай тариф табылмады. Ең төменгі баға — ' + _money(minimum) + '.')
    intent = _classify(goal)
    if intent is None:
        return result('clarify', 'Өз бетіңізше жаттығасыз ба, әлде жеке жаттықтырушы қажет пе? '
                      'Осы қалауыңызды мақсатқа қосып жазыңыз.')
    if intent == 'coached':
        offered = [rate for rate in rates if rate['coaching'] > 0]
        possible = [rate for rate in affordable if rate['coaching'] > 0]
        if not possible:
            if not offered:
                return result('no_plans', 'Қазір жеке сабақ қарастырылған тариф жоқ.', intent)
            minimum = min(rate['price'] for rate in offered)
            return result('over_budget',
                          'Жеке сабағы бар тариф бюджетке сыймайды. Мұндай тарифтің ең төменгі бағасы — '
                          + _money(minimum) + '.', intent)
        plan = min(possible, key=lambda p: (-p['coaching'], p['price'], -p['days'], p['id']))
        reason = 'Жеке жаттықтырушыны таңдадыңыз. Осы бюджетке сай тарифтердің ішінен жеке сабақ саны ең көп.'
    else:
        plan = min(affordable, key=lambda p: (p['price'], -p['days'], p['coaching'], p['id']))
        reason = 'Өз бетіңізше жаттығуды таңдадыңыз. Бюджетке сай ең арзан тариф ұсынылды.'
    details = (f"«{plan['name']}» — {_money(plan['price'])}, {plan['days']} күн. "
               f"Жеке сабақ саны — {plan['coaching']}.")
    return result('recommended', details + '\n' + reason, intent, plan)
