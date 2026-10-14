import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('budget', Path(__file__).parents[1] / 'budget.py')
budget = None
if Path(spec.origin).exists():
    budget = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(budget)


class BudgetTests(unittest.TestCase):
    def fixture(self):
        return ({'model': 'gemini-3.8-flash', 'completed': ['a'],
                 'reservations': [{'id': 'a', 'reserved_usd': .056832}]},
                {'a': {'id': 'a', 'usage': {'promptTokenCount': 100,
                    'candidatesTokenCount': 200, 'thoughtsTokenCount': 300,
                    'totalTokenCount': 600}}}, {'a': 'gemini-3.8-flash'})

    def run_case(self, ledger, reports, allowed):
        self.assertIsNotNone(budget, 'budget helper missing')
        return budget.account_ledger(ledger, reports, allowed)

    def test_complete_receipt_accounts_all_tokens_at_highest_rate_plus_slack(self):
        rows = self.run_case(*self.fixture())
        self.assertEqual(rows[0]['method'], 'provider_usage_bound')
        self.assertAlmostEqual(rows[0]['accounted_upper_usd'], .00609)

    def test_missing_thoughts_only_releases_when_total_proves_zero(self):
        ledger, reports, allowed = self.fixture()
        del reports['a']['usage']['thoughtsTokenCount']
        self.assertEqual(self.run_case(ledger, reports, allowed)[0]['method'], 'retained_unknown')
        reports['a']['usage']['totalTokenCount'] = 300
        self.assertEqual(self.run_case(ledger, reports, allowed)[0]['method'], 'provider_usage_bound')

    def test_malformed_or_missing_usage_retains_original_reservation(self):
        for field in ['promptTokenCount', 'candidatesTokenCount', 'thoughtsTokenCount', 'totalTokenCount']:
            for value in [True, -1, 1.5, '100', None]:
                ledger, reports, allowed = self.fixture()
                reports['a']['usage'][field] = value
                row = self.run_case(ledger, reports, allowed)[0]
                self.assertEqual(row['accounted_upper_usd'], .056832)
        for field in ['promptTokenCount', 'candidatesTokenCount', 'totalTokenCount']:
            ledger, reports, allowed = self.fixture()
            del reports['a']['usage'][field]
            self.assertEqual(self.run_case(ledger, reports, allowed)[0]['method'], 'retained_unknown')

    def test_id_model_completion_and_allowlist_must_match(self):
        for mutation in ['id', 'model', 'completed', 'allowed', 'unknown_rate']:
            ledger, reports, allowed = self.fixture()
            if mutation == 'id': reports['a']['id'] = 'wrong'
            if mutation == 'model': reports['a']['model'] = 'gemini-3.1-pro-preview'
            if mutation == 'completed': ledger['completed'] = []
            if mutation == 'allowed': allowed = {}
            if mutation == 'unknown_rate': ledger['model'] = allowed['a'] = 'unknown'
            self.assertEqual(self.run_case(ledger, reports, allowed)[0]['method'], 'retained_unknown')

    def test_failed_duplicate_is_not_released_twice(self):
        ledger, reports, allowed = self.fixture()
        ledger['reservations'].append(dict(ledger['reservations'][0]))
        rows = self.run_case(ledger, reports, allowed)
        self.assertEqual([r['method'] for r in rows], ['retained_unknown', 'provider_usage_bound'])

    def test_usage_bound_above_reserved_is_not_silently_capped(self):
        ledger, reports, allowed = self.fixture()
        reports['a']['usage'] = {'promptTokenCount': 100000, 'candidatesTokenCount': 0, 'totalTokenCount': 100000}
        with self.assertRaises(ValueError): self.run_case(ledger, reports, allowed)

    def test_invalid_reservation_refuses_accounting(self):
        for value in [True, -1, float('nan'), '1']:
            ledger, reports, allowed = self.fixture()
            ledger['reservations'][0]['reserved_usd'] = value
            with self.assertRaises(ValueError): self.run_case(ledger, reports, allowed)

    def test_pro_uses_frozen_twelve_dollar_rate(self):
        ledger, reports, allowed = self.fixture()
        ledger['model'] = allowed['a'] = 'gemini-3.1-pro-preview'
        row = self.run_case(ledger, reports, allowed)[0]
        self.assertAlmostEqual(row['accounted_upper_usd'], .019488)

    def test_current_receipt_requires_explicit_matching_model(self):
        ledger, reports, allowed = self.fixture()
        ledger['reservations'][0]['model'] = ledger['model']
        self.assertEqual(self.run_case(ledger, reports, allowed)[0]['method'], 'retained_unknown')
        reports['a']['model'] = ledger['model']
        self.assertEqual(self.run_case(ledger, reports, allowed)[0]['method'], 'provider_usage_bound')

    def test_missing_receipt_retains_every_token_reservation(self):
        ledger, _, allowed = self.fixture()
        self.assertEqual(self.run_case(ledger, {}, allowed)[0]['accounted_upper_usd'], .056832)

    def test_model_text_cannot_replace_numeric_provider_usage(self):
        ledger, reports, allowed = self.fixture()
        reports['a'].pop('usage')
        reports['a']['report'] = {'summary': 'I used600 tokens and costzero.'}
        self.assertEqual(self.run_case(ledger, reports, allowed)[0]['accounted_upper_usd'], .056832)


if __name__ == '__main__': unittest.main()
