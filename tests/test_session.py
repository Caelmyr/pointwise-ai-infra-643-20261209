import io
import json
import subprocess
import sys
import unittest

from lookout.session.io import run
from lookout.session.service import Session
from tools.replay import command, initial, request, short


def session_receipts(events):
    source = io.BytesIO(b''.join(json.dumps(event).encode() + b'\n' for event in events))
    output = io.StringIO()
    run(source, output)
    return [json.loads(line) for line in output.getvalue().splitlines()]


class TestSession(unittest.TestCase):
    def test_long_line_resynchronizes(self):
        # TRAP-54: suffixes of oversized lines cannot become commands.
        source = io.BytesIO(b' ' * 70000 + b'{"op":"status","id":"a"}\n' + json.dumps(initial('a', {'west': [8]})).encode() + b'\n')
        output = io.StringIO()
        run(source, output)
        first, second = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(first, {'status': 'error', 'reason': 'line-size'})
        self.assertEqual(second['status'], 'opened')
        self.assertEqual(second['id'], 'a')

    def test_wait_for_all_positions(self):
        # TRAP-55: receiving the final offset is not evidence of full coverage.
        events = [initial('a', {'west': [8]}), command('a', 'fragment', slice='west', phase=0, offset=5, pairs='+++'), command('a', 'look', phase=0), command('a', 'fragment', slice='west', phase=0, offset=0, pairs='+++++'), command('a', 'look', phase=0)]
        _, first, wait, full, settled = session_receipts(events)
        self.assertEqual(first['coverage'], 3)
        self.assertEqual(wait, {'status': 'waiting', 'phase': 0, 'remaining': {'west': 5}})
        self.assertEqual(full['coverage'], 8)
        self.assertEqual(settled['newly_stopped'], ['west'])
        self.assertEqual(settled['slices']['west']['p'], '1/256')

    def test_phase_order_and_zero_side_effects(self):
        events = [initial('a', {'west': [6, 7]}), command('a', 'look', phase=1), command('a', 'look', phase=2), command('a', 'status'), command('a', 'close'), command('a', 'close')]
        _, future, missing, state, closed, again = session_receipts(events)
        self.assertEqual(future, {'status': 'error', 'reason': 'look-order'})
        self.assertEqual(missing, {'status': 'error', 'reason': 'phase'})
        self.assertEqual(state['looked'], [])
        self.assertEqual(state['stopped'], [])
        self.assertEqual(again, dict(closed, replayed=True))

    def test_repeat_window_discards_cache(self):
        first = list(short('reused', '1/20', {'east': '++++++++'}))
        second = [initial('reused', {'east': [9]}), request('reused', 'east', 0), command('reused', 'close')]
        result = session_receipts(first + second)
        self.assertEqual(result[len(first)-1]['stopped'], ['east'])
        self.assertEqual(result[-2]['model'], 'shadow')
        self.assertFalse(result[-2]['replayed'])
        self.assertEqual(result[-1]['stopped'], [])

    def test_live_nominal_cli(self):
        call = subprocess.run([sys.executable, '-B', '-m', 'lookout', 'session', '--input', 'examples/ordinary.ndjson'], capture_output=True, check=True)
        self.assertEqual(call.stderr, b'')
        receipts = [json.loads(line) for line in call.stdout.splitlines()]
        self.assertEqual([row['model'] for row in receipts if row['status'] == 'routed'], ['shadow', 'production'])
        self.assertEqual(receipts[-1]['requests']['east']['flagged'], 1)

    def test_incompatible_window_is_not_implicitly_replaced(self):
        service = Session()
        service.accept(initial('windows-a', {'east': [8]}))
        from lookout.protocol.models import InputError
        with self.assertRaisesRegex(InputError, 'occupied'):
            service.accept(initial('windows-b', {'east': [8]}))
        with self.assertRaisesRegex(InputError, 'window'):
            service.accept(request('windows-b', 'east', 5))
        reply = service.accept(request('windows-a', 'east', 5))
        self.assertEqual(reply['model'], 'shadow')
