from fractions import Fraction
import unittest

from lookout.evidence.paired import Cohort, Counts, Evidence
from lookout.protocol.models import Fragment, InputError
from lookout.protocol.records import study
from tools.replay import initial


class TestPairs(unittest.TestCase):
    def test_conflicting_overlap_is_atomic(self):
        # TRAP-37: conflict after previously unfilled positions must be atomic.
        cohort = Cohort(5)
        self.assertEqual(cohort.patch(Fragment('a', 0, 3, '+=')), 2)
        with self.assertRaisesRegex(InputError, 'overlap'):
            cohort.patch(Fragment('a', 0, 0, '===-'))
        self.assertEqual(cohort.snapshot(), (2, 5))
        self.assertEqual(cohort.counts(), Counts(1, 0, 1))
        self.assertEqual(cohort.patch(Fragment('a', 0, 0, '===+')), 3)
        self.assertEqual(cohort.counts(), Counts(1, 0, 4))
        self.assertTrue(cohort.ready())

    def test_partition_and_repeated_overlap(self):
        whole = Cohort(8)
        split = Cohort(8)
        whole.patch(Fragment('cell', 0, 0, '++---==+'))
        self.assertEqual(split.patch(Fragment('cell', 0, 5, '==+')), 3)
        self.assertEqual(split.patch(Fragment('cell', 0, 2, '---==')), 3)
        self.assertEqual(split.patch(Fragment('cell', 0, 0, '++---')), 2)
        self.assertEqual(split.patch(Fragment('cell', 0, 1, '+---==+')), 0)
        self.assertEqual(split.snapshot(), (8, 8))
        self.assertEqual(split.counts(), whole.counts())
        self.assertEqual(split.counts().discordant, 6)

    def test_range_does_not_mutate(self):
        cohort = Cohort(2)
        with self.assertRaisesRegex(InputError, 'range'):
            cohort.patch(Fragment('a', 0, 1, '+-'))
        self.assertEqual(cohort.covered, 0)
        self.assertEqual(cohort.counts().total, 0)

    def test_evidence_waits_before_caching(self):
        evidence = Evidence(study(initial('study', {'a': [2, 3], 'b': [1, 8]})))
        evidence.patch(Fragment('b', 0, 0, '='))
        self.assertEqual(evidence.pending(0), {'a': 2})
        with self.assertRaisesRegex(InputError, 'incomplete'):
            evidence.assess(0, lambda _: Fraction(1))
        evidence.patch(Fragment('a', 0, 0, '++'))
        picked = evidence.assess(0, lambda counts: Fraction(counts.tied, counts.total))
        self.assertEqual(picked['a'].as_dict(), {'pairs': {'worse': 2, 'better': 0, 'tied': 0}, 'p': '0'})
        self.assertEqual(picked['b'].probability, 1)
        self.assertEqual(evidence.pending(1), {'a': 3, 'b': 8})
        self.assertIs(evidence.assess(0, lambda _: self.fail('look already assessed')), picked)

    def test_reject_wrong_slice_and_stage(self):
        evidence = Evidence(study(initial('study', {'a': [6]})))
        with self.assertRaisesRegex(InputError, 'cohort'):
            evidence.patch(Fragment('b', 0, 0, '+'))
        with self.assertRaisesRegex(InputError, 'cohort'):
            evidence.patch(Fragment('a', 1, 0, '+'))
        with self.assertRaisesRegex(InputError, 'phase'):
            evidence.pending(1)
        self.assertEqual(evidence.pending(0), {'a': 6})
