import io
import json
import unittest

from lookout.protocol.models import InputError
from lookout.session.audit import run_audit
from tests.test_session import session_receipts
from tools.replay import command, request, short


def audit(receipts):
    source = io.BytesIO(b''.join(json.dumps(receipt).encode() + b'\n' for receipt in receipts))
    sink = io.StringIO()
    run_audit(source, sink)
    return [json.loads(line) for line in sink.getvalue().splitlines()]


class TestAudit(unittest.TestCase):
    def build_receipts(self):
        source = list(short('shift', '1/20', {'edge': '++++++++'}))
        source.insert(-1, request('shift', 'edge', 0))
        source.insert(-1, command('shift', 'look', phase=0))
        source.append(command('shift', 'close'))
        return session_receipts(source)

    def test_audit_matches_actual_completed_counts(self):
        summary = audit(self.build_receipts())
        self.assertEqual(summary, [{'id': 'shift', 'looks': 1, 'requests': 2, 'stopped': ['edge'], 'errors': 0}])

    def test_missing_close_refused(self):
        with self.assertRaisesRegex(InputError, 'unclosed trace'):
            audit(self.build_receipts()[:-2])

    def test_mismatching_counts_and_routes_detected(self):
        records = self.build_receipts()
        records[-2]['requests']['edge']['shadow'] = 70
        with self.assertRaisesRegex(InputError, 'receipt-totals'):
            audit(records)
        records = self.build_receipts()
        after_stop = next(row for row in records if row.get('token') == 'r1')
        after_stop['model'] = 'shadow'
        with self.assertRaisesRegex(InputError, 'receipt-stop'):
            audit(records)

    def test_unrecognized_replayed_look_detected(self):
        records = self.build_receipts()
        index = next(index for index, row in enumerate(records) if row['status'] == 'looked')
        records[index]['replayed'] = True
        with self.assertRaisesRegex(InputError, 'receipt-look'):
            audit(records)
