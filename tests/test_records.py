import json
import unittest

from lookout.protocol import records
from lookout.protocol.models import InputError
from tools.replay import initial


class TestRecords(unittest.TestCase):
    def test_decode_utf8_and_strict_single_object(self):
        result = records.record(b'{"op":"status","id":"x"}\r\n')
        self.assertEqual(result, {'op': 'status', 'id': 'x'})
        for item, reason in [(b'\xff\n', 'record'), (b'{} {}\n', 'record'), (b'[]\n', 'operation'), (b'{"op":7}', 'operation')]:
            with self.subTest(item=item), self.assertRaisesRegex(InputError, reason):
                records.record(item)

    def test_duplicate_fields_rejected_even_when_inner(self):
        for item in (b'{"op":"status","id":"x","id":"y"}', b'{"op":"open","model":{"bias":1,"bias":2}}'):
            with self.subTest(item=item), self.assertRaisesRegex(InputError, 'duplicate-field'):
                records.record(item)

    def test_contract_rejects_missing_and_extraneous_fields(self):
        for value in (b'{"op":"status"}', b'{"op":"status","id":"x","phase":0}', b'{"op":"reset","id":"x"}'):
            with self.subTest(value=value), self.assertRaisesRegex(InputError, 'fields'):
                records.record(value)
        for constant in (b'NaN', b'Infinity', b'-Infinity'):
            with self.subTest(constant=constant), self.assertRaisesRegex(InputError, 'constant'):
                records.record(b'{"op":"look","id":"x","phase":' + constant + b'}')

    def test_study_orders_slices_deterministically(self):
        result = records.study(initial('study', {'z': [4, 2], 'a': [6, 3]}))
        self.assertEqual([item.name for item in result.slices], ['a', 'z'])
        self.assertEqual(result.slices[0].stages, (6, 3))
        self.assertEqual(result.width, 4)
        self.assertEqual(result.production.coefficients, (3, -1, 2, -4))

    def test_stage_model_dimensions_and_bias(self):
        with self.assertRaisesRegex(InputError, 'stages'):
            records.study(initial('study', {'a': [6], 'b': [4, 5]}))
        with self.assertRaisesRegex(InputError, 'pairs-size'):
            records.study(initial('study', {'a': [2049]}))
        row = initial('study', {'a': [7]})
        with self.assertRaisesRegex(InputError, 'coefficients'):
            records.study(dict(row, shadow={'bias': 1, 'coefficients': [1]}))
        with self.assertRaisesRegex(InputError, 'bias'):
            records.study(dict(row, shadow={'bias': 2**31, 'coefficients': [0]*4}))

    def test_wire_fragment_validation(self):
        event = {'id': 'x', 'op': 'fragment', 'slice': 'east', 'phase': 0, 'offset': 2, 'pairs': '+-='}
        got = records.fragment(records.record(json.dumps(event).encode()))
        self.assertEqual((got.name, got.phase, got.offset, got.end), ('east', 0, 2, 5))
        for value in (None, [], '', '+x', '\n'):
            with self.subTest(value=value), self.assertRaisesRegex(InputError, 'pairs'):
                records.fragment(dict(event, pairs=value))
