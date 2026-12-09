from fractions import Fraction
import unittest

from lookout.control import certificates, policy
from lookout.evidence.paired import Assessment, Counts
from lookout.protocol.records import study
from tools.replay import initial


class TestPolicy(unittest.TestCase):
    def test_first_guard_reachable_at_equality(self):
        spec = study(initial('study', {'east': [5]}, '1/32'))
        plan = policy.plan(spec)
        self.assertEqual(plan.first_active(), {'east'})
        self.assertEqual(plan.wire(), {'east': ['1/32']})
        self.assertEqual(certificates.available(plan, spec), {'east'})
        self.assertEqual(certificates.residual(plan, spec), 0)

    def test_inadequate_first_cohort_has_no_positive_level(self):
        spec = study(initial('study', {'east': [4]}, '1/20'))
        plan = policy.plan(spec)
        self.assertEqual(plan.first_active(), set())
        self.assertEqual(plan.exposure(), 0)
        self.assertEqual(certificates.available(plan, spec), set())
        self.assertEqual(certificates.describe(spec, plan).wire(), {'pledged': '0', 'active': [], 'possible': [], 'planned_first_pairs': {'east': 4}})

    def test_stop_at_exact_fraction(self):
        plan = policy.GuardPlan((('a', (Fraction(1, 32),)), ('b', (Fraction(1, 40),))))
        results = {'a': Assessment(Counts(5, 0, 0), Fraction(1, 32)), 'b': Assessment(Counts(5, 0, 0), Fraction(1, 32))}
        self.assertEqual(policy.triggers(plan, 0, results), {'a'})
        self.assertEqual(plan.exposure(), Fraction(9, 160))

    def test_plan_records_remain_phase_partitioned(self):
        plan = policy.GuardPlan((('a', (Fraction(1, 32), Fraction(1, 100))), ('b', (Fraction(), Fraction()))))
        self.assertEqual(plan.stage(0), {'a': Fraction(1, 32), 'b': Fraction()})
        self.assertEqual(plan.stage(1), {'a': Fraction(1, 100), 'b': Fraction()})
        self.assertEqual(plan.first_active(), {'a'})
        self.assertEqual(plan.as_dict()['a'], (Fraction(1, 32), Fraction(1, 100)))
