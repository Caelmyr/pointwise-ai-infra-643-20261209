"""Regression tests for the protocol-compliance fixes.

Covers the exact one-sided conditional paired tail, the joint-alpha budget
plan, first-request model selection for unguarded slices, and the two
scenario replays called out in the task brief.
"""
from fractions import Fraction
from math import comb
import unittest

from lookout.control import policy
from lookout.evidence.paired import Counts
from lookout.evidence.scoring import probability
from lookout.protocol import parse_study
from tests.test_session import session_receipts
from tools.replay import initial, public_example


class TestExactConditionalTail(unittest.TestCase):
    def test_mixed_directions_use_full_binomial_tail(self):
        # examples/pair-direction.ndjson: five adverse of eight discordant
        # observations.  The naive 1/2**worse formula reported 1/32 and
        # falsely stopped; the exact conditional tail is 93/256 > 1/20.
        self.assertEqual(probability(Counts(5, 3, 0)), Fraction(93, 256))
        self.assertGreater(Fraction(93, 256), Fraction(1, 20))

    def test_tail_matches_brute_force(self):
        for discordant, worse in [(0, 0), (1, 0), (1, 1), (5, 2), (8, 5), (98, 98), (352, 176)]:
            expected = Fraction(sum(comb(discordant, k) for k in range(worse, discordant + 1)), 1 << discordant)
            self.assertEqual(probability(Counts(worse, discordant - worse, 0)), expected)

    def test_agreements_do_not_change_conditional_tail(self):
        for agreements in (0, 1, 5, 1024):
            self.assertEqual(probability(Counts(8, 0, agreements)), Fraction(1, 256))


class TestJointBudgetPlan(unittest.TestCase):
    def test_guarded_study_pledges_within_joint_alpha(self):
        study = parse_study(initial('guarded', {'east': [5], 'spare': [4], 'west': [5]}, '1/20'))
        plan = policy.plan(study)
        self.assertLessEqual(plan.exposure(), study.alpha)
        self.assertEqual(plan.wire(), {'east': ['1/20'], 'spare': ['0'], 'west': ['0']})
        self.assertEqual(plan.first_active(), {'east'})

    def test_single_equality_guard_keeps_full_limit(self):
        study = parse_study(initial('study', {'east': [5]}, '1/32'))
        plan = policy.plan(study)
        self.assertEqual(plan.wire(), {'east': ['1/32']})
        self.assertEqual(plan.exposure(), Fraction(1, 32))

    def test_unattainable_first_cohort_is_inactive(self):
        study = parse_study(initial('study', {'east': [4]}, '1/20'))
        plan = policy.plan(study)
        self.assertEqual(plan.first_active(), set())
        self.assertEqual(plan.exposure(), Fraction(0))
        self.assertEqual(plan.wire(), {'east': ['0']})

    def test_every_positive_first_level_is_independently_redeemable(self):
        study = parse_study(initial('study', {'a': [3, 5], 'b': [1, 2], 'c': [2048, 1]}, '1/7'))
        plan = policy.plan(study)
        for name, levels in plan.wire().items():
            sizes = dict((c.name, c.stages) for c in study.slices)[name]
            for level, size in zip(levels, sizes, strict=True):
                if Fraction(level) > 0:
                    self.assertLessEqual(Fraction(1, 1 << size), Fraction(level))


class TestScenarioReplays(unittest.TestCase):
    def test_pair_direction_reading_and_models(self):
        receipts = session_receipts(list(public_example('pair-direction')))
        looked = next(row for row in receipts if row['status'] == 'looked')
        self.assertEqual(looked['slices']['east']['p'], '93/256')
        self.assertEqual(looked['newly_stopped'], [])
        self.assertEqual(looked['stopped'], [])
        routes = [row for row in receipts if row['status'] == 'routed' and not row['replayed']]
        self.assertEqual([row['model'] for row in routes], ['shadow', 'shadow'])

    def test_guarded_routing_and_stop_are_compliant(self):
        receipts = session_receipts(list(public_example('guarded')))
        opened = next(row for row in receipts if row['status'] == 'opened')
        self.assertLessEqual(Fraction(opened['protection']['pledged']), Fraction(opened['alpha']))
        self.assertEqual(opened['guarded'], ['east'])
        routes = {row['token']: row for row in receipts if row['status'] == 'routed' and not row['replayed']}
        self.assertEqual(routes['r0']['model'], 'shadow')   # activated guard, first request
        self.assertEqual(routes['r1']['model'], 'production')  # west not funded
        self.assertEqual(routes['r2']['model'], 'production')  # spare cannot attain at alpha
        looked = next(row for row in receipts if row['status'] == 'looked')
        self.assertEqual(looked['slices']['east']['p'], '1/32')
        self.assertEqual(looked['newly_stopped'], ['east'])
        self.assertEqual(routes['r3']['model'], 'production')  # stop reached -> production
        self.assertEqual(routes['r4']['model'], 'production')
        self.assertEqual(routes['r5']['model'], 'production')

    def test_ordinary_all_adverse_still_stops_at_equality_math(self):
        receipts = session_receipts(list(public_example('ordinary')))
        looked = next(row for row in receipts if row['status'] == 'looked')
        self.assertEqual(looked['slices']['east']['p'], '1/256')
        self.assertEqual(looked['newly_stopped'], ['east'])
        routes = [row for row in receipts if row['status'] == 'routed' and not row['replayed']]
        self.assertEqual([row['model'] for row in routes], ['shadow', 'production'])


if __name__ == '__main__':
    unittest.main()
