import unittest
from fractions import Fraction

from lookout.protocol.models import Fragment, InputError, LinearModel, exact_level, key, number, vector


class TestModels(unittest.TestCase):
    def test_signed_endpoints(self):
        # TRAP-36: no loss of the minimum signed word or acceptance of bool.
        self.assertEqual(vector([-32768, 32767], 2, 'word'), (-32768, 32767))
        for value in (-32769, 32768, True, False, 2.0, '2'):
            with self.subTest(value=value), self.assertRaisesRegex(InputError, 'word'):
                vector([value], 1, 'word')

    def test_evaluation_produces_exact_signed_int(self):
        model = LinearModel(2**31-1, (-32768, 32767, -32768))
        score, prediction = model.evaluate((-32768, 32767, -32768))
        self.assertEqual(score, 5_368_643_584)
        self.assertEqual(prediction, 1)
        inverse_score, inverse_prediction = model.evaluate((32767, -32768, 32767))
        self.assertLess(inverse_score, 0)
        self.assertEqual(inverse_prediction, 0)

    def test_zero_boundary_preserves_tie(self):
        self.assertEqual(LinearModel(-48, (7, 2)).evaluate((6, 3)), (0, 1))
        self.assertEqual(LinearModel(-49, (7, 2)).evaluate((6, 3)), (-1, 0))

    def test_parse_rational_not_float(self):
        self.assertEqual(exact_level('50/100'), Fraction(1, 2))
        for invalid in ('0/1', '1/1', '2/1', '0.05', '1/0005', '1/0', 1, None, '1/4\n'):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(InputError, 'alpha'):
                exact_level(invalid)

    def test_identifiers_and_limits(self):
        self.assertEqual(key('A1-.:_2', 'key'), 'A1-.:_2')
        for value in ('', ' alpha', 'α', '_start', 'a'*65, [], None):
            with self.subTest(value=value), self.assertRaisesRegex(InputError, 'key'):
                key(value, 'key')
        self.assertEqual(number(1, 1, 2, 'limit'), 1)
        self.assertEqual(number(2, 1, 2, 'limit'), 2)
        with self.assertRaisesRegex(InputError, 'limit'):
            number(0, 1, 2, 'limit')

    def test_fragment_uses_half_open_interval(self):
        result = Fragment('east', 1, 6, '++==')
        self.assertEqual(result.phase, 1)
        self.assertEqual(result.offset, 6)
        self.assertEqual(result.end, 10)
