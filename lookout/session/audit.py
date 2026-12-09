"""Reconcile an emitted edge trace with its close and status receipts."""
from collections import Counter
import json

from lookout.protocol import InputError
from .io import lines


class AuditWindow:
    def __init__(self, opening):
        self.name = opening['id']
        self.counts = {name: Counter(production=0, shadow=0, flagged=0) for name in opening['levels']}
        self.pauses = set()
        self.phases = set()
        self.failures = 0

    def accept(self, receipt):
        match receipt['status']:
            case 'error':
                self.failures += 1
            case 'routed':
                self.route(receipt)
            case 'looked':
                self.look(receipt)
            case 'closed' | 'status':
                self.snapshot(receipt)
            case 'stored' | 'duplicate' | 'waiting':
                pass
            case _:
                raise InputError('receipt-status')

    def route(self, receipt):
        name = receipt['slice']
        mode = receipt['model']
        if name not in self.counts or mode not in {'production', 'shadow'}:
            raise InputError('receipt-route')
        if receipt['prediction'] not in (0, 1):
            raise InputError('receipt-prediction')
        if not receipt.get('replayed'):
            if name in self.pauses and mode != 'production':
                raise InputError('receipt-stop')
            self.counts[name][mode] += 1
            self.counts[name]['flagged'] += receipt['prediction']

    def look(self, receipt):
        if receipt.get('replayed'):
            if receipt['phase'] not in self.phases:
                raise InputError('receipt-look')
            return
        if receipt['phase'] != len(self.phases):
            raise InputError('receipt-look')
        introduced = set(receipt['newly_stopped'])
        if (introduced - self.counts.keys()) or (introduced & self.pauses):
            raise InputError('receipt-stop')
        self.pauses.update(introduced)
        if set(receipt['stopped']) != self.pauses:
            raise InputError('receipt-stop')
        self.phases.add(receipt['phase'])

    def snapshot(self, receipt):
        if receipt['id'] != self.name:
            raise InputError('receipt-id')
        if set(receipt['looked']) != self.phases or set(receipt['stopped']) != self.pauses:
            raise InputError('receipt-state')
        if receipt['requests'] != {name: dict(counts) for name, counts in self.counts.items()}:
            raise InputError('receipt-totals')

    def summary(self):
        return {
            'id': self.name,
            'looks': len(self.phases),
            'stopped': sorted(self.pauses),
            'requests': sum(row['production'] + row['shadow'] for row in self.counts.values()),
            'errors': self.failures,
        }


def run_audit(source, sink):
    current = None
    previous = None
    for number, raw in enumerate(lines(source), 1):
        try:
            receipt = json.loads(raw)
            status = receipt['status']
            if status == 'opened':
                if current is not None:
                    raise InputError('trace-overlap')
                current = AuditWindow(receipt)
                previous = None
            elif current is None:
                if status == 'error':
                    continue
                if status == 'closed' and receipt['replayed'] and previous == receipt | {'replayed': False}:
                    continue
                raise InputError('trace-window')
            else:
                current.accept(receipt)
                if status == 'closed':
                    previous = receipt
                    sink.write(json.dumps(current.summary(), sort_keys=True) + '\n')
                    current = None
        except (ValueError, UnicodeError, KeyError, TypeError) as error:
            raise InputError(f'audit line {number}: {error}') from error
    if current is not None:
        raise InputError('unclosed trace')
