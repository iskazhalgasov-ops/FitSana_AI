"""Run from the FitSana_AI folder: python -m unittest discover -s tests -v."""
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend import database
from backend.recommend import recommend_rates


class TariffDatasetTests(unittest.TestCase):
    goal = 'Жеке жаттықтырушымен жаттыққым келеді'
    budget = 30_000

    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as folder:
            with patch.object(database, 'DB_PATH', Path(folder) / 'test.sqlite3'):
                database.initialize()
                with closing(database.connect()) as db:
                    cls.rates = [dict(row) for row in db.execute('SELECT * FROM rates ORDER BY id')]

    def test_seeded_club_recommends_coaching_at_budget_limit(self):
        result = recommend_rates(self.rates, self.goal, self.budget)
        self.assertEqual(result['status'], 'recommended')
        self.assertEqual(result['intent'], 'coached')
        self.assertEqual(result['plan']['name'], 'Премиум')
        self.assertEqual(result['plan']['price'], self.budget)
        self.assertEqual(result['plan']['coaching'], 4)

    def test_club_without_any_tariffs_returns_empty_catalog(self):
        result = recommend_rates([], self.goal, self.budget)
        self.assertEqual(result['status'], 'no_plans')
        self.assertIsNone(result['plan'])
        self.assertIn('тізімі бос', result['message'])

    def test_club_with_only_standard_does_not_substitute_a_coachless_tariff(self):
        standard_only = [rate for rate in self.rates if rate['name'] == 'Стандарт']
        self.assertEqual(len(standard_only), 1)
        result = recommend_rates(standard_only, self.goal, self.budget)
        self.assertEqual(result['status'], 'no_plans')
        self.assertEqual(result['intent'], 'coached')
        self.assertIsNone(result['plan'])
        self.assertIn('жеке сабақ', result['message'])


if __name__ == '__main__':
    unittest.main()
