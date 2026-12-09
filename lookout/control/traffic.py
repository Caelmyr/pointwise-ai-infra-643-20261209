"""Authoritative prediction path and accounting for an open rollout."""
from collections import OrderedDict
from dataclasses import dataclass

from lookout.protocol import InputError

REPLAY_LIMIT = 512


@dataclass(slots=True)
class Totals:
    production: int = 0
    shadow: int = 0
    flagged: int = 0

    def record(self, model, prediction):
        if model == 'production':
            self.production += 1
        else:
            self.shadow += 1
        self.flagged += prediction

    def wire(self):
        return {'production': self.production, 'shadow': self.shadow, 'flagged': self.flagged}


class Traffic:
    """Evaluate only the selected model. Preserve recent request replay receipts."""
    def __init__(self, study, guard_plan):
        self.models = {'production': study.production, 'shadow': study.shadow}
        self.held = set()
        self.stopped = set()
        self.guards = guard_plan.first_active()
        self.totals = {item.name: Totals() for item in study.slices}
        self.replies = OrderedDict()

    def apply(self, triggered):
        newly_stopped = set(triggered) - self.stopped
        self.stopped.update(newly_stopped)
        return sorted(newly_stopped)

    def route(self, request):
        if request.name not in self.totals:
            raise InputError('slice')
        fingerprint = (request.name, request.features)
        previous = self.replies.get(request.token)
        if previous is not None:
            if previous[0] != fingerprint:
                raise InputError('token-reuse')
            return previous[1] | {'replayed': True}
        # Real shadow service exists only for slices with an operating guard
        # that has not yet reached its registered stop condition.  Unguarded
        # slices and already stopped slices use production from this request
        # (an already-cached replay above keeps its original model).
        model = 'shadow' if request.name in self.guards and request.name not in self.stopped else 'production'
        score, prediction = self.models[model].evaluate(request.features)
        reply = {'status': 'routed', 'slice': request.name, 'token': request.token, 'model': model, 'score': score, 'prediction': prediction, 'replayed': False}
        self.replies[request.token] = (fingerprint, reply)
        if len(self.replies) > REPLAY_LIMIT:
            self.replies.popitem(last=False)
        self.totals[request.name].record(model, prediction)
        return reply

    def state(self):
        return {
            'guarded': sorted(self.guards),
            'held': sorted(self.held),
            'stopped': sorted(self.stopped),
            'requests': {name: total.wire() for name, total in self.totals.items()},
        }
