import io
import json
import subprocess
import sys
import unittest

from lookout.session.io import run
from tests.test_session import session_receipts
from tools.replay import command, initial, pieces, request, shift


class TestReplay(unittest.TestCase):
    def test_equivalent_fragments_keep_reports_and_actual_models_equal(self):
        expected = None
        for stride, reverse in [(1, False), (17, True), (31, False), (113, True)]:
            events = [initial('study', {'west': [113]}), request('study', 'west', 0)]
            events.extend(pieces('study', 'west', 0, '+' * 98 + '=' * 15, stride, reverse))
            events.extend([command('study', 'look', phase=0), request('study', 'west', 1), command('study', 'close')])
            result = session_receipts(events)
            meaningful = [row for row in result if row['status'] not in ('stored', 'duplicate')]
            if expected is None:
                expected = meaningful
            with self.subTest(stride=stride, reverse=reverse):
                self.assertEqual(meaningful, expected)
                self.assertEqual(meaningful[-1]['requests']['west'], {'production': 1, 'shadow': 1, 'flagged': 1})

    def test_partial_and_invalid_overlap_leave_accounting_unmodified(self):
        events = [initial('study', {'east': [8]}), *pieces('study', 'east', 0, '++++', 4, False)]
        events.append(command('study', 'fragment', slice='east', phase=0, offset=2, pairs='+-+-++'))
        events.append(command('study', 'look', phase=0))
        events.append(command('study', 'fragment', slice='east', phase=0, offset=2, pairs='++++++'))
        events.append(command('study', 'look', phase=0))
        events.append(request('study', 'east', 2))
        receipts = session_receipts(events)
        self.assertEqual(receipts[2], {'status': 'error', 'reason': 'overlap'})
        self.assertEqual(receipts[3]['remaining'], {'east': 4})
        self.assertEqual(receipts[4]['added'], 4)
        self.assertEqual(receipts[5]['slices']['east']['pairs'], {'better': 0, 'tied': 0, 'worse': 8})
        self.assertEqual(receipts[6]['model'], 'production')

    def test_command_audit_consumes_many_full_windows(self):
        events = list(shift(False, 3))
        input_data = ''.join(json.dumps(event) + '\n' for event in events).encode()
        tool = [sys.executable, '-B', '-m', 'lookout']
        first = subprocess.run([*tool, 'session'], input=input_data, capture_output=True, check=True)
        self.assertEqual(len(first.stdout.splitlines()), len(events))
        audit = subprocess.run([*tool, 'audit'], input=first.stdout, capture_output=True, check=True)
        close = [json.loads(row) for row in audit.stdout.splitlines()]
        self.assertEqual(len(close), 3)
        for index, row in enumerate(close):
            with self.subTest(index=index):
                self.assertEqual(row['id'], f'window-{index}')
                self.assertEqual(row['looks'], 2)
                self.assertEqual(row['requests'], 56)
                self.assertEqual(row['errors'], 0)

    def test_malformed_text_isolated_from_fresh_valid_commands(self):
        commands = [initial('healthy', {'east': [8]}), request('healthy', 'east', 0), command('healthy', 'close')]
        records = [json.dumps(item).encode() + b'\n' for item in commands]
        source = io.BytesIO(records[0] + b'\xf0\x9f\n' + records[1] + b'{"id":"healthy", "op":null}\n' + records[2])
        output = io.StringIO()
        run(source, output)
        opening, encoding, selected, operation, closing = map(json.loads, output.getvalue().splitlines())
        self.assertEqual(opening['status'], 'opened')
        self.assertEqual(encoding, {'reason': 'record', 'status': 'error'})
        self.assertEqual(selected['model'], 'shadow')
        self.assertEqual(operation, {'reason': 'operation', 'status': 'error'})
        self.assertEqual(closing['requests']['east'], {'production': 0, 'shadow': 1, 'flagged': 0})

    def test_invalid_audit_has_process_level_failure(self):
        command_line = [sys.executable, '-B', '-m', 'lookout', 'audit']
        run_result = subprocess.run(command_line, input=b'{"status":"closed"}\n', capture_output=True)
        self.assertEqual(run_result.returncode, 2)
        self.assertIn(b'audit line 1:', run_result.stderr)
        self.assertEqual(run_result.stdout, b'')

    def test_failed_read_file_reports_system_error(self):
        command_line = [sys.executable, '-B', '-m', 'lookout', 'session', '--input', 'examples/not-an-input.ndjson']
        result = subprocess.run(command_line, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b'')
        self.assertIn(b'not-an-input.ndjson', result.stderr)

    def test_maximum_width_signed_model_scores_stay_exact(self):
        width = 32
        start = initial('wide', {'west': [1024]}, '1/40')
        start['production'] = {'bias': 2**31 - 1, 'coefficients': [32767] * width}
        start['shadow'] = {'bias': -2**31, 'coefficients': [-32768] * width}
        features = [-32768] * width
        events = [start, request('wide', 'west', 0, features)]
        events.extend(pieces('wide', 'west', 0, '+' * 1024, 61, True))
        events.append(command('wide', 'look', phase=0))
        events.append(request('wide', 'west', 1, features))
        events.append(command('wide', 'close'))
        receipts = session_receipts(events)
        before, after = [row for row in receipts if row['status'] == 'routed']
        self.assertEqual(before['score'], -2**31 + width * (-32768)**2)
        self.assertEqual(before['prediction'], 1)
        self.assertEqual(after['score'], 2**31 - 1 + width * (-32768) * 32767)
        self.assertEqual(after['prediction'], 0)
        settled = next(row for row in receipts if row['status'] == 'looked')
        self.assertEqual(settled['slices']['west']['p'], f'1/{2**1024}')
        self.assertEqual(receipts[-1]['requests']['west'], {'production': 1, 'shadow': 1, 'flagged': 1})

    def test_end_of_file_last_record_is_processed(self):
        encoded = json.dumps(initial('last', {'east': [8]})).encode()
        output = io.StringIO()
        run(io.BytesIO(encoded), output)
        (receipt,) = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(receipt['id'], 'last')
        self.assertEqual(receipt['status'], 'opened')
        self.assertEqual(receipt['guarded'], ['east'])
