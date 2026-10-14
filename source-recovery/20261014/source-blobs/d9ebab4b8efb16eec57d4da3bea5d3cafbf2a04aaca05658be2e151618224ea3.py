import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).parents[1] / 'run_pilot.py'
module = None
if path.exists():
    spec = importlib.util.spec_from_file_location('pilot_runner', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)


class PilotTests(unittest.TestCase):
    def fn(self, name):
        fn = getattr(module, name, None)
        self.assertTrue(callable(fn), 'Missing pilot behavior: ' + name)
        return fn

    def test_seventh_generation_is_refused_before_reservation(self):
        reserve = self.fn('reserve_cost')
        with self.assertRaises(ValueError):
            reserve(2000, .1, 6, 1)

    def test_budget_exhaustion_is_refused(self):
        reserve = self.fn('reserve_cost')
        with self.assertRaises(ValueError):
            reserve(2000, .96, 1, 1)

    def test_conservative_reservation_covers_output_and_audio_input(self):
        cost = self.fn('reserve_cost')(2000, 0, 0, 1)
        self.assertAlmostEqual(cost, .056832, places=8)

    def test_natural_pair_order_consistency_maps_actual_audio_ids(self):
        score = self.fn('score_reviews')
        truth = {'natural':[{'clip_id':'old','version':'v5'},{'clip_id':'new','version':'v6'}], 'controls':[]}
        rows = [{'a':'old','b':'new','report':{'preference':'B','findings':[]}},
                {'a':'new','b':'old','report':{'preference':'A','findings':[]}}]
        result = score(rows, truth)
        self.assertEqual(result['natural_pair_consistent_preference'], 'v6')
        self.assertFalse(result['professional_qualified'])

    def test_criticizing_base_does_not_count_as_control_detection(self):
        score = self.fn('score_reviews')
        truth = {'natural':[], 'controls':[{'clip_id':'bad','issue_type':'inserted_silence', 'start_seconds':13.92,'end_seconds':14.17}]}
        rows = [{'a':'bad','b':'base','report':{'preference':'B','findings':[{'clip':'B','issue_type':'timing_gap', 'start_seconds':13.9,'end_seconds':14.2}]}}]
        result = score(rows, truth)
        self.assertFalse(result['controls'][0]['localized_category_detection'])

    def test_detection_requires_category_and_time_on_control(self):
        score = self.fn('score_reviews')
        truth = {'natural':[], 'controls':[{'clip_id':'bad','issue_type':'abrupt_level_dip', 'start_seconds':13.92,'end_seconds':14.92}]}
        rows = [{'a':'bad','b':'base','report':{'preference':'B','findings':[{'clip':'A','issue_type':'energy_drop', 'start_seconds':13.5,'end_seconds':15.0}]}}]
        result = score(rows, truth)
        self.assertTrue(result['controls'][0]['localized_category_detection'])
        self.assertTrue(result['controls'][0]['preferred_unmodified_base'])

    def test_uncertain_preference_does_not_earn_consistency(self):
        score = self.fn('score_reviews')
        truth = {'natural':[{'clip_id':'old','version':'v5'},{'clip_id':'new','version':'v6'}], 'controls':[]}
        rows = [{'a':'old','b':'new','report':{'preference':'B','uncertain':True,'findings':[]}},
                {'a':'new','b':'old','report':{'preference':'A','uncertain':True,'findings':[]}}]
        result = score(rows, truth)
        self.assertIsNone(result['natural_pair_consistent_preference'])

    def test_whole_clip_finding_is_not_localized_detection(self):
        score = self.fn('score_reviews')
        truth = {'natural':[], 'controls':[{'clip_id':'bad','issue_type':'inserted_silence', 'start_seconds':13.92,'end_seconds':14.17}]}
        rows = [{'a':'bad','b':'base','report':{'preference':'B','findings':[{'clip':'A','issue_type':'timing_gap', 'start_seconds':0,'end_seconds':24}]}}]
        result = score(rows, truth)
        self.assertFalse(result['controls'][0]['localized_category_detection'])

    def test_payment_recovery_keeps_failed_attempt_within_six_request_ceiling(self):
        plan = self.fn('payment_recovery_plan')
        ledger = {'status':'incomplete_pilot', 'reservations':[{'id':'pair-01','reserved_usd':.056832}],
                  'completed':[], 'safe_failure_message':'Reviewer HTTP failure (status 402); no automatic retry.'}
        requests = [{'id':'pair-01'},{'id':'pair-02'},{'id':'pair-03'},{'id':'pair-04'},
                    {'id':'pair-05'},{'id':'diagnostic-original-reference'}]
        kept = plan(ledger, requests)
        self.assertEqual([r['id'] for r in kept], ['pair-01','pair-02','pair-03','pair-04','diagnostic-original-reference'])
        self.assertEqual(len(kept) + len(ledger['reservations']), 6)

    def test_uncertain_transport_cannot_be_replayed_as_payment_recovery(self):
        plan = self.fn('payment_recovery_plan')
        ledger = {'status':'incomplete_pilot', 'reservations':[{'id':'pair-01','reserved_usd':.056832}],
                  'completed':[], 'safe_failure_message':'Reviewer transport failure; billing is uncertain; no automatic retry.'}
        with self.assertRaises(ValueError):
            plan(ledger, [{'id':'pair-01'}])


if __name__ == '__main__':
    unittest.main()
