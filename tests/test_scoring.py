from fractions import Fraction
import unittest

from lookout.evidence.paired import Counts
from lookout.evidence.scoring import all_adverse, negative_tail, probability, profile


class TestScoring(unittest.TestCase):
    def test_all_adverse_exact_small_and_large(self):
        self.assertEqual(all_adverse(5), Fraction(1, 32))
        self.assertEqual(all_adverse(64), Fraction(1, 1 << 64))
        self.assertEqual(probability(Counts(1200, 0, 0)), all_adverse(1200))
        self.assertNotEqual(all_adverse(1200), 0)

    def test_all_agreements_neutral(self):
        for size in (0, 1, 15, 2048):
            with self.subTest(size=size):
                counts = Counts(0, 0, size)
                self.assertEqual(probability(counts), 1)
                self.assertEqual(counts.discordant, 0)
                self.assertEqual(counts.total, size)

    def test_equal_outcomes_do_not_change_directional_counts(self):
        for agreements in (0, 1, 5, 1024):
            with self.subTest(agreements=agreements):
                self.assertEqual(probability(Counts(8, 0, agreements)), Fraction(1, 256))

    def test_lower_order_agreement_profiles(self):
        self.assertEqual(profile(Counts(5, 7, 4)), {'relative_delta': '-1/8', 'parallel_agreement': '1/4'})
        self.assertEqual(profile(Counts(0, 0, 0)), {'relative_delta': '0', 'parallel_agreement': '0'})
        self.assertEqual(profile(Counts(5, 2, 0)), {'relative_delta': '3/7', 'parallel_agreement': '0'})

    def test_reject_impossible_counts(self):
        with self.assertRaises(ValueError):
            negative_tail(1, 2)
        with self.assertRaises(ValueError):
            negative_tail(1, -1)
        with self.assertRaises(ValueError):
            all_adverse(0)
